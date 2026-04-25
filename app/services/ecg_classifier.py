"""
ECG Classifier — Real ML Inference
Uses ResUnet1D for segmentation and ProtoNet1D for classification.
Loads models and prototypes at import time for reuse across requests.
"""

import os
import json
import logging

import torch
import numpy as np

from .ecg_models import ResUnet1D, ProtoNet1D, DIAGNOSTIC_INFO
from .ecg_processor import preprocess_signal, plot_segmentation
from .ai_describer import generate_description

logger = logging.getLogger(__name__)

# ============================================================
# GLOBAL STATE (loaded once at startup)
# ============================================================

DEVICE = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

_seg_model = None
_class_model = None
_prototypes = None
_models_loaded = False


def _load_models():
    """Load segmentation model, classification model, and prototypes."""
    global _seg_model, _class_model, _prototypes, _models_loaded

    if _models_loaded:
        return

    base_dir = os.path.dirname(os.path.abspath(__file__))
    seg_path = os.path.join(base_dir, 'checkpoints', 'sota_encoder.pth')
    cls_path = os.path.join(base_dir, 'checkpoints', 'best_protonet.pth')
    proto_path = os.path.join(base_dir, 'prototypes.pt')

    # Segmentation model
    try:
        _seg_model = ResUnet1D().to(DEVICE)
        _seg_model.load_state_dict(
            torch.load(seg_path, map_location=DEVICE, weights_only=True)
        )
        _seg_model.eval()
        logger.info('[OK] Segmentation model loaded.')
    except Exception as e:
        logger.error('[FAIL] Segmentation model load failed: %s', e)
        _seg_model = None

    # Classification model (wraps the segmentation encoder)
    if _seg_model is not None:
        try:
            _class_model = ProtoNet1D(_seg_model).to(DEVICE)
            _class_model.load_state_dict(
                torch.load(cls_path, map_location=DEVICE, weights_only=True)
            )
            _class_model.eval()
            logger.info('[OK] Classification model loaded.')
        except Exception as e:
            logger.warning('[WARN] Classification model not loaded: %s', e)
            _class_model = None

    # Prototypes
    if os.path.exists(proto_path):
        try:
            _prototypes = torch.load(proto_path, map_location=DEVICE, weights_only=False)
            logger.info('[OK] Prototypes loaded (%d classes).', len(_prototypes))
        except TypeError:
            _prototypes = torch.load(proto_path, map_location=DEVICE)
            logger.info('[OK] Prototypes loaded (%d classes).', len(_prototypes))
        except Exception as e:
            logger.warning('[WARN] Prototypes not loaded: %s', e)
            _prototypes = None
    else:
        logger.warning('[WARN] prototypes.pt not found - classification disabled.')
        _prototypes = None

    _models_loaded = True


# ============================================================
# MAIN CLASSIFY FUNCTION
# ============================================================

def classify_ecg(file_storage):
    """
    Run full ECG analysis pipeline on an uploaded file.

    Steps:
        1. Preprocess signal (image/CSV/NPY → tensor)
        2. Segmentation (ResUnet1D → P/QRS/T mask)
        3. Classification (ProtoNet1D → nearest prototype)
        4. AI Description (LangChain/Groq → plain English)

    Args:
        file_storage: Flask FileStorage object

    Returns:
        dict with keys: classification, description, confidence, metrics,
                        status, segmentation_plot, predicted_code,
                        top5, ai_description
    """
    _load_models()

    # Default failure result
    fail_result = {
        'classification': 'Analysis Failed',
        'description': 'Could not analyze the ECG.',
        'confidence': 0,
        'metrics': {'hr': '--', 'pr': '--', 'qrs': '--', 'qt': '--'},
        'status': 'failed',
        'segmentation_plot': None,
        'predicted_code': None,
        'top5': [],
        'ai_description': '',
    }

    if _seg_model is None:
        fail_result['description'] = 'Segmentation model not loaded. Check checkpoints/ directory.'
        return fail_result

    # 1. Preprocess
    signal_tensor, error = preprocess_signal(file_storage, DEVICE)
    if error:
        fail_result['description'] = f'Preprocessing failed: {error}'
        return fail_result

    result = {}

    with torch.no_grad():
        # 2. Segmentation
        seg_output = _seg_model(signal_tensor)
        pred_mask = torch.argmax(seg_output, dim=1)
        seg_plot_b64 = plot_segmentation(signal_tensor, pred_mask)
        result['segmentation_plot'] = seg_plot_b64

        # --- Extract metrics from segmentation mask ---
        mask_np = pred_mask.squeeze().cpu().numpy()
        signal_np = signal_tensor.squeeze().cpu().numpy()
        metrics = _extract_metrics(signal_np, mask_np)
        result['metrics'] = metrics

        # 3. Classification
        pred_code = None
        pred_title = ''
        static_desc = ''
        confidence = 0.0
        top5 = []

        if _class_model is not None and _prototypes is not None:
            embeddings = _class_model(signal_tensor)

            distances = {}
            for label, proto in _prototypes.items():
                proto_t = torch.tensor(proto).to(DEVICE).unsqueeze(0) \
                    if not isinstance(proto, torch.Tensor) \
                    else proto.to(DEVICE).unsqueeze(0)
                dist = torch.dist(embeddings, proto_t).item()
                distances[label] = dist

            sorted_dists = sorted(distances.items(), key=lambda x: x[1])
            pred_code = sorted_dists[0][0]
            min_dist = sorted_dists[0][1]

            pred_title, static_desc = DIAGNOSTIC_INFO.get(
                pred_code, (pred_code, 'No description available.')
            )

            # Convert distance to confidence (closer = higher confidence)
            # Using exponential decay: conf = 100 * exp(-dist / scale)
            confidence = round(min(100.0, 100.0 * np.exp(-min_dist / 10.0)), 1)

            for code, dist in sorted_dists[:5]:
                t, _ = DIAGNOSTIC_INFO.get(code, (code, ''))
                score = round(min(100.0, 100.0 * np.exp(-dist / 10.0)), 1)
                top5.append({
                    'condition': t,
                    'code': code,
                    'distance': f'{dist:.4f}',
                    'score': score
                })
        else:
            pred_title = 'Classification Unavailable'
            static_desc = 'Classification model or prototypes not loaded.'

        result['classification'] = pred_title
        result['predicted_code'] = pred_code
        result['confidence'] = confidence
        result['top5'] = top5
        result['status'] = 'completed'

        # 4. AI Description (pass top5 for comprehensive summary)
        ai_result = generate_description(
            classification_code=pred_code or '',
            classification_title=pred_title,
            confidence=confidence,
            metrics=metrics,
            static_description=static_desc,
            top5=top5,
        )
        result['description'] = static_desc
        result['summary'] = ai_result.get('summary', static_desc)
        result['ai_description'] = ai_result.get('interpretation', static_desc)

    return result


# ============================================================
# METRIC EXTRACTION FROM SEGMENTATION
# ============================================================

def _extract_metrics(signal, mask, sampling_rate=500):
    """
    Extract cardiac metrics from the segmentation mask.
    Estimates HR, PR interval, QRS duration, QT interval.
    """
    try:
        # P=1, QRS=2, T=3
        qrs_mask = (mask == 2)
        p_mask = (mask == 1)
        t_mask = (mask == 3)

        # Find QRS complexes (contiguous regions)
        qrs_regions = _find_regions(qrs_mask)

        # Heart Rate from R-R intervals
        hr = '--'
        if len(qrs_regions) >= 2:
            # R-peaks: center of each QRS region
            r_peaks = [(r[0] + r[1]) // 2 for r in qrs_regions]
            rr_intervals = np.diff(r_peaks) / sampling_rate  # in seconds
            mean_rr = np.mean(rr_intervals)
            if mean_rr > 0:
                bpm = int(round(60.0 / mean_rr))
                hr = f'{bpm} bpm'

        # QRS Duration
        qrs_dur = '--'
        if qrs_regions:
            durations = [(r[1] - r[0]) / sampling_rate * 1000 for r in qrs_regions]
            avg_qrs = int(round(np.mean(durations)))
            qrs_dur = f'{avg_qrs} ms'

        # PR Interval (from P-wave start to QRS start)
        pr_int = '--'
        p_regions = _find_regions(p_mask)
        if p_regions and qrs_regions:
            # Use the first P-wave and first QRS
            p_start = p_regions[0][0]
            qrs_start = qrs_regions[0][0]
            if qrs_start > p_start:
                pr_ms = int(round((qrs_start - p_start) / sampling_rate * 1000))
                pr_int = f'{pr_ms} ms'

        # QT Interval (from QRS start to T-wave end)
        qt_int = '--'
        t_regions = _find_regions(t_mask)
        if qrs_regions and t_regions:
            qrs_start = qrs_regions[0][0]
            t_end = t_regions[-1][1]
            if t_end > qrs_start:
                qt_ms = int(round((t_end - qrs_start) / sampling_rate * 1000))
                qt_int = f'{qt_ms} ms'

        return {'hr': hr, 'pr': pr_int, 'qrs': qrs_dur, 'qt': qt_int}

    except Exception as e:
        logger.error(f'Metric extraction failed: {e}')
        return {'hr': '--', 'pr': '--', 'qrs': '--', 'qt': '--'}


def _find_regions(binary_mask):
    """Find contiguous True regions in a 1D boolean mask."""
    regions = []
    in_region = False
    start = 0
    for i, val in enumerate(binary_mask):
        if val and not in_region:
            start = i
            in_region = True
        elif not val and in_region:
            regions.append((start, i))
            in_region = False
    if in_region:
        regions.append((start, len(binary_mask)))
    return regions

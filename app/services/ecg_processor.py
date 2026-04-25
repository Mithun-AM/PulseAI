"""
ECG Signal Processor
Handles image → 1D signal conversion using OpenCV, CSV/NPY loading,
signal resampling, normalization, and segmentation plotting.
"""

import io
import base64
import logging

import numpy as np
import cv2
from scipy.signal import resample

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

logger = logging.getLogger(__name__)

TARGET_LENGTH = 5000


# ============================================================
# HELPERS
# ============================================================

def allowed_file(filename, allowed_extensions):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions


# ============================================================
# IMAGE → 1D SIGNAL
# ============================================================

def process_ecg_image(image_bytes, target_length=TARGET_LENGTH):
    """
    Convert raw image bytes to a 1D ECG signal array using
    column-wise centroid extraction.

    Returns:
        (signal_np, error_string)
    """
    try:
        img_array = np.asarray(bytearray(image_bytes), dtype=np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

        if img is None:
            return None, 'Failed to decode image.'

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255,
                                  cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        h, w = thresh.shape
        signal = []

        for col in range(w):
            column = thresh[:, col]
            indices = np.where(column > 127)[0]
            if len(indices) > 0:
                signal.append(h - np.mean(indices))
            else:
                signal.append(np.nan)

        signal = np.array(signal)

        nans = np.isnan(signal)
        if np.all(nans):
            return None, 'No signal trace detected in the image.'

        # Interpolate NaN gaps
        non_nan = (~nans).nonzero()[0]
        nan_idx = nans.nonzero()[0]
        if len(nan_idx) > 0 and len(non_nan) > 0:
            signal[nan_idx] = np.interp(nan_idx, non_nan, signal[non_nan])

        # Resample to target length
        if len(signal) != target_length:
            signal = resample(signal, target_length)

        # Normalize
        signal = (signal - np.mean(signal)) / (np.std(signal) + 1e-6)
        return signal.astype(np.float32), None

    except Exception as e:
        logger.error(f'Image processing failed: {e}')
        return None, str(e)


# ============================================================
# UNIVERSAL PREPROCESSOR
# ============================================================

def preprocess_signal(file_storage, device, target_length=TARGET_LENGTH):
    """
    Read an uploaded file (CSV, NPY, or Image) and return a tensor
    of shape (1, 1, target_length) ready for inference.

    Returns:
        (tensor, error_string)
    """
    import torch

    try:
        filename = file_storage.filename.lower()
        raw_bytes = file_storage.read()

        # --- Image files ---
        if filename.endswith(('.png', '.jpg', '.jpeg')):
            signal_np, error = process_ecg_image(raw_bytes, target_length)
            if error:
                return None, error

        # --- CSV ---
        elif filename.endswith('.csv'):
            import pandas as pd
            df = pd.read_csv(io.BytesIO(raw_bytes))
            signal_np = df.iloc[:, 0].values.astype(np.float32)

        # --- NPY ---
        elif filename.endswith('.npy'):
            signal_np = np.load(io.BytesIO(raw_bytes)).astype(np.float32)
            if signal_np.ndim > 1:
                signal_np = signal_np.flatten()

        else:
            return None, 'Unsupported file format. Use CSV, NPY, PNG, or JPG.'

        # Resample if needed (for CSV/NPY paths)
        if not filename.endswith(('.png', '.jpg', '.jpeg')):
            if len(signal_np) != target_length:
                signal_np = resample(signal_np, target_length)
            signal_np = (signal_np - np.mean(signal_np)) / (np.std(signal_np) + 1e-6)

        tensor = torch.tensor(signal_np).unsqueeze(0).unsqueeze(0).float().to(device)
        return tensor, None

    except Exception as e:
        logger.error(f'Signal preprocessing failed: {e}')
        return None, str(e)


# ============================================================
# SEGMENTATION PLOT
# ============================================================

def plot_segmentation(signal_tensor, mask_tensor):
    """
    Create a segmentation overlay plot and return as base64-encoded PNG.
    """
    signal = signal_tensor.squeeze().cpu().numpy()
    mask = mask_tensor.squeeze().cpu().numpy()

    fig, ax = plt.subplots(figsize=(14, 4))
    ax.plot(signal, color='#1a1a2e', linewidth=1.2, label='ECG Signal')

    colors = {1: '#00b894', 2: '#e17055', 3: '#0984e3'}
    labels = {1: 'P-wave', 2: 'QRS complex', 3: 'T-wave'}

    for cls in np.unique(mask):
        if cls == 0:
            continue
        ax.fill_between(
            np.arange(len(signal)),
            signal.min(), signal.max(),
            where=(mask == cls),
            color=colors.get(cls, 'gray'),
            alpha=0.25,
            label=labels.get(cls, f'Class {cls}')
        )

    handles, lbls = ax.get_legend_handles_labels()
    by_label = dict(zip(lbls, handles))
    ax.legend(by_label.values(), by_label.keys(), fontsize=9)
    ax.set_title('ECG Segmentation — P / QRS / T Wave Detection',
                 fontsize=13, fontweight='bold')
    ax.set_xlabel('Samples')
    ax.set_ylabel('Amplitude (Normalized)')
    fig.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=120)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode('utf-8')

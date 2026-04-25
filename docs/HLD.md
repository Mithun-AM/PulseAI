# High-Level Design (HLD) - PulseAI

## Overview
PulseAI is a cardiovascular disease detection system that analyzes ECG signals from various formats (images, CSV, NPY) using deep learning. It segments cardiac waveforms (P, QRS, T) and classifies the overall signal into diagnostic categories with AI-generated explanations.

## Architecture Diagram
```mermaid
graph TD
    User([User]) -->|Upload ECG| Web[Web App (Flask)]
    Web -->|Store| DB[(SQLite)]
    Web -->|Process| ML[ML Pipeline]
    
    subgraph "ML Pipeline"
        Input[Raw Input] -->|Convert| Tensor[Normalized Tensor]
        Tensor -->|ResUnet1D| Segmentation[Segmentation Mask]
        Tensor -->|ProtoNet1D| Classification[Condition Class]
        Segmentation -->|Analysis| Metrics[HR, PR, QRS, QT]
    end
    
    subgraph "AI Services"
        Classification -->|Prompt| LLM[Groq Llama-3]
        Metrics -->|Context| LLM
        LLM -->|Text| Report[AI Medical Report]
    end
    
    ML -->|Results| DB
    Web -->|View/Share| User
```

## Core Components
### 1. Web Application (`app/`)
- Built with Flask.
- Handles user authentication, file uploads, and result visualization.
- Serves the frontend (HTML/TailwindCSS).

### 2. Signal Processing (`app/services/ecg_processor.py`)
- **Image-to-Signal:** Uses OpenCV to extract luma-based waveform traces from uploaded images.
- **Preprocessing:** Resamples signals to 500 Hz (5000 samples/10s) and normalizes amplitude (Z-score).

### 3. Deep Learning (`app/services/ecg_classifier.py`)
- **Segmentation Model (ResUnet1D):** A 1D U-Net with residual blocks. Outputs a 4-class mask (Background, P-wave, QRS, T-wave).
- **Classification Model (ProtoNet1D):** A prototypical network that compares the input signal's embedding against known disease prototypes (Normal, MI, STTC, etc.).

### 4. Generative AI (`app/services/ai_describer.py`)
- Integrates with Groq API (Llama-3-70b).
- Converts technical metrics and classification codes into 3-5 sentences of patient-friendly text.

## Data Flow
1.  **Ingestion:** User uploads file → Saved to `uploads/`.
2.  **Preprocessing:** File read → Converted to 1D array → Tensor.
3.  **Inference:**
    - Tensor → Segmentation Model → Mask → Metrics (HR, intervals).
    - Tensor → Classification Model → Embedding → Nearest Prototype Distance → Diagnosis.
4.  **Synthesis:** Diagnosis + Metrics → LLM Prompt → Description.
5.  **Storage:** Results saved to `Analysis` table in SQLite.
6.  **Presentation:** JSON API → Frontend JS → Charts & Report.

## External Interfaces
- **Groq API:** For text generation.
- **SQLite Database:** Local storage for users and analyses.

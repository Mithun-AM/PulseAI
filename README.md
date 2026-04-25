# PulseAI - Advanced ECG Analysis Platform

PulseAI is a state-of-the-art web application that combines **Deep Learning** and **Generative AI** to analyze Electrocardiogram (ECG) data. It detects cardiac arrhythmias with high precision and provides plain-English medical interpretations using Large Language Models (LLMs).

## 🚀 Features

- **Hybrid Deep Learning Core**:
  - **ResUnet1D** for precise signal segmentation (P, QRS, T waves).
  - **ProtoNet1D** for few-shot classification of rare cardiac conditions.
- **Generative AI Interpretation**:
  - Uses **Groq (Llama-3)** to generate structured, easy-to-understand medical reports.
  - Auto-generated **one-line summaries** considering all detected patterns.
- **Smart Analysis**:
  - Displays **Top-5 condition matches** with similarity scores.
  - Calculates key cardiac metrics (Heart Rate, PR, QRS, QT intervals).
- **Sharing & Reporting**:
  - **Copy Results**: Instant clipboard copy of the full report.
  - **Gmail Integration**: Direct report composition with formatted text.
  - **WhatsApp Integration**: Share analysis summaries directly to WhatsApp.
- **User System**:
  - Secure user login/signup history.
  - Admin dashboard for managing all analyses.

---

## 🛠️ Quick Start

### 1. Prerequisites
- Python 3.10 or higher
- A [Groq API Key](https://console.groq.com/keys) (Free)

### 2. Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/yourusername/pulseAI.git
    cd pulseAI
    ```

2.  **Create a virtual environment**:
    ```bash
    python -m venv venv
    
    # Windows
    venv\Scripts\activate
    
    # Mac/Linux
    source venv/bin/activate
    ```

3.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure Environment**:
    Create a `.env` file in the root directory:
    ```bash
    copy .env.example .env
    ```
    Open `.env` and add your Groq API key:
    ```ini
    GROQ_API_KEY=gsk_your_actual_api_key_here
    ```

### 3. Running the App

Start the Flask server:
```bash
python run.py
```
Access the application at: **http://localhost:5001**

> **Note**: On the first run, the application will automatically create the SQLite database (`pulseai.db`) and a default admin account.

---

## 📖 Usage Guide

### User Workflow
1.  **Login/Signup**: Create a new account or log in.
2.  **Upload ECG**: Upload an ECG image (`.jpg`, `.png`), CSV, or `.npy` file.
3.  **Analyze**: The system processes the file in real-time.
    - **Segmentation Plot**: Visualizes P, QRS, T waves.
    - **AI Description**: Reads the cardiac pattern in plain English.
    - **Top 5 Matches**: Shows the most likely conditions with confidence %.
4.  **Share**:
    - Click **"Copy Results"** to paste the report anywhere.
    - Click **"Share via Email"** to open a pre-filled Gmail draft.
    - Click **"Share via WhatsApp"** to send a summary message.

### Admin Dashboard
Access `http://localhost:5001/admin` to view all user analyses.
- **Default Credentials**:
  - Username: `admin`
  - Password: `admin123`

---

## 🔧 Troubleshooting

- **Login redirects to home instead of analysis?**
  - Restart the server (`Ctrl+C` then `python run.py`) to clear any cached routes.
  
- **Gmail share opens a blank tab?**
  - Ensure you are logged into a Google account in your browser. The link uses the standard Gmail compose URL.

- **"Groq API Key not found"?**
  - Make sure your `.env` file is named correctly (not `.env.txt`) and contains `GROQ_API_KEY=...`.

---

## 🏗️ Tech Stack

- **Backend**: Flask, Python, SQLAlchemy
- **AI/ML**: PyTorch (Deep Learning), LangChain + Groq (LLM)
- **Frontend**: TailwindCSS, JavaScript (Vanilla)
- **Database**: SQLite

---

## 📂 Project Structure

A high-level overview of the project's directory structure:

```
pulseAI/
├── api/                  # Vercel serverless function entry point
├── app/                  # Main application package
│   ├── services/         # Business logic and AI services
│   │   ├── ai_describer.py       # LLM integration (Groq) for ECG report generation
│   │   ├── ecg_classifier.py     # Core ECG classification pipeline
│   │   ├── ecg_models.py         # PyTorch model definitions (ResNet, ProtoNet)
│   │   ├── ecg_processor.py      # Signal processing and segmentation logic
│   │   └── prototypes.pt         # Pre-computed prototypes for few-shot classification
│   ├── __init__.py      # Flask app factory and initialization
│   ├── config.py        # Application configuration settings
│   ├── models.py        # Database models (User, Analysis, AdminUser)
│   └── routes.py        # Web routes and API endpoints
├── docs/                 # Documentation files
├── static/               # Static assets (CSS, JS, Images)
├── templates/            # HTML templates (Jinja2)
├── tests/                # Unit and integration tests
├── .env                  # Environment variables (API keys, secrets)
├── requirements.txt      # Python dependencies
├── run.py                # Application entry point
└── README.md             # Project documentation
```

### Key Files Description

| File | Description |
| :--- | :--- |
| **`app/routes.py`** | Defines all web routes (e.g., `/`, `/analyse`) and API endpoints (e.g., `/api/upload`). Handles request processing and response generation. |
| **`app/models.py`** | Contains SQLAlchemy database models: `User` (public users), `Analysis` (ECG records), and `AdminUser` (admin access). |
| **`app/services/ecg_classifier.py`** | The central service for ECG analysis. Orchestrates signal processing, model inference, and result formatting. |
| **`app/services/ai_describer.py`** | Integrates with Groq API to generate natural language medical interpretations based on classification results. |
| **`run.py`** | The entry point to start the Flask development server. |
| **`config.py`** | Manages configuration for different environments (local vs. Vercel), including file paths and database URIs. |

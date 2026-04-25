import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration."""
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    IS_VERCEL = os.environ.get('VERCEL', False)

    # Upload settings — use /tmp on Vercel (read-only filesystem)
    if IS_VERCEL:
        UPLOAD_FOLDER = '/tmp/uploads'
        PROCESSED_FOLDER = '/tmp/uploads/processed'
    else:
        UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
        PROCESSED_FOLDER = os.path.join(BASE_DIR, 'uploads', 'processed')

    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf', 'csv', 'npy'}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB max

    # Database — use /tmp on Vercel
    if IS_VERCEL:
        SQLALCHEMY_DATABASE_URI = 'sqlite:////tmp/pulseai.db'
    else:
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'pulseai.db')}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Secret key
    SECRET_KEY = os.environ.get('SECRET_KEY', 'pulse-ai-dev-secret-key-2024')

    # Model settings
    MODEL_CONFIDENCE_THRESHOLD = 0.6
    SEGMENTATION_MODEL_PATH = os.path.join(BASE_DIR, 'checkpoints', 'sota_encoder.pth')
    CLASSIFICATION_MODEL_PATH = os.path.join(BASE_DIR, 'checkpoints', 'best_protonet.pth')
    PROTOTYPES_PATH = os.path.join(BASE_DIR, 'prototypes.pt')

    # Groq AI
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
    GROQ_MODEL = os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile')

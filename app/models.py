from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(db.Model):
    """Public user (session-based login with name/email/phone)."""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    analyses = db.relationship('Analysis', backref='user', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
        }


class Analysis(db.Model):
    """Stores each ECG analysis record."""
    __tablename__ = 'analyses'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    original_filename = db.Column(db.String(255), nullable=False)
    image_path = db.Column(db.String(512), nullable=False)
    processed_image_path = db.Column(db.String(512), nullable=True)
    classification = db.Column(db.String(100), nullable=True)
    confidence = db.Column(db.Float, nullable=True)
    heart_rate = db.Column(db.String(50), nullable=True)
    pr_interval = db.Column(db.String(50), nullable=True)
    qrs_duration = db.Column(db.String(50), nullable=True)
    qt_interval = db.Column(db.String(50), nullable=True)
    status = db.Column(db.String(20), default='pending')  # pending, processing, completed, failed
    # New ML fields
    segmentation_plot = db.Column(db.Text, nullable=True)       # base64 PNG
    ai_description = db.Column(db.Text, nullable=True)          # LangChain/Groq output
    predicted_code = db.Column(db.String(20), nullable=True)     # e.g. AFIB, NORM
    top5_matches = db.Column(db.Text, nullable=True)             # JSON string
    summary = db.Column(db.Text, nullable=True)                  # One-liner from AI
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        import json as _json
        top5 = []
        if self.top5_matches:
            try:
                top5 = _json.loads(self.top5_matches)
            except Exception:
                pass
        return {
            'id': self.id,
            'user_id': self.user_id,
            'original_filename': self.original_filename,
            'image_path': self.image_path,
            'processed_image_path': self.processed_image_path,
            'classification': self.classification,
            'confidence': self.confidence,
            'metrics': {
                'hr': self.heart_rate or '--',
                'pr': self.pr_interval or '--',
                'qrs': self.qrs_duration or '--',
                'qt': self.qt_interval or '--',
            },
            'status': self.status,
            'segmentation_plot': self.segmentation_plot,
            'ai_description': self.ai_description or '',
            'summary': self.summary or '',
            'predicted_code': self.predicted_code or '',
            'top5': top5,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'updated_at': self.updated_at.strftime('%Y-%m-%d %H:%M:%S') if self.updated_at else None,
        }


class AdminUser(db.Model):
    """Admin authentication."""
    __tablename__ = 'admin_users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
        }

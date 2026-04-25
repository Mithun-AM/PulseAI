import os
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask
from .config import Config
from .models import db, AdminUser, User

# Configure logging
log_handlers = [logging.StreamHandler()]
if not os.environ.get('VERCEL'):
    if not os.path.exists('logs'):
        os.makedirs('logs', exist_ok=True)
    log_handlers.append(RotatingFileHandler('logs/pulseAI.log', maxBytes=10485760, backupCount=3))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=log_handlers
)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder='../templates', static_folder='../static')
app.config.from_object(Config)

# Initialize database
db.init_app(app)

# Ensure upload directories exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROCESSED_FOLDER'], exist_ok=True)

# Create tables and admin user
with app.app_context():
    db.create_all()
    # Create default admin if none exists
    if not AdminUser.query.first():
        admin = AdminUser(username='admin', email='admin@pulseai.com')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        logger.info('Default admin user created (admin / admin123)')

# Import routes at the bottom to avoid circular imports
# We use a try/except or just standard import. 
# Since routes.py will import 'app', we need to be careful.
# But 'app' is created above. So when routes imports 'app', it gets this instance.
# Then we import routes here so the decorators run.
from . import routes

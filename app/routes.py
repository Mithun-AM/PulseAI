import os
import json
import uuid
import urllib.parse
from flask import render_template, request, jsonify, redirect, url_for, session, send_from_directory, current_app
from werkzeug.utils import secure_filename
from . import app, logger
from .models import db, Analysis, AdminUser, User
from .services.ecg_processor import allowed_file
from .services.ecg_classifier import classify_ecg
from .services.report_generator import ReportGenerator
from .services.email_service import EmailService
from .services.whatsapp_alert import WhatsAppService
from .services.storage_service import StorageService

# ===========================
# Context Processor
# ===========================

@app.context_processor
def inject_user():
    user = None
    if session.get('user_id'):
        user = db.session.get(User, session['user_id'])
    return dict(current_user=user)


# ===========================
# Public Routes
# ===========================

@app.route('/')
def home():
    logger.info('Home page accessed')
    return render_template('index.html')


@app.route('/analyse')
def analyse():
    if not session.get('user_id'):
        return redirect('/login')
    logger.info('Analyse page accessed')
    return render_template('analyse.html')


@app.route('/results')
def results():
    logger.info('Results page accessed')
    return render_template('results.html')


@app.route('/about')
def about():
    logger.info('About page accessed')
    return render_template('about.html')


# ===========================
# User Auth Routes (Session-Based)
# ===========================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()

        if not name or not email or not phone:
            return render_template('login.html', error='All fields are required.')

        # Find existing user by email or create new
        user = User.query.filter_by(email=email).first()
        if user:
            # Update name/phone if they changed
            user.name = name
            user.phone = phone
            db.session.commit()
            logger.info(f'Existing user logged in: {email}')
        else:
            user = User(name=name, email=email, phone=phone)
            db.session.add(user)
            db.session.commit()
            logger.info(f'New user created: {email}')

        # Set session
        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_email'] = user.email

        return redirect(url_for('analyse'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)
    session.pop('user_email', None)
    logger.info('User logged out')
    return redirect(url_for('home'))


@app.route('/profile')
def profile():
    if not session.get('user_id'):
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])
    if not user:
        session.clear()
        return redirect(url_for('login'))
    analyses = Analysis.query.filter_by(user_id=user.id).order_by(Analysis.created_at.desc()).all()
    return render_template('profile.html', user=user, analyses=analyses)


# ===========================
# API Routes
# ===========================

@app.route('/api/results', methods=['GET'])
def api_results():
    """Return all analyses as JSON for the results page."""
    analyses = Analysis.query.order_by(Analysis.created_at.desc()).all()
    return jsonify([a.to_dict() for a in analyses])

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle ECG file upload and run real ML analysis pipeline."""
    logger.info('File upload request received')

    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename, app.config['ALLOWED_EXTENSIONS']):
        return jsonify({'error': 'File type not allowed. Use JPG, PNG, CSV, or NPY.'}), 400

    try:
        # Generate unique filename and save
        ext = file.filename.rsplit('.', 1)[1].lower()
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(filepath)
        logger.info(f'File saved: {filepath}')

        # Create analysis record — link to logged-in user if available
        analysis = Analysis(
            original_filename=secure_filename(file.filename),
            image_path=unique_name,
            status='processing',
            user_id=session.get('user_id')
        )
        db.session.add(analysis)
        db.session.commit()

        # Re-open file for the classifier (saved copy)
        from werkzeug.datastructures import FileStorage
        with open(filepath, 'rb') as f:
            file_storage = FileStorage(
                stream=f,
                filename=file.filename,
                content_type=file.content_type
            )
            result = classify_ecg(file_storage)

        # Update analysis record with real ML results
        analysis.classification = result['classification']
        analysis.confidence = result['confidence']
        analysis.heart_rate = result['metrics']['hr']
        analysis.pr_interval = result['metrics']['pr']
        analysis.qrs_duration = result['metrics']['qrs']
        analysis.qt_interval = result['metrics']['qt']
        analysis.status = result['status']
        analysis.segmentation_plot = result.get('segmentation_plot')
        analysis.ai_description = result.get('ai_description', '')
        analysis.summary = result.get('summary', '')
        analysis.predicted_code = result.get('predicted_code', '')
        analysis.top5_matches = json.dumps(result.get('top5', []))
        db.session.commit()

        # ====================================================
        # NEW: Automated Clinical Reporting & Emailing Pipeline
        # ====================================================
        try:
            reports_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'reports')
            report_gen = ReportGenerator(reports_dir)
            
            # Prepare data for report
            patient_name = request.form.get('name', 'Not Provided')
            patient_email = request.form.get('email', 'N/A')
            patient_phone = request.form.get('phone', 'N/A')
            
            report_data = {
                'id': analysis.id,
                'classification': analysis.classification,
                'heart_rate': analysis.heart_rate,
                'pr_interval': analysis.pr_interval,
                'qrs_duration': analysis.qrs_duration,
                'qt_interval': analysis.qt_interval,
                'ai_description': analysis.ai_description,
                'summary': result.get('summary', ''),
                'top5': result.get('top5', []),
                'status': analysis.status,
                'patient_name': patient_name,
                'patient_email': patient_email,
                'patient_phone': patient_phone
            }
            
            # Generate PDF
            report_path = report_gen.generate(report_data, original_image_path=filepath)
            logger.info(f"Clinical report generated: {report_path}")

            # Send Email if provided
            patient_email = request.form.get('email')
            patient_name = request.form.get('name', 'Patient')
            if patient_email:
                # Get consistent data for alerts
                ai_summary = result.get('summary', '') or analysis.classification
                ai_explanation = result.get('ai_description', '') or "No specific interpretation available."
                top5_list = result.get('top5', [])
                
                email_service = EmailService()
                success = email_service.send_report(
                    patient_email, 
                    report_path, 
                    patient_name=patient_name, 
                    summary=ai_summary,
                    explanation=ai_explanation,
                    top5=top5_list
                )
                if success:
                    logger.info(f"Report emailed to: {patient_email}")
                else:
                    logger.warning(f"Failed to email report to: {patient_email}")

            # Send WhatsApp if provided
            patient_phone = request.form.get('phone')
            if patient_phone:
                # Upload to Cloud Storage first for a public URL
                storage_service = StorageService()
                report_filename = f"pulseai_report_{analysis.id}.pdf"
                public_report_url = storage_service.upload_report(report_path, report_filename)
                
                # Use Supabase public URL for the WhatsApp message
                report_url_for_msg = public_report_url
                
                # Get consistent data for alerts
                ai_summary = result.get('summary', '') or analysis.classification
                ai_explanation = result.get('ai_description', '') or "No specific interpretation available."
                top5_list = result.get('top5', [])
                
                whatsapp_service = WhatsAppService()
                whatsapp_service.send_alert(
                    patient_phone, 
                    analysis.classification, 
                    analysis.confidence, 
                    report_url_for_msg,
                    summary=ai_summary,
                    top5=top5_list,
                    explanation=ai_explanation
                )

            # Alert Doctor if critical (e.g., AFIB, PVC, RBBB)
            critical_conditions = ['Atrial Fibrillation', 'Atrial Flutter', 'Ventricular Premature Beats', 'AFIB', 'AFL']
            if analysis.classification in critical_conditions:
                doctor_phone = os.getenv('ALERT_DOCTOR_PHONE')
                if doctor_phone:
                    whatsapp_service = WhatsAppService()
                    whatsapp_service.alert_doctor(doctor_phone, "Patient", analysis.classification)

        except Exception as report_err:
            logger.error(f"Reporting pipeline failed: {str(report_err)}")
        # ====================================================

        logger.info(f'Analysis complete: {result["classification"]} ({result["confidence"]}%)')

        return jsonify({
            'id': analysis.id,
            'classification': result['classification'],
            'description': result['description'],
            'summary': result.get('summary', ''),
            'confidence': result['confidence'],
            'metrics': result['metrics'],
            'status': result['status'],
            'image_url': f'/uploads/{unique_name}',
            'segmentation_plot': result.get('segmentation_plot'),
            'ai_description': result.get('ai_description', ''),
            'predicted_code': result.get('predicted_code', ''),
            'top5': result.get('top5', []),
            'report_url': f'/uploads/reports/pulseai_report_{analysis.id}.pdf',
        })

    except Exception as e:
        logger.error(f'Upload/analysis failed: {str(e)}')
        return jsonify({'error': f'Analysis failed: {str(e)}'}), 500


@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    """Serve uploaded images and generated reports."""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/api/analysis/<int:analysis_id>', methods=['GET'])
def get_analysis(analysis_id):
    """Get a single analysis result."""
    analysis = Analysis.query.get_or_404(analysis_id)
    return jsonify(analysis.to_dict())


@app.route('/api/share-email', methods=['POST'])
def share_email():
    """Generate a Gmail compose URL with formatted analysis results."""
    data = request.get_json()
    analysis_id = data.get('analysis_id')
    recipient = data.get('email', '')

    analysis = Analysis.query.get_or_404(analysis_id)

    ai_summary = analysis.ai_description or ''

    subject = f"PulseAI ECG Analysis Report - {analysis.classification or 'Pending'}"
    body = (
        f"PulseAI ECG Analysis Report\n"
        f"========================================\n\n"
        f"Patient File: {analysis.original_filename}\n"
        f"Analysis Date: {analysis.created_at.strftime('%B %d, %Y at %I:%M %p') if analysis.created_at else 'N/A'}\n\n"
    )
    if analysis.summary:
        body += (
            f"Condition: {analysis.summary}\n\n"
        )
    
    if analysis.ai_description:
        body += (
            f"DETAILED ANALYSIS\n"
            f"-----------------\n"
            f"{analysis.ai_description}\n\n"
        )

    if analysis.top5_matches:
        try:
            top5 = json.loads(analysis.top5_matches)
            if top5:
                body += (
                    f"TOP DIFFERENTIAL DIAGNOSES\n"
                    f"--------------------------\n"
                )
                for i, item in enumerate(top5[:5], 1):
                    condition = item.get('condition', 'Unknown')
                    code = item.get('code', '')
                    body += f"{i}. {condition} ({code})\n"
                body += "\n"
        except Exception as e:
            logger.error(f"Error parsing top5_matches for email: {e}")

    body += (
        f"========================================\n"
        f"This report was generated by PulseAI - Hybrid Deep Learning for ECG Analysis.\n"
        f"DSCE Bengaluru | For screening purposes only.\n"
    )

    # Send to both user and base email
    base_email = 'Darshankumarr03@gmail.com'
    if recipient:
        to_list = f"{recipient},{base_email}"
    else:
        to_list = base_email

    # Build Gmail compose URL with proper encoding
    params = urllib.parse.urlencode({
        'view': 'cm',
        'fs': '1',
        'to': to_list,
        'su': subject,
        'body': body,
    }, quote_via=urllib.parse.quote)
    gmail_url = f'https://mail.google.com/mail/?{params}'

    return jsonify({'mailto': gmail_url, 'subject': subject, 'body': body})


@app.route('/api/share-whatsapp', methods=['POST'])
def share_whatsapp():
    """Generate a WhatsApp share link with formatted analysis results."""
    data = request.get_json()
    analysis_id = data.get('analysis_id')
    phone = data.get('phone', '')

    analysis = Analysis.query.get_or_404(analysis_id)

    ai_summary = analysis.ai_description or ''
    # Same content as email share
    message = (
        f"*PulseAI ECG Analysis Report*\n"
        f"========================================\n\n"
        f"Patient File: {analysis.original_filename}\n"
        f"Analysis Date: {analysis.created_at.strftime('%B %d, %Y at %I:%M %p') if analysis.created_at else 'N/A'}\n\n"
    )
    if analysis.summary:
        message += (
            f"*Condition:* {analysis.summary}\n\n"
        )

    if analysis.ai_description:
        message += (
            f"*DETAILED ANALYSIS*\n"
            f"-----------------\n"
            f"{analysis.ai_description}\n\n"
        )

    if analysis.top5_matches:
        try:
            top5 = json.loads(analysis.top5_matches)
            if top5:
                message += (
                    f"*TOP DIFFERENTIAL DIAGNOSES*\n"
                    f"--------------------------\n"
                )
                for i, item in enumerate(top5[:5], 1):
                    condition = item.get('condition', 'Unknown')
                    code = item.get('code', '')
                    message += f"{i}. {condition} ({code})\n"
                message += "\n"
        except Exception as e:
            logger.error(f"Error parsing top5_matches for WhatsApp: {e}")

    message += (
        f"========================================\n"
        f"_Generated by PulseAI - DSCE Bengaluru_\n"
        f"_For screening purposes only_"
    )

    # Clean phone number
    clean_phone = ''.join(filter(str.isdigit, phone))
    if clean_phone:
        wa_url = f"https://wa.me/{clean_phone}?text={urllib.parse.quote(message)}"
    else:
        wa_url = f"https://wa.me/?text={urllib.parse.quote(message)}"

    return jsonify({'whatsapp_url': wa_url, 'message': message})


# ===========================
# Admin Routes
# ===========================

@app.route('/admin')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    analyses = Analysis.query.order_by(Analysis.created_at.desc()).all()
    return render_template('admin/dashboard.html', analyses=analyses)


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = AdminUser.query.filter_by(username=username).first()

        if admin and admin.check_password(password):
            session['admin_logged_in'] = True
            session['admin_username'] = admin.username
            logger.info(f'Admin login: {username}')
            return redirect(url_for('admin_dashboard'))

        logger.warning(f'Failed admin login attempt: {username}')
        return render_template('admin/login.html', error='Invalid credentials')

    return render_template('admin/login.html')


@app.route('/admin/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


# Admin API endpoints
@app.route('/admin/api/analyses', methods=['GET'])
def admin_get_analyses():
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401
    analyses = Analysis.query.order_by(Analysis.created_at.desc()).all()
    return jsonify([a.to_dict() for a in analyses])


@app.route('/admin/api/analysis/<int:analysis_id>', methods=['DELETE'])
def admin_delete_analysis(analysis_id):
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    analysis = Analysis.query.get_or_404(analysis_id)

    # Delete associated files
    try:
        img_path = os.path.join(app.config['UPLOAD_FOLDER'], analysis.image_path)
        if os.path.exists(img_path):
            os.remove(img_path)
        if analysis.processed_image_path:
            proc_path = os.path.join(app.config['PROCESSED_FOLDER'], analysis.processed_image_path)
            if os.path.exists(proc_path):
                os.remove(proc_path)
    except Exception as e:
        logger.warning(f'Error deleting files: {str(e)}')

    db.session.delete(analysis)
    db.session.commit()
    logger.info(f'Analysis {analysis_id} deleted')
    return jsonify({'message': 'Deleted successfully'})


@app.route('/admin/api/analysis/<int:analysis_id>', methods=['PUT'])
def admin_update_analysis(analysis_id):
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    analysis = Analysis.query.get_or_404(analysis_id)
    data = request.get_json()

    if 'classification' in data:
        analysis.classification = data['classification']
    if 'confidence' in data:
        analysis.confidence = data['confidence']
    if 'heart_rate' in data:
        analysis.heart_rate = data['heart_rate']
    if 'status' in data:
        analysis.status = data['status']

    db.session.commit()
    logger.info(f'Analysis {analysis_id} updated')
    return jsonify(analysis.to_dict())


@app.route('/admin/api/stats', methods=['GET'])
def admin_stats():
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Unauthorized'}), 401

    total = Analysis.query.count()
    completed = Analysis.query.filter_by(status='completed').count()
    failed = Analysis.query.filter_by(status='failed').count()

    # Average confidence
    from sqlalchemy import func
    avg_conf = db.session.query(func.avg(Analysis.confidence)).filter(
        Analysis.confidence.isnot(None)
    ).scalar() or 0

    return jsonify({
        'total_analyses': total,
        'completed': completed,
        'failed': failed,
        'average_confidence': round(avg_conf, 1),
    })




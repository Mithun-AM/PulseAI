import os
import logging
import telebot
from threading import Thread
import requests
from io import BytesIO
from werkzeug.datastructures import FileStorage
import json

from ..services.ecg_classifier import classify_ecg
from ..services.report_generator import ReportGenerator

logger = logging.getLogger(__name__)

class TelegramBot:
    """Telegram Bot for remote ECG analysis and reporting."""
    
    def __init__(self, token):
        self.bot = telebot.TeleBot(token)
        self.user_states = {} # chat_id -> { 'step': 'name', 'name': '', 'phone': '', 'email': '' }
        
        # Setup handlers
        self._setup_handlers()

    def _setup_handlers(self):
        @self.bot.message_handler(commands=['start', 'help'])
        def send_welcome(message):
            welcome_text = (
                "🏥 *Welcome to PulseAI ECG Assistant*\n\n"
                "I can analyze your ECG images and provide instant clinical reports.\n\n"
                "To get started, please tell me your *Full Name*:"
            )
            self.user_states[message.chat.id] = {'step': 'name'}
            self.bot.reply_to(message, welcome_text, parse_mode='Markdown')

        @self.bot.message_handler(func=lambda message: message.chat.id in self.user_states and self.user_states[message.chat.id]['step'] in ['name', 'phone', 'email'])
        def capture_details(message):
            chat_id = message.chat.id
            state = self.user_states[chat_id]
            
            if state['step'] == 'name':
                state['name'] = message.text
                state['step'] = 'phone'
                self.bot.reply_to(message, "Great! Now, what is your *Phone Number* (with +91)?", parse_mode='Markdown')
            
            elif state['step'] == 'phone':
                state['phone'] = message.text
                state['step'] = 'email'
                self.bot.reply_to(message, "Finally, what is your *Email Address*?", parse_mode='Markdown')
                
            elif state['step'] == 'email':
                state['email'] = message.text
                state['step'] = 'ready'
                confirm_text = (
                    "✅ *Registration Complete!*\n\n"
                    f"👤 *Name:* {state['name']}\n"
                    f"📱 *Phone:* {state['phone']}\n"
                    f"📧 *Email:* {state['email']}\n\n"
                    "Now, you can send me an *ECG Image* (photo) to receive an instant analysis!"
                )
                self.bot.reply_to(message, confirm_text, parse_mode='Markdown')

        @self.bot.message_handler(content_types=['photo'])
        def handle_ecg_photo(message):
            chat_id = message.chat.id
            if chat_id not in self.user_states or self.user_states[chat_id]['step'] != 'ready':
                self.bot.reply_to(message, "Please use /start to register your details before sending an ECG.")
                return

            self.bot.reply_to(message, "🔍 *PulseAI is analyzing your ECG...*", parse_mode='Markdown')
            
            try:
                # 1. Download photo
                file_info = self.bot.get_file(message.photo[-1].file_id)
                downloaded_file = self.bot.download_file(file_info.file_path)
                
                # 2. Convert to FileStorage for our classifier
                file_io = BytesIO(downloaded_file)
                file_storage = FileStorage(
                    stream=file_io,
                    filename="telegram_upload.jpg",
                    content_type="image/jpeg"
                )
                
                # 3. Run analysis
                result = classify_ecg(file_storage)
                
                # 4. Generate PDF Report
                from flask import current_app
                # Since we are outside Flask context, we need to handle paths carefully
                # We'll use absolute paths from current working directory
                reports_dir = os.path.join(os.getcwd(), 'uploads', 'reports')
                if not os.path.exists(reports_dir):
                    os.makedirs(reports_dir)
                
                report_gen = ReportGenerator(reports_dir)
                
                user_info = self.user_states[chat_id]
                report_data = {
                    'id': f"TG-{message.message_id}",
                    'classification': result['classification'],
                    'heart_rate': result['metrics']['hr'],
                    'pr_interval': result['metrics']['pr'],
                    'qrs_duration': result['metrics']['qrs'],
                    'qt_interval': result['metrics']['qt'],
                    'ai_description': result.get('ai_description', ''),
                    'summary': result.get('summary', ''),
                    'top5': result.get('top5', []),
                    'status': result['status'],
                    'patient_name': user_info['name'],
                    'patient_email': user_info['email'],
                    'patient_phone': user_info['phone']
                }
                
                # We won't have the original_image_path easily unless we save it
                temp_img_path = os.path.join(os.getcwd(), 'uploads', f"tg_tmp_{chat_id}.jpg")
                with open(temp_img_path, 'wb') as f:
                    f.write(downloaded_file)
                
                report_path = report_gen.generate(report_data, original_image_path=temp_img_path)
                
                # 5. Send results back to Telegram
                top5_findings = ""
                if result.get('top5'):
                    top5_findings = "\n📋 *Top 5 Findings:*\n"
                    for i, match in enumerate(result['top5'][:5], 1):
                        top5_findings += f"{i}. {match.get('condition', 'Unknown')}\n"

                summary_text = (
                    f"📊 *ECG Analysis Result:*\n"
                    f"*{result['classification']}*\n\n"
                    f"📢 *One-Liner:*\n{result.get('summary', '')}\n\n"
                    f"💡 *Basic Explanation:*\n{result.get('ai_description', '')}\n"
                    f"{top5_findings}\n"
                    f"👇 *Below is your detailed Clinical PDF report*"
                )
                self.bot.send_message(chat_id, summary_text, parse_mode='Markdown')
                
                with open(report_path, 'rb') as pdf:
                    self.bot.send_document(chat_id, pdf)
                
                # Cleanup
                if os.path.exists(temp_img_path):
                    os.remove(temp_img_path)
                    
            except Exception as e:
                logger.error(f"Telegram analysis failed: {str(e)}")
                self.bot.reply_to(message, "❌ *Analysis Error:* Sorry, I couldn't process this image. Please ensure it's a clear ECG waveform.")

    def start_polling(self):
        logger.info("Telegram Bot polling started...")
        self.bot.infinity_polling()

def start_bot_thread():
    token = os.environ.get('TELEGRAM_BOT_TOKEN')
    if not token:
        logger.warning("TELEGRAM_BOT_TOKEN not found. Telegram integration disabled.")
        return
    
    bot = TelegramBot(token)
    bot_thread = Thread(target=bot.start_polling, daemon=True)
    bot_thread.start()
    return bot_thread

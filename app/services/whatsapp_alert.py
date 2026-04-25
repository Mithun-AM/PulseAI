import os
import logging
import requests
from typing import Optional
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class WhatsAppService:
    def __init__(self):
        # Provider selection: 'twilio' or 'ultramsg'
        self.provider = os.getenv('WHATSAPP_PROVIDER', 'twilio').lower()
        
        # Twilio Config
        self.twilio_sid = os.getenv('TWILIO_ACCOUNT_SID')
        self.twilio_token = os.getenv('TWILIO_AUTH_TOKEN')
        self.twilio_from = os.getenv('TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')
        
        # UltraMsg Config
        self.ultra_instance = os.getenv('ULTRAMSG_INSTANCE_ID')
        self.ultra_token = os.getenv('ULTRAMSG_TOKEN')
        self.ultra_base = f"https://api.ultramsg.com/{self.ultra_instance}"

        self.client = None
        self.initialized = False

        if self.provider == 'twilio':
            if self.twilio_sid and self.twilio_token:
                try:
                    self.client = Client(self.twilio_sid, self.twilio_token)
                    logger.info("Initializing WhatsAppService with Twilio.")
                    self.initialized = True
                except Exception as e:
                    logger.error(f"Failed to init Twilio: {str(e)}")
            else:
                logger.warning("Twilio credentials missing in .env.")
        
        elif self.provider == 'ultramsg':
            if self.ultra_instance and self.ultra_token:
                logger.info("Initializing WhatsAppService with UltraMsg.")
                self.initialized = True
            else:
                logger.warning("UltraMsg credentials missing in .env.")

    def _normalize_twilio(self, number):
        """Format number for Twilio (whatsapp:+91...)"""
        clean = str(number).strip().replace(" ", "").replace("-", "")
        if not clean.startswith('+'):
            clean = f"+91{clean}" if len(clean) == 10 else f"+{clean}"
        return f"whatsapp:{clean}" if not clean.startswith('whatsapp:') else clean

    def _normalize_ultramsg(self, number):
        """Format number for UltraMsg (digits only with country code)"""
        clean = str(number).strip().replace("+", "").replace(" ", "").replace("-", "")
        if clean.startswith("whatsapp:"):
            clean = clean.replace("whatsapp:", "")
        return f"91{clean}" if len(clean) == 10 else clean

    def send_alert(self, to_number, diagnosis, confidence, report_url=None, summary=None, top5=None, explanation=None):
        """
        Sends a WhatsApp message via the selected provider.
        """
        if not self.initialized:
            logger.error(f"WhatsApp service '{self.provider}' not initialized.")
            return False

        # Build message body
        message_body = f"📢 *PULSE AI: CLINICAL REPORT READY*\n\n"
        message_body += f"*CONDITION:*\n\"{summary or 'Analysis Complete'}\"\n\n"
        
        if top5:
            message_body += f"📋 *TOP 5 FINDINGS:*\n"
            for i, match in enumerate(top5[:5], 1):
                condition = match.get('condition', 'Unknown')
                message_body += f"{i}. {condition}\n"
            message_body += "\n"

        if explanation:
            message_body += f"*INTERPRETATION:*\n{explanation}\n\n"

        message_body += "🏥 _Please consult a doctor with the attached PDF report for a definitive diagnosis._"

        try:
            if self.provider == 'twilio':
                to_formatted = self._normalize_twilio(to_number)
                print(f"DEBUG: Twilio Sending to: {to_formatted}")
                
                message = self.client.messages.create(
                    from_=self.twilio_from,
                    body=message_body,
                    to=to_formatted,
                    media_url=[report_url] if (report_url and str(report_url).startswith('http')) else None
                )
                logger.info(f"Twilio message sent: {message.sid}")
                return True

            elif self.provider == 'ultramsg':
                to_formatted = self._normalize_ultramsg(to_number)
                print(f"DEBUG: UltraMsg Sending to: {to_formatted}")
                
                if report_url and str(report_url).startswith('http'):
                    endpoint = f"{self.ultra_base}/messages/document"
                    payload = {
                        'token': self.ultra_token,
                        'to': to_formatted,
                        'filename': f"PulseAI_Report.pdf",
                        'document': report_url,
                        'caption': message_body
                    }
                else:
                    endpoint = f"{self.ultra_base}/messages/chat"
                    payload = {
                        'token': self.ultra_token,
                        'to': to_formatted,
                        'body': message_body
                    }
                
                response = requests.post(endpoint, data=payload)
                return response.status_code == 200

        except Exception as e:
            logger.error(f"WhatsApp {self.provider} failed: {str(e)}")
            return False

    def alert_doctor(self, doctor_phone, patient_name, diagnosis):
        """Urgent notification for doctor."""
        if not self.initialized: return False
        
        message = f"🚨 *PULSE AI ALERT*\n\nPatient {patient_name} shows {diagnosis}. Review immediately."
        
        try:
            if self.provider == 'twilio':
                self.client.messages.create(
                    from_=self.twilio_from,
                    body=message,
                    to=self._normalize_twilio(doctor_phone)
                )
                return True
            else:
                requests.post(f"{self.ultra_base}/messages/chat", data={
                    'token': self.ultra_token,
                    'to': self._normalize_ultramsg(doctor_phone),
                    'body': message
                })
                return True
        except:
            return False

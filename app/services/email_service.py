import smtplib
import os
from email.message import EmailMessage

class EmailService:
    """Handles automated clinical report delivery via email."""

    def __init__(self):
        self.sender = os.environ.get('GMAIL_SENDER', '')
        self.password = os.environ.get('GMAIL_PASSWORD', '') # App Password
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 465

    def send_report(self, recipient_email, report_path, patient_name="Patient", summary=None, explanation=None, top5=None):
        """Sends the generated PDF report as an attachment with a glamorous HTML body."""
        if not self.sender or not self.password:
            print("ERROR: GMAIL_SENDER or GMAIL_PASSWORD not configured in .env")
            return False

        if not recipient_email:
            print("ERROR: No recipient email provided")
            return False

        msg = EmailMessage()
        msg['Subject'] = f"PulseAI Clinical Report - {patient_name}"
        msg['From'] = f"PulseAI Diagnostics <{self.sender}>"
        msg['To'] = recipient_email

        # --- PLAIN TEXT FALLBACK ---
        summary_text = f"\nDiagnostic Summary:\n\"{summary}\"\n" if summary else ""
        content_plain = f"""Dear {patient_name},

Your PulseAI clinical diagnostic report for the uploaded ECG is now available.
{summary_text}
Attached to this email, you will find a professional PDF containing a detailed analysis.

Thank you for choosing PulseAI.

Best regards,
The PulseAI Team
"""
        msg.set_content(content_plain)

        # --- GLAMOROUS HTML VERSION ---
        summary_html = ""
        if summary:
            summary_html = f"""
            <div style="background-color: #f8fafc; border-left: 4px solid #2563eb; padding: 20px; border-radius: 8px; margin: 25px 0;">
                <h3 style="margin: 0 0 10px 0; color: #1e293b; font-size: 16px; text-transform: uppercase; letter-spacing: 0.05em;">Diagnostic Summary</h3>
                <p style="margin: 0; color: #334155; font-size: 18px; line-height: 1.6; font-weight: 500; font-style: italic;">
                    "{summary}"
                </p>
            </div>
            """

        explanation_html = ""
        if explanation:
            explanation_html = f"""
            <div style="margin-bottom: 25px;">
                <h3 style="color: #1e293b; font-size: 17px; margin-bottom: 10px;">Interpretation</h3>
                <p style="color: #475569; font-size: 15px; line-height: 1.6;">{explanation}</p>
            </div>
            """

        top5_html = ""
        if top5:
            findings_list = ""
            for i, match in enumerate(top5[:5], 1):
                findings_list += f"<div style='margin-bottom: 8px; color: #334155;'>&bull; {match.get('condition', 'Unknown')}</div>"
            
            top5_html = f"""
            <div style="background-color: #ffffff; border: 1px solid #e2e8f0; padding: 20px; border-radius: 12px; margin-bottom: 25px;">
                <h3 style="margin-top: 0; color: #1e293b; font-size: 17px;">📋 Top Differential Diagnoses:</h3>
                {findings_list}
            </div>
            """

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; line-height: 1.6; color: #334155; margin: 0; padding: 0; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 40px 20px; }}
                .header {{ border-bottom: 2px solid #f1f5f9; padding-bottom: 20px; margin-bottom: 30px; }}
                .logo {{ color: #2563eb; font-size: 24px; font-weight: 800; text-decoration: none; }}
                .footer {{ margin-top: 40px; padding-top: 20px; border-top: 1px solid #f1f5f9; color: #94a3b8; font-size: 14px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <a href="#" class="logo">PulseAI<span style="color: #64748b;">Diagnostics</span></a>
                </div>
                
                <h2 style="color: #1e293b; font-size: 22px; margin-bottom: 10px;">Clinical Report Ready</h2>
                <p style="font-size: 16px;">Dear <strong>{patient_name}</strong>,</p>
                
                {summary_html}
                {explanation_html}
                {top5_html}

                <p style="margin-top: 30px; font-size: 15px;">A professional PDF version is attached to this email for your records.</p>
                
                <div class="footer">
                    Best regards,<br>
                    <strong>The PulseAI Team</strong><br>
                    Advanced AI Cardiac Monitoring
                </div>
            </div>
        </body>
        </html>
        """
        msg.add_alternative(html_content, subtype='html')

        # Attach the PDF
        if os.path.exists(report_path):
            with open(report_path, 'rb') as f:
                file_data = f.read()
                file_name = os.path.basename(report_path)
            
            msg.add_attachment(
                file_data,
                maintype='application',
                subtype='pdf',
                filename=file_name
            )
        else:
            print(f"ERROR: Report file not found at {report_path}")
            return False

        try:
            with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port) as smtp:
                smtp.login(self.sender, self.password)
                smtp.send_message(msg)
            print(f"SUCCESS: Report sent to {recipient_email}")
            return True
        except Exception as e:
            print(f"ERROR: Failed to send email: {e}")
            return False

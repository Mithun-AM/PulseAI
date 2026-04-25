from app import app, logger
from app.services.telegram_service import start_bot_thread

if __name__ == '__main__':
    logger.info('Starting PulseAI Flask application')
    
    # Start Telegram Bot in background
    start_bot_thread()
    
    # use_reloader=False because torch/scipy imports touch many stdlib files
    # which triggers watchdog restarts and kills in-flight ML requests.
    # Restart the server manually after code changes.
    app.run(debug=True, port=5001, host="0.0.0.0", use_reloader=False)

# run_email_alerts.py
import schedule
import time
import logging
from datetime import datetime
from alerts import alert_system
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup logging without emojis for Windows compatibility
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('email_alerts.log'),
        logging.StreamHandler()
    ]
)

def job_low_stock_check():
    """Check for low stock items"""
    logging.info("[ALERT] Running low stock check...")
    try:
        alert_count = alert_system.check_low_stock()
        logging.info(f"[SUCCESS] Low stock check completed. Found {alert_count} items.")
    except Exception as e:
        logging.error(f"[ERROR] Error in low stock check: {e}")

def job_daily_summary():
    """Send daily summary"""
    logging.info("[SUMMARY] Sending daily summary...")
    try:
        alert_system.send_daily_summary()
        logging.info("[SUCCESS] Daily summary sent successfully.")
    except Exception as e:
        logging.error(f"[ERROR] Error sending daily summary: {e}")

def job_test_email():
    """Send test email to verify system is working"""
    logging.info("[TEST] Sending test email...")
    try:
        from email_notifier import email_notifier
        recipient = os.getenv('MAIL_USERNAME')
        if recipient:
            success = email_notifier.send_test_email(recipient)
            if success:
                logging.info("[SUCCESS] Test email sent successfully.")
            else:
                logging.warning("[WARNING] Test email failed.")
    except Exception as e:
        logging.error(f"[ERROR] Error sending test email: {e}")

# Schedule jobs
schedule.every().day.at("09:00").do(job_low_stock_check)      # 9 AM
schedule.every().day.at("17:00").do(job_low_stock_check)      # 5 PM
schedule.every().day.at("18:00").do(job_daily_summary)        # 6 PM
schedule.every().monday.at("08:00").do(job_test_email)        # Monday 8 AM

# Run once on startup
logging.info("=" * 50)
logging.info("STARTING EMAIL ALERT SCHEDULER")
logging.info(f"Email: {os.getenv('MAIL_USERNAME')}")
logging.info("Low stock checks: 9 AM, 5 PM")
logging.info("Daily summary: 6 PM")
logging.info("Test email: Monday 8 AM")
logging.info("=" * 50)

# Run initial checks
job_low_stock_check()
job_test_email()

logging.info("Scheduler running. Press Ctrl+C to stop.")

# Keep the scheduler running
try:
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute
except KeyboardInterrupt:
    logging.info("Scheduler stopped by user.")
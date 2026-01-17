# run_scheduler.py
import schedule
import time
import logging
from datetime import datetime
from alerts import alert_system

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def run_daily_check():
    """Run daily alert check"""
    logging.info("Running scheduled daily check...")
    try:
        alert_system.run_daily_check()
        logging.info("Daily check completed successfully")
    except Exception as e:
        logging.error(f"Error in daily check: {e}")

# Schedule daily check at 9:00 AM
schedule.every().day.at("09:00").do(run_daily_check)

# Also run immediately on startup
run_daily_check()

logging.info("Scheduler started. Will run daily at 9:00 AM")

# Keep the script running
while True:
    schedule.run_pending()
    time.sleep(60)  # Check every minute
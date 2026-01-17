import schedule
import time
import logging
from datetime import datetime
from alerts import alert_system

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def run_alert_check():
    """Run the alert check"""
    logger.info("Running scheduled alert check...")
    try:
        alert_system.run_daily_check()
        logger.info("Scheduled alert check completed successfully")
    except Exception as e:
        logger.error(f"Error in scheduled alert check: {str(e)}")

def run_immediate_check():
    """Run immediate alert check (for testing)"""
    logger.info("Running immediate alert check...")
    alert_system.run_daily_check()

def main():
    """Main scheduler function"""
    logger.info("Starting Alert Scheduler...")
    
    # Schedule daily checks at 9:00 AM
    schedule.every().day.at("09:00").do(run_alert_check)
    
    # Schedule hourly checks during business hours (8 AM to 6 PM)
    for hour in range(8, 19):
        schedule.every().day.at(f"{hour:02d}:00").do(run_alert_check)
    
    # For testing: run every 5 minutes
    # schedule.every(5).minutes.do(run_alert_check)
    
    logger.info("Scheduler started. Press Ctrl+C to stop.")
    
    # Initial run
    run_alert_check()
    
    # Keep scheduler running
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user")
    except Exception as e:
        logger.error(f"Scheduler error: {str(e)}")
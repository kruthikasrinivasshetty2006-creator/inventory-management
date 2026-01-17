# fixed_scheduler_windows.py
import schedule
import time
import logging
from datetime import datetime
import sys
import os

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Setup logging WITHOUT EMOJIS for Windows compatibility
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scheduler_windows.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def check_and_import_alerts():
    """Dynamically import and check alerts module"""
    try:
        from alerts import AlertSystem
        alert_system = AlertSystem()
        logger.info("SUCCESS: Successfully imported AlertSystem")
        return alert_system
    except ImportError as e:
        logger.error(f"ERROR: Cannot import alerts: {e}")
        return None
    except Exception as e:
        logger.error(f"ERROR: Error with alerts module: {e}")
        return None

def run_low_stock_check():
    """Run low stock check"""
    logger.info("RUNNING: Running low stock check...")
    
    alert_system = check_and_import_alerts()
    if alert_system:
        try:
            if hasattr(alert_system, 'check_low_stock'):
                alert_count = alert_system.check_low_stock()
                logger.info(f"SUCCESS: Low stock check completed. Found {alert_count} alerts.")
            else:
                logger.error("ERROR: alert_system has no check_low_stock method")
        except Exception as e:
            logger.error(f"ERROR: Error in low stock check: {e}")
    else:
        # Fallback: Direct database check
        logger.info("WARNING: Using fallback low stock check...")
        try:
            import sqlite3
            conn = sqlite3.connect('inventory_system.db')
            cursor = conn.cursor()
            
            # Check low stock
            cursor.execute('''
                SELECT COUNT(*) 
                FROM products 
                WHERE current_stock > 0 AND current_stock <= min_stock_threshold
            ''')
            low_stock = cursor.fetchone()[0]
            
            # Check out of stock
            cursor.execute('''
                SELECT COUNT(*) 
                FROM products 
                WHERE current_stock = 0
            ''')
            out_of_stock = cursor.fetchone()[0]
            
            conn.close()
            
            logger.info(f"INFO: Found {low_stock} low stock and {out_of_stock} out of stock items")
            
        except Exception as e:
            logger.error(f"ERROR: Fallback check failed: {e}")

def run_daily_summary():
    """Send daily summary"""
    logger.info("RUNNING: Running daily summary...")
    
    alert_system = check_and_import_alerts()
    if alert_system:
        try:
            if hasattr(alert_system, 'send_daily_summary'):
                alert_system.send_daily_summary()
                logger.info("SUCCESS: Daily summary sent.")
            else:
                logger.error("ERROR: alert_system has no send_daily_summary method")
        except Exception as e:
            logger.error(f"ERROR: Error in daily summary: {e}")

def run_test():
    """Test function - runs immediately"""
    logger.info("TEST: Running scheduler test...")
    logger.info(f"INFO: Current time: {datetime.now()}")
    logger.info(f"INFO: Working directory: {os.getcwd()}")
    logger.info("SUCCESS: Scheduler is alive and running!")
    
    # Also run a low stock check on startup
    run_low_stock_check()

def main():
    """Main scheduler function"""
    logger.info("STARTING: Starting Fixed Inventory Scheduler")
    logger.info(f"INFO: Started at: {datetime.now()}")
    
    # Run test immediately
    run_test()
    
    # Schedule tasks
    # Check low stock every hour
    schedule.every().hour.do(run_low_stock_check)
    logger.info("SCHEDULED: Low stock check every hour")
    
    # Send daily summary at 18:00 (6 PM)
    schedule.every().day.at("18:00").do(run_daily_summary)
    logger.info("SCHEDULED: Daily summary at 18:00")
    
    # Also send daily summary at 9:00 AM
    schedule.every().day.at("09:00").do(run_daily_summary)
    logger.info("SCHEDULED: Daily summary at 09:00")
    
    logger.info("\nSCHEDULE SUMMARY:")
    logger.info("  - Low stock check: Every hour")
    logger.info("  - Daily summary: 9:00 AM and 6:00 PM")
    logger.info("\nNEXT JOBS:")
    for job in schedule.get_jobs():
        logger.info(f"  - {job}")
    
    logger.info("\nSUCCESS: Scheduler started. Waiting for jobs...")
    logger.info("INFO: Press Ctrl+C to stop\n")
    
    # Keep the script running
    while True:
        schedule.run_pending()
        time.sleep(60)  # Check every minute

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("\nSTOPPED: Scheduler stopped by user")
    except Exception as e:
        logger.error(f"CRASHED: Scheduler crashed: {e}")
        import traceback
        traceback.print_exc()
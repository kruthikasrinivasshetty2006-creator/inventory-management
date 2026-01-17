# alerts.py
import sqlite3
import logging
from datetime import datetime, timedelta
import os
from email_notifier import email_notifier
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class AlertSystem:
    def __init__(self):
        self.db_file = 'inventory_system.db'
    
    def check_low_stock(self):
        """Check for low stock items"""
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        
        # Get admin users for notifications
        admins = conn.execute('''
            SELECT email FROM users 
            WHERE role = 'admin' AND is_active = 1 AND email IS NOT NULL
        ''').fetchall()
        
        admin_emails = [admin['email'] for admin in admins if admin['email']]
        
        # Find low stock items (below minimum threshold but not zero)
        low_stock_items = conn.execute('''
             SELECT p.*, 
            (p.current_stock * 1.0 / p.min_stock_threshold * 100) as stock_percentage
            FROM products p
            WHERE p.current_stock <= p.min_stock_threshold
            AND p.current_stock > 0
            AND p.current_stock < p.min_stock_threshold
        ''').fetchall()
        
        # Send email for each low stock item
        for item in low_stock_items:
            item_dict = dict(item)
            logger.info(f"Sending low stock alert for {item_dict['name']}")
            
            # Send email alert
            email_notifier.send_low_stock_alert(
                product=item_dict,
                current_stock=item_dict['current_stock'],
                min_threshold=item_dict['min_stock_threshold'],
                recipients=admin_emails
            )
            
            # Store alert in database
            self.store_alert(
                product_id=item_dict['id'],
                alert_type='low_stock',
                message=f"Low stock alert: {item_dict['name']} has {item_dict['current_stock']} units left",
                severity='warning'
            )
        
        # Find out of stock items
        out_of_stock = conn.execute('''
            SELECT * FROM products 
            WHERE current_stock = 0
        ''').fetchall()
        
        # Send email for out of stock items
        for item in out_of_stock:
            item_dict = dict(item)
            logger.info(f"Sending out of stock alert for {item_dict['name']}")
            
            # Send email alert
            email_notifier.send_out_of_stock_alert(
                product=item_dict,
                recipients=admin_emails
            )
            
            # Store alert in database
            self.store_alert(
                product_id=item_dict['id'],
                alert_type='out_of_stock',
                message=f"Out of stock alert: {item_dict['name']} has 0 units left",
                severity='critical'
            )
        
        conn.close()
        
        return len(low_stock_items) + len(out_of_stock)
    
    def store_alert(self, product_id, alert_type, message, severity):
        """Store alert in database"""
        conn = sqlite3.connect(self.db_file)
        
        try:
            conn.execute('''
                INSERT INTO alerts (product_id, alert_type, message, severity, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (product_id, alert_type, message, severity))
            conn.commit()
        except Exception as e:
            logger.error(f"Error storing alert: {e}")
        finally:
            conn.close()
    
    def send_daily_summary(self):
        """Send daily summary email to admins"""
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        
        # Get admin emails
        admins = conn.execute('''
            SELECT email FROM users 
            WHERE role = 'admin' AND is_active = 1 AND email IS NOT NULL
        ''').fetchall()
        
        admin_emails = [admin['email'] for admin in admins if admin['email']]
        
        if not admin_emails:
            logger.warning("No admin emails found for daily summary")
            conn.close()
            return
        
        # Get summary data
        summary = conn.execute('''
            SELECT 
                COUNT(*) as total_products,
                SUM(CASE WHEN current_stock > 0 AND current_stock <= min_stock_threshold THEN 1 ELSE 0 END) as low_stock_count,
                SUM(CASE WHEN current_stock = 0 THEN 1 ELSE 0 END) as out_of_stock_count,
                COALESCE(SUM(current_stock * unit_price), 0) as total_inventory_value,
                (SELECT COUNT(*) FROM transactions WHERE DATE(created_at) = DATE('now')) as today_transactions
            FROM products
        ''').fetchone()
        
        # Get critical items
        critical_items = conn.execute('''
            SELECT id, name, sku, current_stock, min_stock_threshold
            FROM products 
            WHERE current_stock <= min_stock_threshold
            ORDER BY current_stock ASC
            LIMIT 10
        ''').fetchall()
        
        # Get recent transactions
        recent_transactions = conn.execute('''
            SELECT t.transaction_type as type, p.name as product_name, 
                   t.quantity, t.total_amount as amount, u.full_name as user_name,
                   strftime('%H:%M', t.created_at) as time
            FROM transactions t
            JOIN products p ON t.product_id = p.id
            JOIN users u ON t.user_id = u.id
            WHERE DATE(t.created_at) = DATE('now')
            ORDER BY t.created_at DESC
            LIMIT 10
        ''').fetchall()
        
        conn.close()
        
        # Prepare summary data
        summary_data = {
            'total_products': summary['total_products'],
            'low_stock_count': summary['low_stock_count'],
            'out_of_stock_count': summary['out_of_stock_count'],
            'total_inventory_value': summary['total_inventory_value'],
            'today_transactions': summary['today_transactions'],
            'critical_items': [dict(item) for item in critical_items],
            'recent_transactions': [dict(t) for t in recent_transactions]
        }
        
        # Send daily summary
        logger.info(f"Sending daily summary to {len(admin_emails)} admins")
        email_notifier.send_daily_summary(summary_data, admin_emails)
    
    def run_daily_check(self):
        """Run all daily checks"""
        logger.info("Starting daily alert check...")
        
        # Check low stock
        alert_count = self.check_low_stock()
        logger.info(f"Processed {alert_count} stock alerts")
        
        # Send daily summary
        self.send_daily_summary()
        
        logger.info("Daily alert check completed")

# Singleton instance
alert_system = AlertSystem()

if __name__ == '__main__':
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run alert check
    alert_system.run_daily_check()
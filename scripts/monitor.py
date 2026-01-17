import sqlite3
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv
import logging
from datetime import datetime, timedelta

load_dotenv()
logger = logging.getLogger(__name__)

class InventoryMonitor:
    def __init__(self):
        self.db_file = 'inventory_system.db'
        
    def check_low_stock(self):
        """Check for low stock items and send alerts"""
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        
        # Find low stock items
        low_stock_items = conn.execute('''
            SELECT p.*, 
                   (p.current_stock * 1.0 / p.min_stock_threshold * 100) as stock_percentage
            FROM products p
            WHERE p.current_stock <= p.min_stock_threshold 
            AND p.current_stock > 0
        ''').fetchall()
        
        # Find out of stock items
        out_of_stock = conn.execute('''
            SELECT * FROM products 
            WHERE current_stock = 0
        ''').fetchall()
        
        conn.close()
        
        alerts = []
        
        # Create alerts for low stock
        for item in low_stock_items:
            alert = {
                'type': 'low_stock',
                'severity': 'warning',
                'product_id': item['id'],
                'product_name': item['name'],
                'sku': item['sku'],
                'current_stock': item['current_stock'],
                'min_threshold': item['min_stock_threshold'],
                'percentage': item['stock_percentage'],
                'message': f"Low stock: {item['name']} ({item['sku']}) has only {item['current_stock']} units left "
                          f"({item['stock_percentage']:.1f}% of minimum threshold)"
            }
            alerts.append(alert)
        
        # Create alerts for out of stock
        for item in out_of_stock:
            alert = {
                'type': 'out_of_stock',
                'severity': 'critical',
                'product_id': item['id'],
                'product_name': item['name'],
                'sku': item['sku'],
                'message': f"Out of stock: {item['name']} ({item['sku']}) has 0 units in stock!"
            }
            alerts.append(alert)
        
        return alerts
    
    def check_expiring_alerts(self):
        """Check for unresolved alerts that need attention"""
        conn = sqlite3.connect(self.db_file)
        conn.row_factory = sqlite3.Row
        
        # Find old unresolved alerts (older than 24 hours)
        old_alerts = conn.execute('''
            SELECT a.*, p.name as product_name, p.sku
            FROM alerts a
            JOIN products p ON a.product_id = p.id
            WHERE a.is_read = 0 
            AND datetime(a.created_at) < datetime('now', '-24 hours')
        ''').fetchall()
        
        conn.close()
        
        return [dict(alert) for alert in old_alerts]
    
    def send_email_alert(self, alerts, recipients=None):
        """Send email alerts for critical stock issues"""
        if not alerts:
            return
        
        if recipients is None:
            recipients = os.getenv('ALERT_RECIPIENTS', '').split(',')
        
        if not recipients or not os.getenv('MAIL_USERNAME'):
            logger.warning("Email configuration not set up")
            return
        
        try:
            # Create email
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f'Inventory Alert - {len(alerts)} items need attention'
            msg['From'] = os.getenv('MAIL_USERNAME')
            msg['To'] = ', '.join(recipients)
            
            # Create HTML content
            html = f'''
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    .alert {{ padding: 15px; margin: 10px 0; border-radius: 5px; }}
                    .warning {{ background-color: #fff3cd; border: 1px solid #ffeaa7; color: #856404; }}
                    .critical {{ background-color: #f8d7da; border: 1px solid #f5c6cb; color: #721c24; }}
                    table {{ border-collapse: collapse; width: 100%; }}
                    th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
                    th {{ background-color: #4361ee; color: white; }}
                </style>
            </head>
            <body>
                <h2>Inventory Alert Report</h2>
                <p>Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                
                <h3>Summary</h3>
                <ul>
                    <li>Total Alerts: {len(alerts)}</li>
                    <li>Critical Alerts: {len([a for a in alerts if a['severity'] == 'critical'])}</li>
                    <li>Warning Alerts: {len([a for a in alerts if a['severity'] == 'warning'])}</li>
                </ul>
                
                <h3>Alert Details</h3>
                <table>
                    <tr>
                        <th>Severity</th>
                        <th>Product</th>
                        <th>SKU</th>
                        <th>Current Stock</th>
                        <th>Minimum</th>
                        <th>Status</th>
                    </tr>
            '''
            
            for alert in alerts:
                html += f'''
                    <tr>
                        <td>
                            <span class="alert {alert['severity']}">
                                {alert['severity'].upper()}
                            </span>
                        </td>
                        <td><strong>{alert['product_name']}</strong></td>
                        <td><code>{alert['sku']}</code></td>
                        <td>{alert.get('current_stock', 0)}</td>
                        <td>{alert.get('min_threshold', 'N/A')}</td>
                        <td>{alert['type'].replace('_', ' ').title()}</td>
                    </tr>
                '''
            
            html += '''
                </table>
                
                <p><em>Please log in to the inventory system to take action.</em></p>
                <p>Best regards,<br>Smart Inventory System</p>
            </body>
            </html>
            '''
            
            msg.attach(MIMEText(html, 'html'))
            
            # Send email
            with smtplib.SMTP(os.getenv('MAIL_SERVER'), int(os.getenv('MAIL_PORT', 587))) as server:
                server.starttls()
                server.login(os.getenv('MAIL_USERNAME'), os.getenv('MAIL_PASSWORD'))
                server.send_message(msg)
            
            logger.info(f"Email alert sent to {len(recipients)} recipients")
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {str(e)}")
    
    def run_monitor(self):
        """Run all monitoring checks"""
        logger.info("Starting inventory monitoring...")
        
        # Check low stock
        alerts = self.check_low_stock()
        
        if alerts:
            logger.info(f"Found {len(alerts)} stock alerts")
            
            # Store alerts in database
            self.store_alerts(alerts)
            
            # Send email for critical alerts
            critical_alerts = [a for a in alerts if a['severity'] == 'critical']
            if critical_alerts:
                self.send_email_alert(critical_alerts)
        
        # Check old unresolved alerts
        old_alerts = self.check_expiring_alerts()
        if old_alerts:
            logger.warning(f"Found {len(old_alerts)} old unresolved alerts")
            self.send_email_alert(old_alerts, subject="Reminder: Unresolved Inventory Alerts")
        
        logger.info("Inventory monitoring completed")
    
    def store_alerts(self, alerts):
        """Store alerts in the database"""
        conn = sqlite3.connect(self.db_file)
        cursor = conn.cursor()
        
        for alert in alerts:
            # Check if similar alert already exists
            existing = cursor.execute('''
                SELECT id FROM alerts 
                WHERE product_id = ? AND alert_type = ? AND is_read = 0
            ''', (alert['product_id'], alert['type'])).fetchone()
            
            if not existing:
                cursor.execute('''
                    INSERT INTO alerts (product_id, alert_type, message, severity)
                    VALUES (?, ?, ?, ?)
                ''', (
                    alert['product_id'],
                    alert['type'],
                    alert['message'],
                    alert['severity']
                ))
        
        conn.commit()
        conn.close()

if __name__ == '__main__':
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run monitor
    monitor = InventoryMonitor()
    monitor.run_monitor()
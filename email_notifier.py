# email_notifier.py
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import logging
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class EmailNotifier:
    def __init__(self):
        self.setup_email_config()
    
    def setup_email_config(self):
        """Load email configuration from environment"""
        self.mail_server = os.getenv('MAIL_SERVER', 'smtp.gmail.com')
        self.mail_port = int(os.getenv('MAIL_PORT', 587))
        self.mail_username = os.getenv('MAIL_USERNAME', '')
        self.mail_password = os.getenv('MAIL_PASSWORD', '')
        self.mail_use_tls = os.getenv('MAIL_USE_TLS', 'True').lower() == 'true'
        self.default_recipients = os.getenv('ALERT_RECIPIENTS', '').split(',')
        
        # Clean recipients list
        self.default_recipients = [r.strip() for r in self.default_recipients if r.strip()]
    
    def send_email(self, subject, html_content, recipients=None, text_content=None, attachments=None):
        """Send email with HTML content"""
        if not recipients:
            recipients = self.default_recipients
        
        if not recipients:
            logger.warning("No recipients specified")
            return False
        
        if not self.mail_username or not self.mail_password:
            logger.error("Email credentials not configured")
            return False
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = self.mail_username
            msg['To'] = ', '.join(recipients)
            
            # Create text version if not provided
            if not text_content:
                # Simple HTML to text conversion
                import re
                text_content = re.sub('<[^<]+?>', '', html_content)
                text_content = re.sub('\s+', ' ', text_content).strip()
            
            # Attach text and HTML
            msg.attach(MIMEText(text_content, 'plain'))
            msg.attach(MIMEText(html_content, 'html'))
            
            # Add attachments if any
            if attachments:
                for filename, content, mimetype in attachments:
                    part = MIMEApplication(content, Name=filename)
                    part['Content-Disposition'] = f'attachment; filename="{filename}"'
                    msg.attach(part)
            
            # Connect to SMTP server and send
            with smtplib.SMTP(self.mail_server, self.mail_port) as server:
                server.ehlo()
                if self.mail_use_tls:
                    server.starttls()
                    server.ehlo()
                server.login(self.mail_username, self.mail_password)
                server.send_message(msg)
                logger.info(f"Email sent successfully to {len(recipients)} recipients")
                return True
                
        except smtplib.SMTPAuthenticationError:
            logger.error("SMTP Authentication failed. Check username and password.")
            return False
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            return False
    
    def send_low_stock_alert(self, product, current_stock, min_threshold, recipients=None):
        """Send low stock alert email"""
        subject = f"⚠️ LOW STOCK ALERT: {product['name']} ({product['sku']})"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #f39c12 0%, #d35400 100%); 
                         color: white; padding: 20px; border-radius: 10px 10px 0 0; }}
                .alert-box {{ background: #fef9f3; border-left: 5px solid #f39c12; 
                           padding: 20px; margin: 20px 0; border-radius: 5px; }}
                .product-info {{ background: white; padding: 15px; border-radius: 5px; 
                              box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                .stats {{ display: flex; justify-content: space-between; margin: 20px 0; }}
                .stat-box {{ flex: 1; text-align: center; padding: 15px; margin: 0 10px; 
                          background: #f8f9fa; border-radius: 5px; }}
                .btn {{ display: inline-block; padding: 12px 24px; background: #3498db; 
                      color: white; text-decoration: none; border-radius: 5px; 
                      font-weight: bold; margin-top: 20px; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; 
                         color: #777; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>⚠️ Low Stock Alert</h1>
                    <p>Inventory System • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
                
                <div class="alert-box">
                    <h2>Action Required: Stock Level Critical</h2>
                    <p>The following product is running low on stock and requires immediate attention.</p>
                </div>
                
                <div class="product-info">
                    <h3>{product['name']}</h3>
                    <p><strong>SKU:</strong> {product['sku']}</p>
                    <p><strong>Category:</strong> {product.get('category', 'N/A')}</p>
                    <p><strong>Location:</strong> {product.get('location', 'N/A')}</p>
                    
                    <div class="stats">
                        <div class="stat-box" style="border-left: 4px solid #e74c3c;">
                            <h4>Current Stock</h4>
                            <p style="font-size: 24px; color: #e74c3c; font-weight: bold;">
                                {current_stock}
                            </p>
                        </div>
                        
                        <div class="stat-box" style="border-left: 4px solid #f39c12;">
                            <h4>Minimum Threshold</h4>
                            <p style="font-size: 24px; color: #f39c12; font-weight: bold;">
                                {min_threshold}
                            </p>
                        </div>
                        
                        <div class="stat-box" style="border-left: 4px solid #2ecc71;">
                            <h4>Stock Percentage</h4>
                            <p style="font-size: 24px; color: #2ecc71; font-weight: bold;">
                                {(current_stock / min_threshold * 100):.1f}%
                            </p>
                        </div>
                    </div>
                    
                    <div style="background: #fff3cd; padding: 15px; border-radius: 5px; margin: 20px 0;">
                        <h4>📋 Recommended Action:</h4>
                        <p>Please order more stock immediately to avoid stockouts.</p>
                        <p>Suggested reorder quantity: {min_threshold * 2 - current_stock} units</p>
                    </div>
                </div>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/product/{product['id']}" 
                       class="btn">
                        📊 View Product Details
                    </a>
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/update_stock/{product['id']}" 
                       class="btn" style="background: #2ecc71; margin-left: 10px;">
                        ➕ Update Stock
                    </a>
                </div>
                
                <div class="footer">
                    <p>This is an automated alert from Smart Inventory System.</p>
                    <p>System URL: {os.getenv('APP_URL', 'http://localhost:5000')}</p>
                    <p>To adjust notification settings, visit: {os.getenv('APP_URL', 'http://localhost:5000')}/settings</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return self.send_email(subject, html_content, recipients)
    
    def send_out_of_stock_alert(self, product, recipients=None):
        """Send out of stock alert email"""
        subject = f"🚨 OUT OF STOCK: {product['name']} ({product['sku']})"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #e74c3c 0%, #c0392b 100%); 
                         color: white; padding: 20px; border-radius: 10px 10px 0 0; }}
                .alert-box {{ background: #fdf2f2; border-left: 5px solid #e74c3c; 
                           padding: 20px; margin: 20px 0; border-radius: 5px; }}
                .product-info {{ background: white; padding: 15px; border-radius: 5px; 
                              box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
                .btn {{ display: inline-block; padding: 12px 24px; background: #e74c3c; 
                      color: white; text-decoration: none; border-radius: 5px; 
                      font-weight: bold; margin-top: 20px; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; 
                         color: #777; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>🚨 Out of Stock Alert</h1>
                    <p>Inventory System • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
                
                <div class="alert-box">
                    <h2>URGENT: Product Out of Stock!</h2>
                    <p>The following product has reached 0 stock and requires immediate action.</p>
                </div>
                
                <div class="product-info">
                    <h3>{product['name']}</h3>
                    <p><strong>SKU:</strong> {product['sku']}</p>
                    <p><strong>Category:</strong> {product.get('category', 'N/A')}</p>
                    <p><strong>Location:</strong> {product.get('location', 'N/A')}</p>
                    <p><strong>Unit Price:</strong> ${product.get('unit_price', 0):.2f}</p>
                    
                    <div style="background: #f8d7da; padding: 15px; border-radius: 5px; margin: 20px 0;">
                        <h4>🚨 Critical Status:</h4>
                        <p style="font-size: 18px; font-weight: bold; color: #721c24;">
                            Current Stock: <span style="color: #e74c3c;">0 UNITS</span>
                        </p>
                        <p>This product is completely out of stock. Customers cannot purchase this item.</p>
                    </div>
                    
                    <div style="background: #fff3cd; padding: 15px; border-radius: 5px; margin: 20px 0;">
                        <h4>📋 Immediate Action Required:</h4>
                        <ol>
                            <li>Contact supplier for emergency restock</li>
                            <li>Check for alternative products</li>
                            <li>Update product status if discontinued</li>
                            <li>Notify sales team about unavailability</li>
                        </ol>
                        <p><strong>Suggested reorder quantity:</strong> {product.get('max_stock_threshold', 100)} units</p>
                    </div>
                </div>
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/product/{product['id']}" 
                       class="btn">
                        📊 View Product Details
                    </a>
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/update_stock/{product['id']}" 
                       class="btn" style="background: #3498db; margin-left: 10px;">
                        📦 Restock Product
                    </a>
                </div>
                
                <div class="footer">
                    <p>This is an urgent automated alert from Smart Inventory System.</p>
                    <p>System URL: {os.getenv('APP_URL', 'http://localhost:5000')}</p>
                    <p>To adjust notification settings, visit: {os.getenv('APP_URL', 'http://localhost:5000')}/settings</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return self.send_email(subject, html_content, recipients)
    
    def send_daily_summary(self, summary_data, recipients=None):
        """Send daily inventory summary email"""
        subject = f"📊 Daily Inventory Summary - {datetime.now().strftime('%Y-%m-%d')}"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 700px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #3498db 0%, #2980b9 100%); 
                         color: white; padding: 25px; border-radius: 10px 10px 0 0; }}
                .summary-stats {{ display: flex; flex-wrap: wrap; justify-content: space-between; 
                               margin: 20px 0; }}
                .stat-card {{ flex: 1; min-width: 150px; background: white; padding: 15px; 
                           margin: 10px; border-radius: 8px; box-shadow: 0 3px 10px rgba(0,0,0,0.1); 
                           text-align: center; }}
                .stat-value {{ font-size: 28px; font-weight: bold; margin: 10px 0; }}
                .stat-label {{ color: #666; font-size: 14px; }}
                .critical {{ color: #e74c3c; }}
                .warning {{ color: #f39c12; }}
                .good {{ color: #2ecc71; }}
                .info {{ color: #3498db; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
                th {{ background-color: #f8f9fa; }}
                .low-stock {{ background-color: #fef9f3; }}
                .out-of-stock {{ background-color: #fdf2f2; }}
                .btn {{ display: inline-block; padding: 12px 24px; background: #3498db; 
                      color: white; text-decoration: none; border-radius: 5px; 
                      font-weight: bold; margin-top: 20px; }}
                .footer {{ margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee; 
                         color: #777; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>📊 Daily Inventory Summary</h1>
                    <p>{datetime.now().strftime('%A, %B %d, %Y')}</p>
                </div>
                
                <div class="summary-stats">
                    <div class="stat-card">
                        <div class="stat-value { 'warning' if summary_data['low_stock_count'] > 0 else 'good' }">
                            {summary_data['low_stock_count']}
                        </div>
                        <div class="stat-label">Low Stock Items</div>
                    </div>
                    
                    <div class="stat-card">
                        <div class="stat-value { 'critical' if summary_data['out_of_stock_count'] > 0 else 'good' }">
                            {summary_data['out_of_stock_count']}
                        </div>
                        <div class="stat-label">Out of Stock</div>
                    </div>
                    
                    <div class="stat-card">
                        <div class="stat-value info">
                            {summary_data['total_products']}
                        </div>
                        <div class="stat-label">Total Products</div>
                    </div>
                    
                    <div class="stat-card">
                        <div class="stat-value info">
                            ${summary_data['total_inventory_value']:,.2f}
                        </div>
                        <div class="stat-label">Total Value</div>
                    </div>
                </div>
                
                <h3>📈 Recent Transactions ({summary_data['today_transactions']} today)</h3>
                {self._generate_transactions_table(summary_data.get('recent_transactions', []))}
                
                <h3>⚠️ Critical Items Needing Attention</h3>
                {self._generate_critical_items_table(summary_data.get('critical_items', []))}
                
                <div style="text-align: center; margin: 30px 0;">
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/dashboard" 
                       class="btn">
                        📊 Go to Dashboard
                    </a>
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/alerts" 
                       class="btn" style="background: #e74c3c; margin-left: 10px;">
                        🚨 View All Alerts
                    </a>
                </div>
                
                <div class="footer">
                    <p>This is an automated daily summary from Smart Inventory System.</p>
                    <p>System URL: {os.getenv('APP_URL', 'http://localhost:5000')}</p>
                    <p>To unsubscribe from daily summaries, update your notification settings.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return self.send_email(subject, html_content, recipients)
    
    def _generate_transactions_table(self, transactions):
        """Generate HTML table for transactions"""
        if not transactions:
            return "<p>No transactions today.</p>"
        
        html = """
        <table>
            <thead>
                <tr>
                    <th>Time</th>
                    <th>Product</th>
                    <th>Type</th>
                    <th>Quantity</th>
                    <th>Amount</th>
                    <th>User</th>
                </tr>
            </thead>
            <tbody>
        """
        
        for t in transactions[:10]:  # Limit to 10 most recent
            html += f"""
                <tr>
                    <td>{t.get('time', t.get('created_at', ''))}</td>
                    <td>{t.get('product_name', 'Unknown')}</td>
                    <td><span style="color: {'#2ecc71' if t.get('type') == 'sale' else '#3498db'}">
                        {t.get('type', '').title()}
                    </span></td>
                    <td>{t.get('quantity', 0)}</td>
                    <td>${t.get('amount', t.get('total_amount', 0)):.2f}</td>
                    <td>{t.get('user_name', 'System')}</td>
                </tr>
            """
        
        html += """
            </tbody>
        </table>
        """
        return html
    
    def _generate_critical_items_table(self, items):
        """Generate HTML table for critical items"""
        if not items:
            return "<p>No critical items. Good job! ✅</p>"
        
        html = """
        <table>
            <thead>
                <tr>
                    <th>Product</th>
                    <th>SKU</th>
                    <th>Current Stock</th>
                    <th>Minimum</th>
                    <th>Status</th>
                    <th>Action</th>
                </tr>
            </thead>
            <tbody>
        """
        
        for item in items[:10]:  # Limit to 10 most critical
            status_class = 'out-of-stock' if item.get('current_stock', 0) == 0 else 'low-stock'
            status_text = 'Out of Stock' if item.get('current_stock', 0) == 0 else 'Low Stock'
            status_color = '#e74c3c' if status_text == 'Out of Stock' else '#f39c12'
            
            html += f"""
                <tr class="{status_class}">
                    <td><strong>{item.get('name', 'Unknown')}</strong></td>
                    <td><code>{item.get('sku', 'N/A')}</code></td>
                    <td style="color: {status_color}; font-weight: bold;">
                        {item.get('current_stock', 0)}
                    </td>
                    <td>{item.get('min_threshold', item.get('min_stock_threshold', 'N/A'))}</td>
                    <td>
                        <span style="color: {status_color}; font-weight: bold;">
                            {status_text}
                        </span>
                    </td>
                    <td>
                        <a href="{os.getenv('APP_URL', 'http://localhost:5000')}/product/{item.get('id')}" 
                           style="color: #3498db; text-decoration: none;">
                            View →
                        </a>
                    </td>
                </tr>
            """
        
        html += """
            </tbody>
        </table>
        """
        return html
    
    def send_test_email(self, recipient):
        """Send a test email to verify configuration"""
        subject = "✅ Test Email from Smart Inventory System"
        
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .success {{ background: linear-gradient(135deg, #2ecc71 0%, #27ae60 100%); 
                          color: white; padding: 30px; border-radius: 10px; text-align: center; }}
                .info {{ background: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="success">
                    <h1>✅ Test Email Successful!</h1>
                    <p>Smart Inventory System Email Configuration</p>
                </div>
                
                <div class="info">
                    <h3>Email Configuration Details:</h3>
                    <p><strong>Sent from:</strong> {self.mail_username}</p>
                    <p><strong>Sent to:</strong> {recipient}</p>
                    <p><strong>Server:</strong> {self.mail_server}:{self.mail_port}</p>
                    <p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
                
                <p>If you received this email, your email notification system is working correctly.</p>
                <p>You will now receive:</p>
                <ul>
                    <li>Low stock alerts</li>
                    <li>Out of stock alerts</li>
                    <li>Daily inventory summaries</li>
                    <li>System notifications</li>
                </ul>
                
                <div style="text-align: center; margin-top: 30px;">
                    <a href="{os.getenv('APP_URL', 'http://localhost:5000')}" 
                       style="display: inline-block; padding: 12px 24px; 
                       background: #3498db; color: white; text-decoration: none; 
                       border-radius: 5px; font-weight: bold;">
                        Go to Inventory System
                    </a>
                </div>
            </div>
        </body>
        </html>
        """
        
        text_content = f"""
        Test Email from Smart Inventory System
        
        This is a test email to verify that your email configuration is working correctly.
        
        Details:
        - From: {self.mail_username}
        - To: {recipient}
        - Server: {self.mail_server}:{self.mail_port}
        - Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        
        If you received this email, your notification system is ready to send:
        - Low stock alerts
        - Out of stock alerts
        - Daily summaries
        - System notifications
        
        System URL: {os.getenv('APP_URL', 'http://localhost:5000')}
        """
        
        return self.send_email(subject, html_content, [recipient], text_content)

# Create global instance
email_notifier = EmailNotifier()

if __name__ == '__main__':
    # Test the email system
    import sys
    
    if len(sys.argv) > 1:
        recipient = sys.argv[1]
    else:
        recipient = os.getenv('MAIL_USERNAME')
    
    print(f"Testing email system with recipient: {recipient}")
    
    if email_notifier.send_test_email(recipient):
        print("✅ Test email sent successfully!")
    else:
        print("❌ Failed to send test email")
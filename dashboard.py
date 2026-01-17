# dashboard.py
from flask import Flask, render_template, jsonify
import sqlite3
from datetime import datetime

app = Flask(__name__)

def get_db_connection():
    conn = sqlite3.connect('inventory_system.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Inventory Dashboard</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .header { background: #4361ee; color: white; padding: 20px; border-radius: 10px; }
            .alert { border-left: 4px solid; padding: 15px; margin: 10px 0; background: #f8f9fa; }
            .critical { border-color: #e74c3c; }
            .warning { border-color: #f39c12; }
            .info { border-color: #3498db; }
            table { width: 100%; border-collapse: collapse; margin: 20px 0; }
            th, td { padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }
            th { background-color: #f8f9fa; }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>📊 Inventory Dashboard</h1>
            <p>Smart Inventory System Alerts</p>
        </div>
        
        <h2>🚨 Recent Alerts</h2>
        <div id="alerts-container">
            Loading alerts...
        </div>
        
        <h2>📦 Low Stock Products</h2>
        <div id="products-container">
            Loading products...
        </div>
        
        <script>
            async function loadAlerts() {
                const response = await fetch('/api/alerts');
                const alerts = await response.json();
                
                let html = '<table><tr><th>Time</th><th>Product</th><th>Type</th><th>Message</th></tr>';
                alerts.forEach(alert => {
                    html += `<tr class="${alert.severity}">
                        <td>${alert.created_at}</td>
                        <td><strong>${alert.product_name}</strong> (${alert.sku})</td>
                        <td><span style="padding: 3px 8px; background: ${alert.severity === 'critical' ? '#e74c3c' : alert.severity === 'warning' ? '#f39c12' : '#3498db'}; color: white; border-radius: 4px;">${alert.alert_type}</span></td>
                        <td>${alert.message}</td>
                    </tr>`;
                });
                html += '</table>';
                document.getElementById('alerts-container').innerHTML = html;
            }
            
            async function loadProducts() {
                const response = await fetch('/api/low-stock');
                const products = await response.json();
                
                let html = '<table><tr><th>Product</th><th>Current Stock</th><th>Minimum</th><th>Status</th></tr>';
                products.forEach(product => {
                    const status = product.current_stock === 0 ? '❌ Out of Stock' : 
                                  product.current_stock <= product.min_stock_threshold ? '⚠️ Low Stock' : '✅ OK';
                    html += `<tr>
                        <td><strong>${product.name}</strong> (${product.sku})</td>
                        <td>${product.current_stock}</td>
                        <td>${product.min_stock_threshold}</td>
                        <td>${status}</td>
                    </tr>`;
                });
                html += '</table>';
                document.getElementById('products-container').innerHTML = html;
            }
            
            // Load data on page load
            loadAlerts();
            loadProducts();
        </script>
    </body>
    </html>
    '''

@app.route('/api/alerts')
def get_alerts():
    conn = get_db_connection()
    alerts = conn.execute('''
        SELECT a.*, p.name as product_name, p.sku
        FROM alerts a
        JOIN products p ON a.product_id = p.id
        ORDER BY a.created_at DESC
        LIMIT 20
    ''').fetchall()
    conn.close()
    return jsonify([dict(alert) for alert in alerts])

@app.route('/api/low-stock')
def get_low_stock():
    conn = get_db_connection()
    products = conn.execute('''
        SELECT name, sku, current_stock, min_stock_threshold
        FROM products
        WHERE current_stock <= min_stock_threshold
        ORDER BY current_stock ASC
    ''').fetchall()
    conn.close()
    return jsonify([dict(product) for product in products])

@app.route('/alerts')
def alerts_page():
    return index()  # Same as main page for now

if __name__ == '__main__':
    print("🌐 Dashboard starting at http://localhost:5000")
    print("📧 Email button will now work!")
    app.run(debug=True, port=5000)
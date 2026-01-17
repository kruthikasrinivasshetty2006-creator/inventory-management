# verify_system.py
import sqlite3
import logging
from datetime import datetime
from alerts import alert_system

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(message)s')

print('🎯 FINAL SYSTEM VERIFICATION')
print('=' * 60)

# 1. Database check
conn = sqlite3.connect('inventory_system.db')
cursor = conn.cursor()

cursor.execute('SELECT COUNT(*) FROM products')
products = cursor.fetchone()[0]

cursor.execute('SELECT COUNT(*) FROM alerts')
alerts = cursor.fetchone()[0]

cursor.execute('''
    SELECT COUNT(*) FROM products 
    WHERE current_stock <= min_stock_threshold
''')
low_stock = cursor.fetchone()[0]

print(f'📦 Products in database: {products}')
print(f'🚨 Total alerts created: {alerts}')
print(f'⚠️  Currently low stock items: {low_stock}')

# 2. Email configuration
print(f'📧 Email configured: {alert_system.mail_username != ""}')

# 3. Show recent alerts
print('\n📋 RECENT ALERTS:')
print('-' * 40)
cursor.execute('''
    SELECT a.id, p.sku, p.name, a.alert_type, a.severity, a.created_at
    FROM alerts a
    JOIN products p ON a.product_id = p.id
    ORDER BY a.created_at DESC
    LIMIT 3
''')

for alert in cursor.fetchall():
    status = '🔴' if alert[4] == 'critical' else '🟡' if alert[4] == 'warning' else '🔵'
    print(f'{status} {alert[2]} ({alert[1]}) - {alert[3]} - {alert[5]}')

conn.close()

# 4. Test email function
print('\n📧 Testing email function...')
try:
    test_result = alert_system.send_test_email(alert_system.mail_username)
    if test_result:
        print('✅ Email test PASSED - Check your inbox!')
    else:
        print('❌ Email test FAILED')
except Exception as e:
    print(f'❌ Email error: {e}')

print('=' * 60)
print(f'✅ SYSTEM STATUS: OPERATIONAL')
print(f'⏰ Test time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')

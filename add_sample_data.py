# add_sample_data.py
import sqlite3
from datetime import datetime

def add_sample_products():
    conn = sqlite3.connect('inventory_system.db')
    cursor = conn.cursor()
    
    # Sample products with LOW STOCK
    sample_products = [
        # (sku, name, category, description, supplier, unit_price, current_stock, min_threshold, max_threshold, location)
        ('PROD001', 'Laptop', 'Electronics', 'Dell XPS 13', 'Dell Inc.', 1200.00, 5, 10, 50, 'Warehouse A1'),
        ('PROD002', 'Mouse', 'Electronics', 'Wireless Mouse', 'Logitech', 25.99, 3, 15, 100, 'Warehouse B2'),
        ('PROD003', 'Keyboard', 'Electronics', 'Mechanical Keyboard', 'Corsair', 89.99, 0, 5, 30, 'Warehouse C3'),  # OUT OF STOCK
        ('PROD004', 'Monitor', 'Electronics', '27-inch 4K', 'LG', 399.99, 12, 5, 20, 'Warehouse A2'),  # OK stock
        ('PROD005', 'USB Cable', 'Accessories', 'USB-C Cable', 'Anker', 19.99, 8, 20, 200, 'Warehouse D1'),  # LOW STOCK
        ('PROD006', 'Notebook', 'Stationery', 'A4 Notebook', 'Moleskine', 12.99, 0, 10, 100, 'Warehouse E4'),  # OUT OF STOCK
    ]
    
    # Insert products
    for product in sample_products:
        cursor.execute('''
            INSERT OR REPLACE INTO products 
            (sku, name, category, description, supplier, unit_price, current_stock, min_stock_threshold, max_stock_threshold, location)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', product)
    
    # Add a sample transaction
    cursor.execute('''
        INSERT INTO transactions 
        (product_id, transaction_type, quantity, unit_price, total_amount, notes, user_id)
        SELECT 
            id, 
            'sale', 
            2, 
            unit_price, 
            unit_price * 2, 
            'Test sale', 
            (SELECT id FROM users WHERE username='admin')
        FROM products 
        WHERE sku='PROD001'
        LIMIT 1
    ''')
    
    conn.commit()
    conn.close()
    print(f"✅ Added {len(sample_products)} sample products to database")

def check_current_data():
    conn = sqlite3.connect('inventory_system.db')
    cursor = conn.cursor()
    
    print("\n📊 CURRENT DATABASE STATUS:")
    
    # Count products
    cursor.execute('SELECT COUNT(*) FROM products')
    product_count = cursor.fetchone()[0]
    print(f"Total Products: {product_count}")
    
    # Count low stock items
    cursor.execute('''
        SELECT COUNT(*) FROM products 
        WHERE current_stock <= min_stock_threshold
    ''')
    low_stock_count = cursor.fetchone()[0]
    print(f"Low Stock Items: {low_stock_count}")
    
    # Count out of stock items
    cursor.execute('''
        SELECT COUNT(*) FROM products 
        WHERE current_stock = 0
    ''')
    out_of_stock_count = cursor.fetchone()[0]
    print(f"Out of Stock Items: {out_of_stock_count}")
    
    # Show all products
    print("\n📦 ALL PRODUCTS:")
    cursor.execute('''
        SELECT sku, name, current_stock, min_stock_threshold, 
               CASE 
                   WHEN current_stock = 0 THEN '❌ OUT OF STOCK'
                   WHEN current_stock <= min_stock_threshold THEN '⚠️ LOW STOCK'
                   ELSE '✅ OK'
               END as status
        FROM products
        ORDER BY current_stock ASC
    ''')
    
    for row in cursor.fetchall():
        print(f"  {row[0]} - {row[1]}: {row[2]} units (min: {row[3]}) - {row[4]}")
    
    conn.close()

if __name__ == '__main__':
    add_sample_products()
    check_current_data()
import sqlite3
import hashlib

def init_database():
    conn = sqlite3.connect('inventory.db')
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            full_name TEXT NOT NULL,
            phone TEXT,
            role TEXT DEFAULT 'employee',
            is_active BOOLEAN DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create products table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT,
            description TEXT,
            supplier TEXT,
            unit_price REAL DEFAULT 0.0,
            current_stock INTEGER DEFAULT 0,
            min_stock_threshold INTEGER DEFAULT 10,
            max_stock_threshold INTEGER DEFAULT 100,
            location TEXT,
            image_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Add these tables to your database initialization
    conn.execute('''
    CREATE TABLE IF NOT EXISTS user_preferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        theme VARCHAR(20) DEFAULT 'light',
        items_per_page INTEGER DEFAULT 50,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
''')

    conn.execute('''
    CREATE TABLE IF NOT EXISTS notification_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        low_stock_alerts BOOLEAN DEFAULT 1,
        out_of_stock_alerts BOOLEAN DEFAULT 1,
        daily_summary BOOLEAN DEFAULT 0,
        alert_frequency VARCHAR(20) DEFAULT 'immediate',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
''')
    # Create transactions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            transaction_type TEXT NOT NULL, -- 'purchase', 'sale', 'adjustment'
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            user_id INTEGER NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    
    # Create alerts table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER,
            alert_type TEXT NOT NULL, -- 'low_stock', 'expired', 'threshold'
            message TEXT NOT NULL,
            severity TEXT DEFAULT 'warning', -- 'info', 'warning', 'critical'
            is_read BOOLEAN DEFAULT 0,
            resolved_at TIMESTAMP,
            resolved_by INTEGER,
            resolution_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL,
            FOREIGN KEY (resolved_by) REFERENCES users(id)
        )
    ''')
    
    # Create categories table (if you want separate categories)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create suppliers table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            contact_person TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create notification_settings table (ADD THIS)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notification_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            email_notifications BOOLEAN DEFAULT 1,
            low_stock_alerts BOOLEAN DEFAULT 1,
            out_of_stock_alerts BOOLEAN DEFAULT 1,
            daily_summary BOOLEAN DEFAULT 0,
            alert_frequency TEXT DEFAULT 'immediate',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id)
        )
    ''')
    
    # Create user_preferences table (ADD THIS)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            theme TEXT DEFAULT 'light',
            items_per_page INTEGER DEFAULT 50,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            UNIQUE(user_id)
        )
    ''')
    
    # Add email column to users table if it doesn't exist (ADD THIS)
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
    except sqlite3.OperationalError:
        # Column already exists
        pass
    
    # Insert default admin user if not exists
    admin_password = hashlib.sha256("admin123".encode()).hexdigest()
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, full_name, role, email)
        VALUES (?, ?, ?, ?, ?)
    ''', ('admin', admin_password, 'Administrator', 'admin', 'admin@inventorypro.com'))
    
    # Insert default employee user if not exists
    emp_password = hashlib.sha256("emp123".encode()).hexdigest()
    cursor.execute('''
        INSERT OR IGNORE INTO users (username, password, full_name, role, email)
        VALUES (?, ?, ?, ?, ?)
    ''', ('employee', emp_password, 'John Doe', 'employee', 'employee@inventorypro.com'))
    
    # Insert sample categories
    sample_categories = [
        ('Electronics', 'Electronic devices and accessories'),
        ('Clothing', 'Apparel and fashion items'),
        ('Books', 'Books and educational materials'),
        ('Office Supplies', 'Stationery and office materials'),
        ('Food & Beverages', 'Food items and drinks'),
        ('Furniture', 'Furniture and home decor'),
        ('Medical Supplies', 'Healthcare and medical equipment'),
        ('Automotive', 'Vehicle parts and accessories')
    ]
    
    for category in sample_categories:
        cursor.execute('''
            INSERT OR IGNORE INTO categories (name, description)
            VALUES (?, ?)
        ''', category)
    
    # Insert sample products
    sample_products = [
        ('LAP001', 'Laptop Pro', 'Electronics', 'High-performance laptop', 'Tech Supplier', 999.99, 50, 5, 100, 'Warehouse A'),
        ('MOB001', 'Smartphone X', 'Electronics', 'Latest smartphone model', 'Mobile Inc.', 699.99, 100, 10, 200, 'Shelf B3'),
        ('BOK001', 'Python Programming', 'Books', 'Learn Python programming', 'Book World', 49.99, 30, 5, 50, 'Section C'),
        ('DES001', 'Office Desk', 'Furniture', 'Ergonomic office desk', 'Furniture Co.', 299.99, 15, 3, 30, 'Warehouse B'),
        ('PEN001', 'Ballpoint Pens', 'Office Supplies', 'Pack of 10 pens', 'Stationery Ltd.', 9.99, 200, 20, 500, 'Shelf A1')
    ]
    
    for product in sample_products:
        cursor.execute('''
            INSERT OR IGNORE INTO products 
            (sku, name, category, description, supplier, unit_price, current_stock, min_stock_threshold, max_stock_threshold, location)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', product)
    
    # Create indexes for better performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_products_category ON products(category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_products_sku ON products(sku)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_product_id ON transactions(product_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_alerts_is_read ON alerts(is_read)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
    
    conn.commit()
    conn.close()
    
    print("Database initialized successfully!")

if __name__ == '__main__':
    init_database()
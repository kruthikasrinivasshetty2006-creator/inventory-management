# fix_all_constraints.py
import sqlite3

def recreate_alerts_table():
    conn = sqlite3.connect('inventory_system.db')
    cursor = conn.cursor()
    
    # Backup and recreate with ALL needed types
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            alert_type TEXT NOT NULL CHECK(alert_type IN ('low_stock', 'out_of_stock', 'expiry', 'over_stock', 'test')),
            message TEXT NOT NULL,
            severity TEXT NOT NULL CHECK(severity IN ('info', 'warning', 'critical')),
            is_read BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            resolved_at TIMESTAMP,
            resolved_by INTEGER,
            resolution_notes TEXT,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (resolved_by) REFERENCES users(id)
        )
    ''')
    
    # Copy old data if table exists
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='alerts'")
    if cursor.fetchone():
        cursor.execute('''
            INSERT INTO alerts_new 
            SELECT * FROM alerts 
            WHERE alert_type IN ('low_stock', 'out_of_stock', 'expiry', 'over_stock', 'test')
        ''')
        cursor.execute('DROP TABLE alerts')
    
    cursor.execute('ALTER TABLE alerts_new RENAME TO alerts')
    conn.commit()
    conn.close()
    print("✅ Alerts table updated with all required alert types.")

if __name__ == '__main__':
    recreate_alerts_table()
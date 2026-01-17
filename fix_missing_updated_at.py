# fix_missing_updated_at.py
import sqlite3
from datetime import datetime

def fix_column():
    db_path = 'inventory_system.db'
    
    print(f"🔧 Fixing notification_settings table in {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check current structure
    print("Current columns in notification_settings:")
    cursor.execute("PRAGMA table_info(notification_settings)")
    for col in cursor.fetchall():
        print(f"  - {col[1]} ({col[2]})")
    
    # Add updated_at column if missing
    try:
        print("\nAdding updated_at column...")
        cursor.execute("ALTER TABLE notification_settings ADD COLUMN updated_at TIMESTAMP")
        print("✅ Column added successfully!")
        
        # Set initial values
        print("Setting initial values...")
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        cursor.execute("UPDATE notification_settings SET updated_at = ? WHERE updated_at IS NULL", (current_time,))
        print(f"✅ Set updated_at to {current_time} for all rows")
        
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print("✅ updated_at column already exists!")
        else:
            print(f"❌ Error: {e}")
    
    conn.commit()
    
    # Verify
    print("\n✅ Verification:")
    cursor.execute("SELECT id, user_id, alert_frequency, updated_at FROM notification_settings LIMIT 3")
    rows = cursor.fetchall()
    for row in rows:
        print(f"  User {row[1]}: frequency='{row[2]}', updated_at={row[3]}")
    
    conn.close()
    print("\n🎉 Fix completed! You can now save notification settings.")

if __name__ == "__main__":
    fix_column()
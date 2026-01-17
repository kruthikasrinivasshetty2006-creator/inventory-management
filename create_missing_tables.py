# save as: create_missing_tables.py
import sqlite3
import os
from pathlib import Path

# Get the database path from your config
# Adjust this if your database is in a different location
DB_PATH = 'inventory_system.db'

def create_missing_tables():
    print(f"🔍 Connecting to database: {DB_PATH}")
    print(f"📁 Current directory: {os.getcwd()}")
    
    # Check if database exists
    if not Path(DB_PATH).exists():
        print(f"❌ Database file not found: {DB_PATH}")
        print("Creating new database...")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check what tables exist
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    existing_tables = [table[0] for table in cursor.fetchall()]
    print(f"📋 Existing tables: {existing_tables}")
    
    # 1. Create user_preferences table
    print("\n1. Creating 'user_preferences' table...")
    cursor.execute('''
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
    
    # 2. Create notification_settings table
    print("2. Creating 'notification_settings' table...")
    cursor.execute('''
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
    
    # 3. Check if users table exists and populate default settings
    if 'users' in existing_tables:
        print("\n3. Populating default settings for existing users...")
        
        # Get all user IDs
        cursor.execute('SELECT id FROM users')
        users = cursor.fetchall()
        print(f"   Found {len(users)} users in the database")
        
        for (user_id,) in users:
            # Insert default preferences for each user
            cursor.execute('''
                INSERT OR IGNORE INTO user_preferences (user_id)
                VALUES (?)
            ''', (user_id,))
            
            cursor.execute('''
                INSERT OR IGNORE INTO notification_settings (user_id)
                VALUES (?)
            ''', (user_id,))
    
    conn.commit()
    
    # Verify tables were created
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    final_tables = [table[0] for table in cursor.fetchall()]
    
    conn.close()
    
    print("\n✅ Database update complete!")
    print(f"📊 Final tables: {final_tables}")
    
    # Check if our new tables exist
    if 'user_preferences' in final_tables and 'notification_settings' in final_tables:
        print("\n🎉 SUCCESS! Both tables created successfully.")
        print("   You can now access the /settings page.")
    else:
        print("\n❌ ERROR: Tables not created. Check database permissions.")

if __name__ == '__main__':
    try:
        create_missing_tables()
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
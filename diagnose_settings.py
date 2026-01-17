# diagnose_settings.py
import sqlite3
import sys

def diagnose_issue():
    db_path = 'inventory_system.db'
    
    print(f"🔍 Diagnosing database: {db_path}")
    print("=" * 50)
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Check all tables and their columns
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    print("📊 All Tables:")
    for (table_name,) in tables:
        print(f"\n{table_name}:")
        try:
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            for col in columns:
                print(f"  - {col[1]} ({col[2]}) {'PK' if col[5] else ''}")
        except Exception as e:
            print(f"  Error: {e}")
    
    print("\n" + "=" * 50)
    print("🔎 Checking notification_settings table structure:")
    
    cursor.execute("PRAGMA table_info(notification_settings)")
    columns = cursor.fetchall()
    
    if not columns:
        print("❌ notification_settings table doesn't exist!")
    else:
        print("✅ Table exists with columns:")
        for col in columns:
            print(f"  - {col[1]} ({col[2]})")
    
    print("\n" + "=" * 50)
    print("📝 Sample data in notification_settings:")
    
    try:
        cursor.execute("SELECT * FROM notification_settings LIMIT 3")
        rows = cursor.fetchall()
        
        if rows:
            # Get column names
            cursor.execute("SELECT * FROM notification_settings LIMIT 0")
            col_names = [description[0] for description in cursor.description]
            
            for row in rows:
                print("\nRow:")
                for i, value in enumerate(row):
                    print(f"  {col_names[i]}: {value}")
        else:
            print("No data in notification_settings table")
    except Exception as e:
        print(f"Error reading data: {e}")
    
    print("\n" + "=" * 50)
    print("🔧 Testing UPDATE query that might fail:")
    
    # Test the exact query from your app
    test_queries = [
        "UPDATE notification_settings SET low_stock_alerts = 1, out_of_stock_alerts = 1, daily_summary = 0, alert_frequency = 'immediate', updated_at = CURRENT_TIMESTAMP WHERE user_id = 1",
        "UPDATE notification_settings SET low_stock_alerts = 1, out_of_stock_alerts = 1, daily_summary = 0, alert_frequency = 'immediate' WHERE user_id = 1",
        "UPDATE users SET email = 'test@test.com', updated_at = CURRENT_TIMESTAMP WHERE id = 1",
        "UPDATE user_preferences SET theme = 'light', items_per_page = 50, updated_at = CURRENT_TIMESTAMP WHERE user_id = 1"
    ]
    
    for query in test_queries:
        print(f"\nTesting: {query}")
        try:
            cursor.execute(query)
            print("✅ Query executed successfully")
            conn.rollback()  # Rollback test changes
        except Exception as e:
            print(f"❌ Error: {e}")
    
    print("\n" + "=" * 50)
    print("🛠️ Suggested fix:")
    
    # Check if updated_at exists in each table
    tables_to_check = ['users', 'notification_settings', 'user_preferences']
    
    for table in tables_to_check:
        cursor.execute(f"PRAGMA table_info({table})")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'updated_at' not in columns:
            print(f"❌ {table} is missing 'updated_at' column")
            print(f"   Run: ALTER TABLE {table} ADD COLUMN updated_at TIMESTAMP")
        else:
            print(f"✅ {table} has 'updated_at' column")
    
    conn.close()
    
    print("\n" + "=" * 50)
    print("💡 To fix immediately, run these SQL commands:")
    print("""
sqlite3 inventory_system.db
.mode column
.headers on

-- Check current structure
PRAGMA table_info(notification_settings);
PRAGMA table_info(user_preferences);
PRAGMA table_info(users);

-- If missing, add updated_at to specific table
-- ALTER TABLE notification_settings ADD COLUMN updated_at TIMESTAMP;
-- ALTER TABLE user_preferences ADD COLUMN updated_at TIMESTAMP;
-- ALTER TABLE users ADD COLUMN updated_at TIMESTAMP;
""")

if __name__ == "__main__":
    diagnose_issue()
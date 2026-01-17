# fix_users_table_v2.py
import sqlite3

def fix_users_table():
    conn = sqlite3.connect('inventory_system.db')
    cursor = conn.cursor()
    
    print("Checking users table structure...")
    
    # 1. Check current columns
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    print("Current columns:", columns)
    
    # 2. Add updated_at if it doesn't exist (without default first)
    if 'updated_at' not in columns:
        print("Adding 'updated_at' column...")
        try:
            # First add column without default
            cursor.execute("ALTER TABLE users ADD COLUMN updated_at TIMESTAMP")
            print("✅ Added 'updated_at' column (no default)")
            
            # Then set default value for existing rows
            cursor.execute("UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL")
            print("✅ Set default values for existing rows")
            
            # For future inserts, we'll handle it in application code
            # or you can recreate the table with proper defaults
        except Exception as e:
            print(f"❌ Error adding column: {e}")
    else:
        print("✅ 'updated_at' column already exists")
    
    # 3. Verify other important columns exist
    important_columns = ['email', 'phone', 'full_name']
    for col in important_columns:
        if col not in columns:
            print(f"⚠️ Warning: Column '{col}' doesn't exist in users table")
    
    conn.commit()
    conn.close()
    print("\n🎉 Database structure updated!")
    
    # Important note about SQLite limitations
    print("\n📝 Note: SQLite doesn't support adding columns with")
    print("   non-constant defaults (like CURRENT_TIMESTAMP).")
    print("   You need to handle 'updated_at' in your application code.")

if __name__ == '__main__':
    fix_users_table()
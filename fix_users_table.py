# fix_users_table.py
import sqlite3

def fix_users_table():
    conn = sqlite3.connect('inventory_system.db')
    cursor = conn.cursor()
    
    print("Checking users table structure...")
    
    # 1. Check current columns
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    print("Current columns:", columns)
    
    # 2. Add updated_at if it doesn't exist
    if 'updated_at' not in columns:
        print("Adding 'updated_at' column...")
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
            print("✅ Added 'updated_at' column")
        except Exception as e:
            print(f"❌ Error adding column: {e}")
    else:
        print("✅ 'updated_at' column already exists")
    
    # 3. Also check for email column (shown in your screenshot)
    if 'email' not in columns:
        print("Adding 'email' column...")
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN email VARCHAR(100)")
            print("✅ Added 'email' column")
        except Exception as e:
            print(f"❌ Error adding column: {e}")
    else:
        print("✅ 'email' column already exists")
    
    # 4. Add phone column if needed
    if 'phone' not in columns:
        print("Adding 'phone' column...")
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN phone VARCHAR(20)")
            print("✅ Added 'phone' column")
        except Exception as e:
            print(f"❌ Error adding column: {e}")
    else:
        print("✅ 'phone' column already exists")
    
    conn.commit()
    conn.close()
    print("\n🎉 Database structure updated!")

if __name__ == '__main__':
    fix_users_table()
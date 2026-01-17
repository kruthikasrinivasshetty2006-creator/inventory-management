# reset_database.py
import os
from app import app, db

def reset_database():
    print("="*60)
    print("🔄 DATABASE RESET TOOL")
    print("="*60)
    
    # Check if database file exists
    db_path = 'inventory_system.db'
    
    if os.path.exists(db_path):
        print(f"📁 Found database: {db_path}")
        print(f"📊 Size: {os.path.getsize(db_path)} bytes")
        
        backup_path = 'inventory_system_backup.db'
        try:
            # Create backup
            import shutil
            shutil.copy2(db_path, backup_path)
            print(f"💾 Created backup: {backup_path}")
        except:
            print("⚠️ Could not create backup")
        
        # Delete the database
        try:
            os.remove(db_path)
            print("🗑️  Deleted old database file")
        except Exception as e:
            print(f"❌ Error deleting database: {e}")
            return
    else:
        print("📁 No existing database found")
    
    # Create new database with app context
    with app.app_context():
        try:
            db.create_all()
            print("✅ Created new database with correct schema")
            
            # Import models to avoid circular import
            from app import User, Product, StockTransaction
            
            print("\n📋 Database schema includes:")
            print("   • User table with all columns (including email_alerts)")
            print("   • Product table")
            print("   • StockTransaction table")
            
            print("\n✅ Database reset complete!")
            print("\n🌐 Next steps:")
            print("   1. Run 'python app.py'")
            print("   2. Go to http://localhost:5000/first-admin")
            print("   3. Register your first admin account")
            
        except Exception as e:
            print(f"❌ Error creating database: {e}")

if __name__ == '__main__':
    reset_database()
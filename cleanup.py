# cleanup.py
import os
import time
import shutil

print("="*60)
print("🧹 CLEANING UP OLD DATABASE FILES")
print("="*60)

# List of database files to delete
db_files = [
    'inventory_system.db',
    'inventory_fresh.db',
    'instance/inventory_system.db',
    'instance/inventory_fresh.db',
]

# List of cache files to delete
cache_files = [
    '__pycache__',
    'app.pyc',
    'venv/__pycache__',
    '.pytest_cache',
]

deleted_count = 0

# Delete database files
for db_file in db_files:
    if os.path.exists(db_file):
        try:
            os.remove(db_file)
            print(f"✅ Deleted: {db_file}")
            deleted_count += 1
            time.sleep(0.5)  # Wait for file system
        except Exception as e:
            print(f"⚠️ Could not delete {db_file}: {e}")

# Delete cache directories
for cache_dir in cache_files:
    if os.path.exists(cache_dir):
        try:
            if os.path.isdir(cache_dir):
                shutil.rmtree(cache_dir)
            else:
                os.remove(cache_dir)
            print(f"✅ Deleted: {cache_dir}")
            deleted_count += 1
        except Exception as e:
            print(f"⚠️ Could not delete {cache_dir}: {e}")

# Also check in current directory for any .db files
for file in os.listdir('.'):
    if file.endswith('.db'):
        try:
            os.remove(file)
            print(f"✅ Deleted: {file}")
            deleted_count += 1
        except Exception as e:
            print(f"⚠️ Could not delete {file}: {e}")

print(f"\n✅ Cleanup complete. Deleted {deleted_count} files/directories.")
print("\n🔧 Next steps:")
print("   1. Run: python app_fixed.py")
print("   2. Open: http://localhost:5001/first-admin")
print("   3. Register with: kruthika2006@gmail.com")
print("="*60)
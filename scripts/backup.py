import sqlite3
import json
import os
from datetime import datetime
import shutil

def backup_database():
    """Create a backup of the database"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = 'backups'
    
    # Create backup directory if it doesn't exist
    if not os.path.exists(backup_dir):
        os.makedirs(backup_dir)
    
    # Backup database file
    db_file = 'inventory_system.db'
    backup_file = f'{backup_dir}/inventory_backup_{timestamp}.db'
    
    if os.path.exists(db_file):
        shutil.copy2(db_file, backup_file)
        print(f"Database backed up to: {backup_file}")
    
    # Create JSON backup
    create_json_backup(timestamp)

def create_json_backup(timestamp):
    """Create a JSON backup of all data"""
    conn = sqlite3.connect('inventory_system.db')
    conn.row_factory = sqlite3.Row
    
    backup_data = {
        'timestamp': timestamp,
        'created_at': datetime.now().isoformat(),
        'data': {}
    }
    
    # Backup all tables
    tables = ['users', 'products', 'transactions', 'alerts']
    
    for table in tables:
        cursor = conn.execute(f'SELECT * FROM {table}')
        rows = cursor.fetchall()
        backup_data['data'][table] = [dict(row) for row in rows]
    
    conn.close()
    
    # Save to file
    backup_file = f'backups/backup_{timestamp}.json'
    with open(backup_file, 'w') as f:
        json.dump(backup_data, f, indent=2, default=str)
    
    print(f"JSON backup created: {backup_file}")
    
    # Keep only last 10 backups
    cleanup_old_backups()

def cleanup_old_backups(max_backups=10):
    """Remove old backup files, keep only the most recent ones"""
    backup_dir = 'backups'
    
    if not os.path.exists(backup_dir):
        return
    
    # Get all backup files
    backup_files = []
    for file in os.listdir(backup_dir):
        if file.endswith('.json'):
            file_path = os.path.join(backup_dir, file)
            backup_files.append((file_path, os.path.getmtime(file_path)))
    
    # Sort by modification time (oldest first)
    backup_files.sort(key=lambda x: x[1])
    
    # Remove old backups if we have more than max_backups
    if len(backup_files) > max_backups:
        files_to_remove = len(backup_files) - max_backups
        for i in range(files_to_remove):
            os.remove(backup_files[i][0])
            print(f"Removed old backup: {backup_files[i][0]}")

if __name__ == '__main__':
    backup_database()
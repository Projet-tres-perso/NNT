import sqlite3
import os

# Base directory for the project
base_path = "/Users/macbookair/Documents/Proj/NNT/sms-nat-project"
db_path = os.path.join(base_path, "data/sms_nat.db")

if not os.path.exists(db_path):
    print(f"Database {db_path} does not exist.")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    # Check current columns in users table
    cursor.execute("PRAGMA table_info(users)")
    columns = [col[1] for col in cursor.fetchall()]
    
    # Add message_format column if missing
    if "message_format" not in columns:
        print("Adding message_format column to users table...")
        cursor.execute("ALTER TABLE users ADD COLUMN message_format VARCHAR(128)")
        print("Column 'message_format' added successfully.")
    else:
        print("Column 'message_format' already exists in users table.")
        
    # Check current columns in api_keys table (just in case)
    cursor.execute("PRAGMA table_info(api_keys)")
    api_key_columns = [col[1] for col in cursor.fetchall()]
    
    if "message_format" not in api_key_columns:
        print("Adding message_format column to api_keys table...")
        cursor.execute("ALTER TABLE api_keys ADD COLUMN message_format VARCHAR(64)")
        print("Column 'message_format' added to api_keys successfully.")
        
    conn.commit()
    print("Migration finished.")
        
except Exception as e:
    print(f"An error occurred during migration: {e}")
    conn.rollback()
finally:
    conn.close()

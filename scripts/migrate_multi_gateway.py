import sqlite3
import os

base_path = "/Users/macbookair/Documents/Proj/NNT/sms-nat-project"
db_path = os.path.join(base_path, "data/sms_nat.db")

if not os.path.exists(db_path):
    print(f"Database {db_path} does not exist.")
    exit(1)

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    cursor.execute("PRAGMA table_info(devices)")
    columns = [col[1] for col in cursor.fetchall()]
    
    new_columns = [
        ("ip_address", "VARCHAR(45)"),
        ("port", "INTEGER DEFAULT 8081"),
        ("priority", "INTEGER NOT NULL DEFAULT 10"),
        ("battery_level", "INTEGER")
    ]
    
    for col_name, col_type in new_columns:
        if col_name not in columns:
            print(f"Adding column {col_name} to devices table...")
            cursor.execute(f"ALTER TABLE devices ADD COLUMN {col_name} {col_type}")
    
    conn.commit()
    print("Migration finished successfully.")
        
except Exception as e:
    print(f"An error occurred: {e}")
    conn.rollback()
finally:
    conn.close()

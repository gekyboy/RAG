import sqlite3
from pathlib import Path

db_path = Path("logs/analytics.db")
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# Test the migration logic
try:
    cursor.execute("SELECT error FROM conversations LIMIT 1")
    print("OK 'error' column exists")
except sqlite3.OperationalError as e:
    print(f"ERROR 'error' column missing: {e}")
    print("Running migration...")
    cursor.execute("ALTER TABLE conversations ADD COLUMN error TEXT")
    conn.commit()
    print("OK Migration complete")

# Verify
cursor.execute('PRAGMA table_info(conversations)')
print('\nColumns after migration:')
for row in cursor.fetchall():
    print(f'  {row}')

conn.close()

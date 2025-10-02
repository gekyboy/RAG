import sqlite3

conn = sqlite3.connect('rag/analytics.db')
cursor = conn.cursor()
cursor.execute('PRAGMA table_info(conversations)')
print('Columns in conversations table:')
for row in cursor.fetchall():
    print(f'  {row}')
conn.close()

import sqlite3

conn = sqlite3.connect('logs/analytics.db')
cursor = conn.cursor()

cursor.execute('SELECT id, question, answer, error, latency_ms FROM conversations ORDER BY id DESC LIMIT 3')

print('Recent conversations:')
print('-' * 80)
for row in cursor.fetchall():
    question = row[1][:40] + '...' if len(row[1]) > 40 else row[1]
    answer = (row[2][:40] + '...') if row[2] and len(row[2]) > 40 else (row[2] or '(none)')
    error = row[3] or 'None'
    latency = row[4]
    print(f'  ID={row[0]}')
    print(f'  Q: {question}')
    print(f'  A: {answer}')
    print(f'  Error: {error}')
    print(f'  Latency: {latency}ms')
    print('-' * 80)

conn.close()

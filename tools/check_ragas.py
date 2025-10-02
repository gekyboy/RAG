import sqlite3

conn = sqlite3.connect('C:/eu/ragprojectovv/logs/analytics.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT question, faithfulness, answer_relevancy, context_precision
    FROM conversations
    WHERE question LIKE 'VERIFY_TEST_%'
    ORDER BY timestamp DESC
    LIMIT 3
""")

rows = cursor.fetchall()

print('RAGAS Scores for Test Queries:')
print('-' * 80)
for row in rows:
    print(f'Question: {row[0][:50]}...')
    print(f'  Faithfulness: {row[1]}')
    print(f'  Answer Relevancy: {row[2]}')
    print(f'  Context Precision: {row[3]}')
    print()

conn.close()

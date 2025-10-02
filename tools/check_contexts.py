import sqlite3
import json

conn = sqlite3.connect('C:/eu/ragprojectovv/logs/analytics.db')
cursor = conn.cursor()

cursor.execute("""
    SELECT question, contexts
    FROM conversations
    WHERE question LIKE 'VERIFY_TEST_%'
    ORDER BY timestamp DESC
    LIMIT 1
""")

row = cursor.fetchone()

if row:
    print(f"Question: {row[0]}")
    print("\nContexts JSON:")
    contexts = json.loads(row[1])
    for i, ctx in enumerate(contexts[:2], 1):
        print(f"\nContext {i}:")
        print(f"  Content: '{ctx.get('content', 'MISSING')[:100]}...'")
        print(f"  Source: {ctx.get('metadata', {}).get('source', 'MISSING')}")

conn.close()

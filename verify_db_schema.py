import sqlite3

conn = sqlite3.connect('C:/eu/ragprojectovv/logs/analytics.db')
cursor = conn.cursor()

# Check schema
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

print("=" * 80)
print("DATABASE SCHEMA VERIFICATION")
print("=" * 80)
print(f"\nTables: {len(tables)}")
for table in tables:
    print(f"  - {table[0]}")

# Check conversations table schema
cursor.execute("PRAGMA table_info(conversations)")
columns = cursor.fetchall()

print(f"\nConversations table columns: {len(columns)}")
for col in columns:
    col_id, name, type_, notnull, default, pk = col
    print(f"  - {name:30} {type_:15} {'NOT NULL' if notnull else ''}")

# Data integrity checks
print("\n" + "=" * 80)
print("DATA INTEGRITY CHECKS")
print("=" * 80)

# Count total conversations
cursor.execute("SELECT COUNT(*) FROM conversations")
total = cursor.fetchone()[0]
print(f"\nTotal conversations: {total}")

# Count conversations with RAGAS scores
cursor.execute("SELECT COUNT(*) FROM conversations WHERE faithfulness IS NOT NULL")
with_faithfulness = cursor.fetchone()[0]
print(f"Conversations with faithfulness: {with_faithfulness}")

cursor.execute("SELECT COUNT(*) FROM conversations WHERE answer_relevancy IS NOT NULL")
with_relevancy = cursor.fetchone()[0]
print(f"Conversations with answer_relevancy: {with_relevancy}")

cursor.execute("SELECT COUNT(*) FROM conversations WHERE context_precision IS NOT NULL")
with_precision = cursor.fetchone()[0]
print(f"Conversations with context_precision: {with_precision}")

# Check for latency data
cursor.execute("SELECT COUNT(*) FROM conversations WHERE latency_ms IS NOT NULL")
with_latency = cursor.fetchone()[0]
print(f"Conversations with latency_ms: {with_latency}")

# Average metrics
cursor.execute("SELECT AVG(latency_ms), AVG(answer_relevancy) FROM conversations WHERE latency_ms IS NOT NULL AND answer_relevancy IS NOT NULL")
avg_latency, avg_relevancy = cursor.fetchone()
print(f"\nAverage latency: {avg_latency:.2f}ms" if avg_latency else "\nNo latency data")
print(f"Average answer_relevancy: {avg_relevancy:.4f}" if avg_relevancy else "No relevancy data")

# Check indices
print("\n" + "=" * 80)
print("INDICES")
print("=" * 80)
cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_%'")
indices = cursor.fetchall()
print(f"\nTotal indices: {len(indices)}")
for idx in indices:
    print(f"  - {idx[0]}")

print("\n" + "=" * 80)
print("VERIFICATION COMPLETE")
print("=" * 80)

conn.close()

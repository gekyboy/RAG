#!/usr/bin/env python3
"""
Script per interrogare il database delle conversazioni.
Uso: python query_conversations.py
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = "logs/analytics.db"

def connect_db():
    """Connetti al database."""
    return sqlite3.connect(DB_PATH)

def get_recent_conversations(limit=10):
    """Ottieni conversazioni recenti."""
    conn = connect_db()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            id, session_id, user_id, timestamp,
            question, answer,
            faithfulness, answer_relevancy, context_precision,
            latency_ms, error,
            feedback_type, feedback_rating
        FROM conversations
        ORDER BY timestamp DESC
        LIMIT ?
    """, (limit,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]

def get_conversation_by_session(session_id):
    """Ottieni tutte le conversazioni di una sessione."""
    conn = connect_db()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM conversations
        WHERE session_id = ?
        ORDER BY timestamp ASC
    """, (session_id,))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]

def get_statistics():
    """Ottieni statistiche generali."""
    conn = connect_db()
    cursor = conn.cursor()

    stats = {}

    # Totale conversazioni
    cursor.execute("SELECT COUNT(*) FROM conversations")
    stats['total_conversations'] = cursor.fetchone()[0]

    # Sessioni uniche
    cursor.execute("SELECT COUNT(DISTINCT session_id) FROM conversations")
    stats['unique_sessions'] = cursor.fetchone()[0]

    # Metriche RAGAS medie
    cursor.execute("""
        SELECT
            AVG(faithfulness) as avg_faithfulness,
            AVG(answer_relevancy) as avg_relevancy,
            AVG(context_precision) as avg_precision,
            AVG(latency_ms) as avg_latency
        FROM conversations
        WHERE faithfulness IS NOT NULL
    """)

    ragas = cursor.fetchone()
    stats['avg_faithfulness'] = round(ragas[0], 4) if ragas[0] else 0
    stats['avg_relevancy'] = round(ragas[1], 4) if ragas[1] else 0
    stats['avg_precision'] = round(ragas[2], 4) if ragas[2] else 0
    stats['avg_latency_ms'] = round(ragas[3], 2) if ragas[3] else 0

    # Conversazioni con errori
    cursor.execute("SELECT COUNT(*) FROM conversations WHERE error IS NOT NULL")
    stats['errors'] = cursor.fetchone()[0]

    # Conversazioni con feedback
    cursor.execute("SELECT COUNT(*) FROM conversations WHERE feedback_rating IS NOT NULL")
    stats['with_feedback'] = cursor.fetchone()[0]

    conn.close()
    return stats

def search_conversations(search_term):
    """Cerca nelle conversazioni."""
    conn = connect_db()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            id, session_id, timestamp,
            question, answer,
            faithfulness, answer_relevancy
        FROM conversations
        WHERE question LIKE ? OR answer LIKE ?
        ORDER BY timestamp DESC
        LIMIT 20
    """, (f"%{search_term}%", f"%{search_term}%"))

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]

def export_to_json(output_file="conversations_export.json"):
    """Esporta tutte le conversazioni in JSON."""
    conn = connect_db()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM conversations ORDER BY timestamp DESC")
    rows = cursor.fetchall()
    conn.close()

    data = [dict(row) for row in rows]

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"✅ Esportate {len(data)} conversazioni in {output_file}")

def main():
    """Menu interattivo."""
    print("=" * 80)
    print("📊 DATABASE CONVERSAZIONI - Query Tool")
    print("=" * 80)
    print()

    while True:
        print("\n🔍 Scegli un'opzione:")
        print("1. Mostra conversazioni recenti")
        print("2. Cerca conversazione per session_id")
        print("3. Mostra statistiche")
        print("4. Cerca per parola chiave")
        print("5. Esporta tutto in JSON")
        print("6. Query SQL personalizzata")
        print("0. Esci")
        print()

        choice = input("Opzione: ").strip()

        if choice == "1":
            limit = input("Quante conversazioni? (default 10): ").strip() or "10"
            conversations = get_recent_conversations(int(limit))
            print(f"\n📋 Ultime {len(conversations)} conversazioni:\n")
            for conv in conversations:
                print(f"ID: {conv['id']} | Session: {conv['session_id'][:20]}... | {conv['timestamp']}")
                print(f"Q: {conv['question'][:80]}...")
                print(f"A: {conv['answer'][:80]}...")
                print(f"RAGAS: F={conv['faithfulness']}, R={conv['answer_relevancy']}, P={conv['context_precision']}")
                print(f"Latency: {conv['latency_ms']}ms | Error: {conv['error']}")
                print("-" * 80)

        elif choice == "2":
            session_id = input("Session ID: ").strip()
            conversations = get_conversation_by_session(session_id)
            if conversations:
                print(f"\n📋 Trovate {len(conversations)} conversazioni per session {session_id}:\n")
                for conv in conversations:
                    print(f"[{conv['timestamp']}]")
                    print(f"Q: {conv['question']}")
                    print(f"A: {conv['answer'][:200]}...")
                    print("-" * 80)
            else:
                print(f"❌ Nessuna conversazione trovata per session {session_id}")

        elif choice == "3":
            stats = get_statistics()
            print("\n📊 STATISTICHE DATABASE:\n")
            print(f"Totale conversazioni: {stats['total_conversations']}")
            print(f"Sessioni uniche: {stats['unique_sessions']}")
            print(f"Conversazioni con errori: {stats['errors']}")
            print(f"Conversazioni con feedback: {stats['with_feedback']}")
            print(f"\nMetriche RAGAS medie:")
            print(f"  Faithfulness: {stats['avg_faithfulness']}")
            print(f"  Answer Relevancy: {stats['avg_relevancy']}")
            print(f"  Context Precision: {stats['avg_precision']}")
            print(f"  Latency media: {stats['avg_latency_ms']}ms")

        elif choice == "4":
            search_term = input("Parola chiave: ").strip()
            results = search_conversations(search_term)
            print(f"\n🔎 Trovate {len(results)} conversazioni con '{search_term}':\n")
            for conv in results:
                print(f"ID: {conv['id']} | {conv['timestamp']}")
                print(f"Q: {conv['question']}")
                print(f"A: {conv['answer'][:150]}...")
                print("-" * 80)

        elif choice == "5":
            filename = input("Nome file output (default: conversations_export.json): ").strip() or "conversations_export.json"
            export_to_json(filename)

        elif choice == "6":
            print("\n💡 Esempio query SQL:")
            print("SELECT question, answer FROM conversations WHERE faithfulness > 0.8 LIMIT 10")
            print()
            sql = input("Query SQL: ").strip()

            conn = connect_db()
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            try:
                cursor.execute(sql)
                rows = cursor.fetchall()

                if rows:
                    print(f"\n✅ Risultati ({len(rows)} righe):\n")
                    for row in rows:
                        print(dict(row))
                else:
                    print("\n❌ Nessun risultato")
            except Exception as e:
                print(f"\n❌ Errore SQL: {e}")
            finally:
                conn.close()

        elif choice == "0":
            print("\n👋 Arrivederci!")
            break

        else:
            print("❌ Opzione non valida")

if __name__ == "__main__":
    if not Path(DB_PATH).exists():
        print(f"❌ Database non trovato: {DB_PATH}")
        print("Assicurati che il backend sia stato avviato almeno una volta.")
    else:
        main()

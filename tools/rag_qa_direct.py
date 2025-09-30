#!/usr/bin/env python3
"""
Script per eseguire domande direttamente al sistema RAG e salvare le risposte.
"""

import os
import sys
import json
import argparse
import time
from pathlib import Path
from datetime import datetime

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
from rag_local.rag.config import load_config
from rag_local.rag.pipeline import RAGPipeline


def load_questions(questions_file):
    """Carica le domande dal file JSON."""
    with open(questions_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Estrai solo le domande senza l'ID
    questions = [{"id": item["id"], "question": item["question"]} for item in data.get("tests", [])]
    return questions


def save_response(question, answer, output_dir):
    """Salva la risposta in un file JSON con timestamp."""
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"risposta_{timestamp}.json"
    
    # Prepara il formato della risposta
    response_data = {
        "timestamp": datetime.now().isoformat(),
        "question": question["question"],
        "answer": answer.get("answer", ""),
        "profile": answer.get("profile", ""),
        "contexts": answer.get("contexts", []),
        "metadata": {
            "session_id": f"direct_qa_{timestamp}",
            "question_id": question["id"]
        }
    }
    
    output_path = os.path.join(output_dir, filename)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(response_data, f, ensure_ascii=False, indent=2)
    
    return output_path


def run_qa_session(config_path, questions_file, output_dir="Cursor/archivio"):
    """Esegue le domande sul sistema RAG e salva le risposte."""
    # Carica la configurazione
    cfg = load_config(config_path)
    
    # Inizializza il pipeline RAG
    print(f"Inizializzazione pipeline RAG con configurazione: {config_path}")
    pipeline = RAGPipeline(cfg)
    
    # Carica le domande
    questions = load_questions(questions_file)
    print(f"Caricate {len(questions)} domande da eseguire")
    
    # Esegui ogni domanda
    for i, question in enumerate(questions, 1):
        print(f"\n[{i}/{len(questions)}] Domanda: {question['question']}")
        
        try:
            # Esegui la domanda
            start_time = time.time()
            answer = pipeline.answer(question["question"])
            elapsed_time = time.time() - start_time
            
            print(f"Risposta generata in {elapsed_time:.2f} secondi")
            
            # Salva la risposta
            output_path = save_response(question, answer, output_dir)
            print(f"Risposta salvata in: {output_path}")
            
            # Stampa un riassunto della risposta
            print(f"Risposta: {answer['answer'][:100]}...")
            
        except Exception as e:
            print(f"Errore nell'elaborazione della domanda: {e}")
    
    print(f"\nTutte le {len(questions)} domande sono state elaborate e salvate in {output_dir}")


def main():
    """Funzione principale."""
    parser = argparse.ArgumentParser(description="Esegui domande su RAG e salva le risposte")
    parser.add_argument(
        "--config", 
        default="rag_local/config.high_chroma_gemma.yaml",
        help="Configurazione da utilizzare (default: rag_local/config.high_chroma_gemma.yaml)"
    )
    parser.add_argument(
        "--questions", 
        default="tests/qa_il_suite.json",
        help="File JSON contenente le domande (default: tests/qa_il_suite.json)"
    )
    parser.add_argument(
        "--output-dir", 
        default="Cursor/archivio",
        help="Directory di output per le risposte (default: Cursor/archivio)"
    )
    
    args = parser.parse_args()
    
    # Assicurati che la directory di output esista
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Esegui la sessione Q&A
    run_qa_session(args.config, args.questions, args.output_dir)


if __name__ == "__main__":
    main()

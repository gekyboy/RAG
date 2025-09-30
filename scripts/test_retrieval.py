#!/usr/bin/env python
"""
Test Retrieval - Testa la qualità del retrieval per valori numerici e riferimenti normativi

Questo script esegue una serie di test specifici per valutare la qualità del
retrieval per valori numerici e riferimenti normativi, confrontando diverse
configurazioni di RAG.
"""

import os
import sys
import json
import argparse
import logging
import time
import subprocess
from typing import Dict, Any, List, Optional
from pathlib import Path

# Configurazione logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_retrieval")

# Path repository
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(REPO_ROOT))

# Test case predefiniti
DEFAULT_TESTS = [
    {
        "id": "IL-08_21_scope",
        "question": "Qual è lo scopo del controllo visivo delle saldature e a quali norme si riferisce la procedura?",
        "must_include": ["UNI EN ISO 9712", "UNI EN ISO 17637", "UNI EN ISO 5817"],
        "notes": "Documento IL-08_21 Controllo visivo delle saldature."
    },
    {
        "id": "IL-08_21_lux",
        "question": "Qual è il limite di luminosità ambiente per il controllo visivo e come si misura?",
        "must_include": ["500 lx", "luxometro"],
        "notes": "IL-08_21 §5 e §6."
    },
    {
        "id": "IL-08_22_range",
        "question": "Nei controlli con liquidi penetranti, quale intervallo di temperatura è ammesso e qual è il limite di luminosità?",
        "must_include": ["10°", "50°", "500 lx"],
        "notes": "IL-08_22 §5."
    },
    {
        "id": "IL-08_12_lab",
        "question": "Quanto tempo vanno conservati i provini di saldatura nel laboratorio di analisi?",
        "must_include": ["1 mese"],
        "notes": "IL-08_12 §4 responsabilità."
    },
    {
        "id": "IL-08_01_code",
        "question": "Spiega come è composto il codice parlante dei particolari a disegno (significato di SS, Ns, Np, AA).",
        "must_include": ["SS", "Ns", "Np", "AA"],
        "notes": "IL-08_01 §6.1 e tabella."
    },
    {
        "id": "IL-08_10_wip",
        "question": "Nel controllo in produzione, cosa succede ai prodotti non conformi rilevati in processo?",
        "must_include": ["magazzino WIP", "magazzino 01"],
        "notes": "IL-08_10 §1-3."
    },
    {
        "id": "IL-08_06_vendor",
        "question": "Nella valutazione statica fornitori, qual è il punteggio massimo e come incidono le certificazioni?",
        "must_include": ["60 punti", "ulteriori 10 punti", "ISO 9001", "ISO 14001", "ISO 45001"],
        "notes": "IL-08_06 §5.2."
    },
    {
        "id": "IL-08_17_holes",
        "question": "Come si dimensionano fori/asole nel file di taglio quando il disegno non riporta tolleranze?",
        "must_include": ["+0,1 mm"],
        "notes": "IL-08_17 §4 Fori e scassi/asole."
    },
    {
        "id": "IL-08_03_classes",
        "question": "Quali classi di importanza usa OVV per le caratteristiche di prodotto e come compaiono in disegno/Control Plan?",
        "must_include": ["Rintracciabile", "Critico", "Importante", "Secondaria", "R", "C"],
        "notes": "IL-08_03 §5.3 e matrice."
    }
]

def run_command(cmd: str, timeout: int = 60) -> tuple[str, str, int]:
    """Esegue un comando di sistema.
    
    Args:
        cmd: Comando da eseguire
        timeout: Timeout in secondi
        
    Returns:
        Tuple con (stdout, stderr, exit_code)
    """
    try:
        process = subprocess.Popen(
            cmd, 
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=True,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        stdout, stderr = process.communicate(timeout=timeout)
        return stdout, stderr, process.returncode
        
    except subprocess.TimeoutExpired:
        process.kill()
        logger.error(f"Comando terminato per timeout: {cmd}")
        return "", f"Timeout after {timeout}s", 1
    except Exception as e:
        logger.error(f"Errore esecuzione comando {cmd}: {e}")
        return "", str(e), 1


def test_query(query: str, collection: str, config: str = "quality") -> tuple[str, bool]:
    """Esegue una query e ottiene la risposta.
    
    Args:
        query: Query da testare
        collection: Nome collection da usare
        config: Configurazione da usare
        
    Returns:
        Tuple con (risposta, successo)
    """
    cmd = f'set RAG_COLLECTION_NAME={collection} && python {REPO_ROOT}/rag_local/main.py --mode query --config {config} --question "{query}"'
    
    logger.info(f"Esecuzione query su {collection}: {query}")
    stdout, stderr, exit_code = run_command(cmd, timeout=120)
    
    if exit_code != 0:
        logger.error(f"Errore query: {stderr}")
        return stderr, False
        
    # Estrai risposta
    response_start = stdout.find("=== RISPOSTA ===")
    if response_start == -1:
        logger.error("Formato risposta non valido")
        return stdout, False
        
    response = stdout[response_start:].strip()
    return response, True


def check_includes(response: str, must_include: List[str]) -> tuple[bool, List[str]]:
    """Verifica se la risposta include tutti i termini richiesti.
    
    Args:
        response: Risposta da verificare
        must_include: Lista di termini che devono essere inclusi
        
    Returns:
        Tuple con (successo, termini_mancanti)
    """
    missing = []
    for term in must_include:
        if term not in response:
            missing.append(term)
            
    return len(missing) == 0, missing


def run_tests(tests: List[Dict[str, Any]], collections: List[str], output_file: Optional[str] = None) -> Dict[str, Any]:
    """Esegue tutti i test e genera report.
    
    Args:
        tests: Lista di test da eseguire
        collections: Lista di collection da testare
        output_file: File di output per report JSON
        
    Returns:
        Risultati aggregati
    """
    results = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "collections": collections,
        "tests": [],
        "summary": {}
    }
    
    # Inizializza contatori
    success_by_collection = {coll: 0 for coll in collections}
    partial_by_collection = {coll: 0 for coll in collections}
    failed_by_collection = {coll: 0 for coll in collections}
    
    # Esegui test
    for test in tests:
        test_id = test["id"]
        question = test["question"]
        must_include = test["must_include"]
        notes = test.get("notes", "")
        
        logger.info(f"Test {test_id}: {question}")
        
        test_result = {
            "id": test_id,
            "question": question,
            "must_include": must_include,
            "notes": notes,
            "collections": {}
        }
        
        for collection in collections:
            # Esegui query
            response, success = test_query(question, collection)
            if not success:
                test_result["collections"][collection] = {
                    "status": "error",
                    "response": response,
                    "missing": must_include,
                    "includes": []
                }
                failed_by_collection[collection] += 1
                continue
                
            # Verifica inclusioni
            all_included, missing = check_includes(response, must_include)
            includes = [term for term in must_include if term not in missing]
            
            status = "success" if all_included else "partial" if includes else "failed"
            test_result["collections"][collection] = {
                "status": status,
                "response": response,
                "missing": missing,
                "includes": includes
            }
            
            # Aggiorna contatori
            if status == "success":
                success_by_collection[collection] += 1
            elif status == "partial":
                partial_by_collection[collection] += 1
            else:
                failed_by_collection[collection] += 1
        
        results["tests"].append(test_result)
        
    # Genera sommario
    for collection in collections:
        total = len(tests)
        success = success_by_collection[collection]
        partial = partial_by_collection[collection]
        failed = failed_by_collection[collection]
        
        results["summary"][collection] = {
            "total": total,
            "success": success,
            "partial": partial,
            "failed": failed,
            "success_rate": round(success / total * 100, 2),
            "partial_rate": round(partial / total * 100, 2),
            "failed_rate": round(failed / total * 100, 2)
        }
        
    # Stampa report
    for collection in collections:
        summary = results["summary"][collection]
        logger.info(f"Risultati per {collection}:")
        logger.info(f"  Successo: {summary['success']}/{summary['total']} ({summary['success_rate']}%)")
        logger.info(f"  Parziale: {summary['partial']}/{summary['total']} ({summary['partial_rate']}%)")
        logger.info(f"  Falliti: {summary['failed']}/{summary['total']} ({summary['failed_rate']}%)")
    
    # Salva report
    if output_file:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        logger.info(f"Report salvato in {output_file}")
        
    return results


def main():
    """Punto di ingresso principale."""
    parser = argparse.ArgumentParser(description="Test Retrieval - Testa qualità retrieval")
    parser.add_argument("--collections", nargs="+", default=["docs_pc", "docs_pc_smart_fast", "docs_pc_smart_quality"],
                        help="Elenco collection da testare")
    parser.add_argument("--tests", help="File JSON con test personalizzati")
    parser.add_argument("--output", default="reports/retrieval_test_results.json",
                        help="File output per report JSON")
    args = parser.parse_args()
    
    # Carica test
    if args.tests:
        try:
            with open(args.tests, "r", encoding="utf-8") as f:
                test_data = json.load(f)
                tests = test_data.get("tests", DEFAULT_TESTS)
        except Exception as e:
            logger.error(f"Errore caricamento test: {e}")
            tests = DEFAULT_TESTS
    else:
        tests = DEFAULT_TESTS
    
    # Crea directory output
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Esegui test
    results = run_tests(tests, args.collections, args.output)
    
    # Determina esito complessivo
    best_collection = max(args.collections, key=lambda c: results["summary"][c]["success_rate"])
    worst_collection = min(args.collections, key=lambda c: results["summary"][c]["success_rate"])
    
    logger.info(f"Test completati.")
    logger.info(f"Migliore collection: {best_collection} ({results['summary'][best_collection]['success_rate']}%)")
    logger.info(f"Peggiore collection: {worst_collection} ({results['summary'][worst_collection]['success_rate']}%)")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())

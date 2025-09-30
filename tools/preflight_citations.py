#!/usr/bin/env python3
"""
Pre-flight check per la vettorializzazione con citazioni.
Verifica che tutti i prerequisiti siano soddisfatti e configura l'ambiente per le citazioni.
"""

import os
import sys
import json
import requests
import platform
import psutil
from pathlib import Path
import subprocess

# Aggiungi il percorso al PYTHONPATH
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import progetto
try:
    from rag_local.rag.config import load_config
except ImportError:
    print("ERRORE: Impossibile importare rag_local.rag.config")
    sys.exit(1)

# Costanti
BENCH_DIR = Path("bench")
BENCH_DIR.mkdir(exist_ok=True)
TESTS_DIR = Path("tests")
TESTS_DIR.mkdir(exist_ok=True)

def check_ollama():
    """Verifica che Ollama sia raggiungibile e contenga i modelli necessari."""
    print("Verifica Ollama...")
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code != 200:
            return False, f"Ollama non risponde correttamente: status code {response.status_code}"
        
        data = response.json()
        models = data.get("models", [])
        
        required_models = ["bge-m3:latest", "llama3.1:8b-instruct-q4_K_M"]
        missing_models = []
        
        for required_model in required_models:
            found = False
            for model in models:
                if model.get("name") == required_model:
                    found = True
                    break
            
            if not found:
                missing_models.append(required_model)
        
        if missing_models:
            return False, f"Modelli mancanti in Ollama: {', '.join(missing_models)}"
        
        return True, "Ollama raggiungibile e modelli necessari presenti"
    except Exception as e:
        return False, f"Errore durante la verifica di Ollama: {str(e)}"

def check_qdrant():
    """Verifica che Qdrant sia raggiungibile e in salute."""
    print("Verifica Qdrant...")
    try:
        response = requests.get("http://localhost:6333/healthz", timeout=5)
        if response.status_code == 200 and "healthz check passed" in response.text:
            # Ottieni anche la versione
            version_response = requests.get("http://localhost:6333/", timeout=5)
            if version_response.status_code == 200:
                version_data = version_response.json()
                version = version_data.get("version", "unknown")
                return True, f"Qdrant in salute (versione {version})"
            return True, "Qdrant in salute"
        return False, f"Qdrant non in salute: status code {response.status_code}, response: {response.text}"
    except Exception as e:
        return False, f"Errore durante la verifica di Qdrant: {str(e)}"

def check_corpus():
    """Verifica che il corpus esista e non sia vuoto."""
    print("Verifica corpus...")
    try:
        # Prova prima con profilo 'mid'
        try:
            cfg = load_config('mid')
            print("Profilo 'mid' caricato correttamente")
        except Exception:
            # Fallback su 'fast' se 'mid' non esiste
            cfg = load_config('fast')
            print("AVVISO: Profilo 'mid' non trovato, fallback su 'fast'")
        
        corpus_path = cfg.paths.get("corpus_jsonl")
        
        if not corpus_path:
            return False, "Percorso corpus_jsonl non trovato nella configurazione"
        
        if not os.path.exists(corpus_path):
            return False, f"File corpus {corpus_path} non trovato"
        
        # Conta le linee nel file
        with open(corpus_path, 'r', encoding='utf-8') as f:
            n_docs = sum(1 for _ in f)
        
        if n_docs == 0:
            return False, f"File corpus {corpus_path} è vuoto"
        
        # Verifica la presenza di metadati necessari
        with open(corpus_path, 'r', encoding='utf-8') as f:
            # Leggi solo la prima riga per verificare
            try:
                first_doc = json.loads(f.readline())
                metadata = first_doc.get("metadata", {})
                
                missing_metadata = []
                for key in ["source_file", "page", "title", "doc_id"]:
                    if key not in metadata:
                        missing_metadata.append(key)
                
                if missing_metadata:
                    return True, {
                        "corpus_path": corpus_path,
                        "n_docs": n_docs,
                        "warning": f"Metadati mancanti: {missing_metadata}. Sarà necessario allineare i metadati."
                    }
            except Exception as e:
                print(f"AVVISO: Errore nel parsing del primo documento: {str(e)}")
        
        return True, {"corpus_path": corpus_path, "n_docs": n_docs}
    except Exception as e:
        return False, f"Errore durante la verifica del corpus: {str(e)}"

def get_device_info():
    """Raccoglie informazioni sul dispositivo."""
    print("Raccolta informazioni sul dispositivo...")
    device_info = {
        "os": f"{platform.system()} {platform.version()}",
        "python": platform.python_version(),
        "cpu": {
            "cores": os.cpu_count(),
            "model": platform.processor()
        },
        "ram": {
            "total_gb": round(psutil.virtual_memory().total / (1024**3), 2)
        }
    }
    
    # Informazioni GPU
    try:
        # Prova a ottenere informazioni sulla GPU NVIDIA con nvidia-smi
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0:
            gpu_info = result.stdout.strip().split(',')
            if len(gpu_info) >= 3:
                device_info["gpu"] = {
                    "name": gpu_info[0].strip(),
                    "memory_total": gpu_info[1].strip(),
                    "driver_version": gpu_info[2].strip()
                }
        else:
            # Se nvidia-smi fallisce, prova a ottenere informazioni generiche
            device_info["gpu"] = {"info": "GPU information not available"}
    except Exception as e:
        device_info["gpu"] = {"error": str(e)}
    
    return device_info

def setup_environment():
    """Configura le variabili d'ambiente per le citazioni."""
    print("Configurazione ambiente per citazioni...")
    
    # Imposta variabili d'ambiente
    os.environ["RAG_REQUIRE_CITATIONS"] = "1"
    os.environ["RAG_CITATION_FORMAT"] = "(%source_file, p.%page)"
    
    print("Variabili d'ambiente impostate:")
    print(f"  RAG_REQUIRE_CITATIONS={os.environ.get('RAG_REQUIRE_CITATIONS')}")
    print(f"  RAG_CITATION_FORMAT={os.environ.get('RAG_CITATION_FORMAT')}")
    
    return True

def create_qa_suite():
    """Crea il file di suite QA con le domande di test."""
    print("Creazione suite di domande QA...")
    
    qa_suite_content = {
        "global": {
            "citation_hint": "Cita SEMPRE le fonti come (NOME_FILE_PDF_COMPLETO, p.X). Usa metadata.source_file. Se la pagina manca usa p.? ma non omettere il nome file.",
            "top_k": 50,
            "rerank_top_k": 8,
            "require_citations": True,
            "citation_format": "(%source_file, p.%page)"
        },
        "tests": [
            {
                "id": "IL-08_21_scope",
                "question": "Qual è lo scopo del controllo visivo delle saldature e a quali norme si riferisce la procedura? Rispondi citando (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["UNI EN ISO 9712", "UNI EN ISO 17637", "UNI EN ISO 5817"],
                "must_cite_pdfs": ["^IL-08_21.*Controllo.*visivo.*saldature.*\\.pdf$"],
                "source_globs": ["IL-08_21*.pdf"],
                "notes": "Usa il PDF IL-08_21 (controllo visivo saldature)."
            },
            {
                "id": "IL-08_21_lux",
                "question": "Qual è il limite di luminosità ambiente per il controllo visivo e come si misura? Rispondi citando (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["500 lx", "luxometro"],
                "must_cite_pdfs": ["^IL-08_21.*Controllo.*visivo.*saldature.*\\.pdf$"],
                "source_globs": ["IL-08_21*.pdf"],
                "notes": "Sezione requisiti illuminamento in IL-08_21."
            },
            {
                "id": "IL-08_22_range",
                "question": "Nei controlli con liquidi penetranti, quale intervallo di temperatura è ammesso e qual è il limite di luminosità? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["10°", "50°", "500 lx"],
                "must_cite_pdfs": ["^IL-08_22.*Penetranti.*|^IL-08_22.*Liquidi.*penetranti.*\\.pdf$"],
                "source_globs": ["IL-08_22*.pdf"],
                "notes": "Requisiti ambientali in IL-08_22."
            },
            {
                "id": "IL-08_12_lab",
                "question": "Quanto tempo vanno conservati i provini di saldatura nel laboratorio di analisi? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["1 mese"],
                "must_cite_pdfs": ["^IL-08_12.*Laboratorio.*|^IL-08_12.*analisi.*\\.pdf$"],
                "source_globs": ["IL-08_12*.pdf"],
                "notes": "Sezione responsabilità/registrazioni in IL-08_12."
            },
            {
                "id": "IL-08_01_code",
                "question": "Spiega come è composto il codice parlante dei particolari a disegno (significato di SS, Ns, Np, AA). Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["SS", "Ns", "Np", "AA"],
                "must_cite_pdfs": ["^IL-08_01.*Codice.*parlante.*|^IL-08_01.*particolari.*disegno.*\\.pdf$"],
                "source_globs": ["IL-08_01*.pdf"],
                "notes": "Paragrafo 6.1 + tabella in IL-08_01."
            },
            {
                "id": "IL-08_10_wip",
                "question": "Nel controllo in produzione, cosa succede ai prodotti non conformi rilevati in processo? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["magazzino WIP", "magazzino 01"],
                "must_cite_pdfs": ["^IL-08_10.*Controllo.*produzione.*|^IL-08_10.*Produzione.*\\.pdf$"],
                "source_globs": ["IL-08_10*.pdf"],
                "notes": "Flussi NC in IL-08_10."
            },
            {
                "id": "IL-08_06_vendor",
                "question": "Nella valutazione statica fornitori, qual è il punteggio massimo e come incidono le certificazioni? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["60 punti", "ulteriori 10 punti", "ISO 9001", "ISO 14001", "ISO 45001"],
                "must_cite_pdfs": ["^IL-08_06.*Valutazione.*fornitori.*|^IL-08_06.*Vendor.*\\.pdf$"],
                "source_globs": ["IL-08_06*.pdf"],
                "notes": "Criteri punteggio/certificazioni in IL-08_06."
            },
            {
                "id": "IL-08_17_holes",
                "question": "Come si dimensionano fori/asole nel file di taglio quando il disegno non riporta tolleranze? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["+0,1 mm"],
                "must_cite_pdfs": ["^IL-08_17.*Fori.*asole.*|^IL-08_17.*Taglio.*\\.pdf$"],
                "source_globs": ["IL-08_17*.pdf"],
                "notes": "Paragrafo 'Fori e scassi/asole' in IL-08_17."
            },
            {
                "id": "IL-08_18_tube",
                "question": "Quale software è citato per adeguare i raggi a 3D dei tubi e dove si salvano i file per la lasertube? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["VGP3D", "\\\\srvfile\\OVV_DATA\\TECHNICAL_DATA\\CAD_CAM\\3D LASER TUBE\\3D LASER TUBE"],
                "must_cite_pdfs": ["^IL-08_18.*Tubi.*3D.*|^IL-08_18.*Laser.*Tube.*\\.pdf$"],
                "source_globs": ["IL-08_18*.pdf"],
                "notes": "Procedure tubi/lasertube in IL-08_18."
            },
            {
                "id": "IL-08_03_classes",
                "question": "Quali classi di importanza usa OVV per le caratteristiche di prodotto e come compaiono in disegno/Control Plan? Cita (NOME_FILE_PDF_COMPLETO, p.X).",
                "must_include": ["Rintracciabile", "Critico", "Importante", "Secondaria", "R", "C"],
                "must_cite_pdfs": ["^IL-08_03.*Classi.*importanza.*|^IL-08_03.*Control.*Plan.*\\.pdf$"],
                "source_globs": ["IL-08_03*.pdf"],
                "notes": "Sezione 5.3 + matrice in IL-08_03."
            }
        ]
    }
    
    # Crea la directory tests se non esiste
    qa_suite_path = TESTS_DIR / "qa_il_suite.json"
    
    with open(qa_suite_path, "w", encoding="utf-8") as f:
        json.dump(qa_suite_content, f, indent=2, ensure_ascii=False)
    
    print(f"Suite di domande QA creata in: {qa_suite_path}")
    return True

def main():
    """Esegue tutti i controlli pre-flight."""
    print("=== PRE-FLIGHT CHECK CON VERIFICA CITAZIONI ===")
    
    results = {
        "ollama": {"status": False},
        "qdrant": {"status": False},
        "corpus": {"status": False},
        "corpus_path": "",
        "n_docs": 0,
        "env_setup": False,
        "qa_suite": False,
        "device_info": {}
    }
    
    # Verifica Ollama
    ollama_ok, ollama_info = check_ollama()
    results["ollama"]["status"] = ollama_ok
    results["ollama"]["info"] = ollama_info
    
    # Verifica Qdrant
    qdrant_ok, qdrant_info = check_qdrant()
    results["qdrant"]["status"] = qdrant_ok
    results["qdrant"]["info"] = qdrant_info
    
    # Verifica corpus
    corpus_ok, corpus_info = check_corpus()
    if corpus_ok:
        if isinstance(corpus_info, dict):
            results["corpus_path"] = corpus_info.get("corpus_path", "")
            results["n_docs"] = corpus_info.get("n_docs", 0)
            if "warning" in corpus_info:
                results["corpus"] = {"status": True, "warning": corpus_info["warning"]}
            else:
                results["corpus"] = {"status": True, "info": f"Corpus trovato con {corpus_info.get('n_docs', 0)} documenti"}
        else:
            results["corpus"] = {"status": True, "info": corpus_info}
    else:
        results["corpus"] = {"status": False, "info": corpus_info}
    
    # Setup ambiente
    env_ok = setup_environment()
    results["env_setup"] = env_ok
    
    # Crea suite QA
    qa_suite_ok = create_qa_suite()
    results["qa_suite"] = qa_suite_ok
    
    # Informazioni sul dispositivo
    results["device_info"] = get_device_info()
    
    # Salva risultati
    with open(BENCH_DIR / "preflight_citations.json", "w") as f:
        json.dump(results, f, indent=2)
    
    # Verifica se tutti i controlli sono passati
    all_ok = ollama_ok and qdrant_ok and corpus_ok and env_ok and qa_suite_ok
    
    # Stampa risultati
    print("\n=== RISULTATI PRE-FLIGHT ===")
    print(f"Ollama: {'OK' if ollama_ok else 'FAIL'} - {ollama_info}")
    print(f"Qdrant: {'OK' if qdrant_ok else 'FAIL'} - {qdrant_info}")
    print(f"Corpus: {'OK' if corpus_ok else 'FAIL'} - {corpus_info if not corpus_ok else f'Trovato con {results['n_docs']} documenti'}")
    print(f"Setup ambiente: {'OK' if env_ok else 'FAIL'}")
    print(f"Suite QA: {'OK' if qa_suite_ok else 'FAIL'}")
    print(f"\nStato complessivo: {'OK' if all_ok else 'FAIL'}")
    print(f"\nRisultati salvati in {BENCH_DIR / 'preflight_citations.json'}")
    
    # Se uno dei controlli fallisce, genera un BLOCKER_REPORT
    if not ollama_ok:
        with open(BENCH_DIR / "BLOCKER_REPORT_ollama.json", "w") as f:
            json.dump({"error": "Ollama not reachable", "details": ollama_info}, f, indent=2)
        print("\nBLOCKER_REPORT: Ollama not reachable")
    
    if not qdrant_ok:
        with open(BENCH_DIR / "BLOCKER_REPORT_qdrant.json", "w") as f:
            json.dump({"error": "Qdrant not healthy", "details": qdrant_info}, f, indent=2)
        print("\nBLOCKER_REPORT: Qdrant not healthy")
    
    if not corpus_ok:
        with open(BENCH_DIR / "BLOCKER_REPORT_corpus.json", "w") as f:
            json.dump({"error": "corpus_jsonl missing/empty", "details": corpus_info}, f, indent=2)
        print("\nBLOCKER_REPORT: corpus_jsonl missing/empty")
    
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())

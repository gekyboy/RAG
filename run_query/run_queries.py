from __future__ import annotations

import json
from pathlib import Path

from rag_local.rag.config import load_config
from rag_local.rag.pipeline import RAGPipeline

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "run_query" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# elenco di domande da testare
questions = [
    "Quali sono le fasi previste per la pianificazione dei processi produttivi e quali figure aziendali ne sono responsabili?",
    "Come viene strutturato il processo di industrializzazione di un nuovo prodotto e quali documenti lo regolano?",
    "Quali indicatori di performance devono essere analizzati durante il riesame di direzione e con quale frequenza?",
    "In che modo l'azienda assicura la disponibilità e la competenza delle risorse umane e strumentali?",
    "Qual è la procedura per la compilazione, l'archiviazione e la conservazione dei documenti di registrazione?",
    "Come viene pianificato e condotto un audit interno e quali sono i criteri per selezionare le aree da verificare?",
    "Quali misure sono previste per la protezione dei materiali e dei prodotti durante le fasi di stoccaggio e trasporto?",
    "Quali controlli in-process vengono effettuati per garantire la conformità dei prodotti e dei servizi?",
    "Come vengono identificati i lotti di produzione e quali strumenti consentono la rintracciabilità completa del prodotto?",
    "Quali sono i criteri di scelta dei fornitori e come vengono monitorate le loro prestazioni?",
    "Quali strumenti e indicatori vengono utilizzati per monitorare l'efficacia del sistema di gestione?",
    "Quali procedure sono previste per ridurre l'impatto ambientale e gestire eventuali emergenze ambientali?",
    "Qual è il flusso di gestione per prodotti non conformi e quali sono le opzioni di trattamento?",
    "Quali elementi vengono considerati per la pianificazione della produzione e quali strumenti software supportano l'attività?",
    "Quali passaggi deve seguire l'azienda quando introduce un nuovo prodotto o modifica un prodotto esistente?"
]


def run_test(config_name: str, out_file: Path) -> None:
    # carica la configurazione (fast o quality)
    cfg = load_config(config_name)
    pipe = RAGPipeline(cfg)
    results: list[dict] = []

    for q in questions:
        # esegue la query e ottiene la risposta completa in formato dict
        res = pipe.answer(q)
        # seleziona i campi utili per l'analisi
        results.append({
            "question": q,
            "answer": res.get("answer"),
            "contexts": res.get("contexts")  # include titoli, pagine e punteggi
        })

    # salva in JSON con indentazione leggibile
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    # esecuzione per tutti i profili con output in run_query/results
    run_test("fast", RESULTS_DIR / "risultati_fast.json")
    run_test("quality", RESULTS_DIR / "risultati_quality.json")
    run_test("quality.custom", RESULTS_DIR / "risultati_quality_custom.json")
    print(f"[DONE] Risultati salvati in: {RESULTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

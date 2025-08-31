# Implementation Plan

[Overview]
Pulizia selettiva e sicura di artefatti di benchmark e directory vuote, mantenendo intatte le funzionalità e gli script di test/benchmark.

Questo intervento esegue una revisione dei file di output dei benchmark e rimuove solo quelli obsoleti in base alla policy scelta (Moderata). Verranno eliminati esclusivamente gli artefatti legati a configurazioni non più supportate o alle esecuzioni “experimental/quick”. Saranno inoltre rimosse directory vuote residue (es. rag_local/benchmark e sottodirectory results/ se presenti e inutilizzate). Non verranno toccati i dati di indice (benchmark/data/chroma, data/chroma), i modelli locali, né gli script *.bat. Al termine si prevedono smoke test per garantire assenza di regressioni funzionali e prestazionali.

[Types]  
Nessuna modifica al type system o agli schemi YAML.

Non sono previste nuove strutture dati né cambi ai file di configurazione; i profili attivi e supportati (fast_no_rerank, quality_full) restano invariati.

[Files]
Pulizia di file di output e rimozione directory vuote senza modifiche al codice sorgente.

Dettaglio:
- Nuovi file da creare
  - Nessuno.

- File esistenti da modificare
  - Nessuno.

- File da eliminare (policy Moderata confermata)
  - benchmark/results/experimental_quality_final.json
  - benchmark/results/experimental_quality_latest.json
  - benchmark/results/experimental_quality_logged.json
  - benchmark/results/experimental_quality_quick.json
  - benchmark/results/experimental_quality.json
  - benchmark/results/experimental_quality2.json
  - benchmark/results/experimental_quality3.json
  - benchmark/results/experimental_quick.json
  - benchmark/results/experimental_vs_baseline.json
  - benchmark/results/quick_benchmark_results.json
  - Nota: si mantengono baseline_*.json, benchmark_auto_*.json, benchmark_report*.txt, benchmark_report.txt, smokes_report.txt, resoconto_stato_attuale.txt, decision_quality.txt, opentelemetry_check.txt, telemetry_check.txt, test_chroma_import.txt, runner_log.txt, debug_log.txt, report_finale_ovv.txt, grafico_risultati.txt, benchmark_results_*.json (non rientrano nel pattern “experimental_* / quick_*”).

- Directory da eliminare o ripulire
  - rag_local/benchmark/results/ (vuota) → eliminare la sottodirectory se presente e poi rimuovere rag_local/benchmark se diventa vuota.
  - Importante: NON eliminare benchmark/data/chroma né data/chroma.

- Aggiornamenti file di configurazione
  - Nessuno.

[Functions]
Nessuna modifica o aggiunta di funzioni nel codice.

Non è richiesta alcuna variazione a funzioni esistenti nei moduli rag_local/* o benchmark/scripts/*.

[Classes]
Nessuna modifica o aggiunta di classi nel codice.

La struttura delle classi (es. RAGPipeline, RAGBenchmark) non viene toccata.

[Dependencies]
Nessun cambiamento alle dipendenze.

Non si installano/rimuovono pacchetti; non si alterano i requirements.

[Testing]
Verifica end-to-end post-pulizia con smoke test e controlli benchmark leggeri.

- Smoke test:
  - python benchmark/scripts/smoke_chat.py (QUALITY default)
  - python benchmark/scripts/smoke_chat.py --config fast
  - python benchmark/scripts/direct_test.py
  - Oppure wrapper: python benchmark/scripts/run_smokes_and_report.py (genera/aggiorna benchmark/results/smokes_report.txt)
- Coerenza benchmark:
  - Esecuzione rapida non intrusiva (opzionale): python benchmark/scripts/quick_benchmark.py (non crea file con prefisso da eliminare oltre “quick_benchmark_results.json”, che potrà essere nuovamente ignorato/eliminato se necessario)
- Regressione:
  - La policy globale impone che eventuali modifiche non comportino regressioni; questa pulizia non tocca logica né configurazioni, ma verificare che gli script funzionino regolarmente dopo la rimozione degli artefatti.

[Implementation Order]
Esecuzione in due fasi: eliminazione artefatti obsoleti e rimozione directory vuote, poi smoke test di verifica.

1. Dry-run (simulazione) dei file candidati all’eliminazione:
   - Verifica elenco dei file “experimental_*” e “quick_*” in benchmark/results.
   - Comandi PowerShell (simulazione):
     - Get-ChildItem -Path benchmark/results -Filter "experimental_*.json"
     - Get-ChildItem -Path benchmark/results -Filter "quick_*.json"
     - Get-Item benchmark/results/quick_benchmark_results.json -ErrorAction SilentlyContinue
2. Eliminazione file obsoleti (policy Moderata):
   - PowerShell:
     - Remove-Item benchmark/results/experimental_*.json -Force -ErrorAction SilentlyContinue
     - Remove-Item benchmark/results/quick_*.json -Force -ErrorAction SilentlyContinue
     - Remove-Item benchmark/results/quick_benchmark_results.json -Force -ErrorAction SilentlyContinue
   - Non eliminare baseline_*, benchmark_auto_*, benchmark_results_*, benchmark_report*.txt, benchmark_report.txt, smokes_report.txt, resoconto_stato_attuale.txt, decision_quality.txt, opentelemetry_check.txt, telemetry_check.txt, test_chroma_import.txt, runner_log.txt, debug_log.txt, report_finale_ovv.txt, grafico_risultati.txt.
3. Rimozione directory vuote:
   - Se esiste rag_local/benchmark/results (vuota): Remove-Item rag_local/benchmark/results -Force
   - Se dopo la rimozione la directory rag_local/benchmark è vuota: Remove-Item rag_local/benchmark -Force
4. Verifica preservazione dati e modelli:
   - Confermare che benchmark/data/chroma e data/chroma restino invariati.
   - Non toccare rag_local/models/*.
5. Smoke test:
   - python benchmark/scripts/run_smokes_and_report.py
   - Oppure eseguire i tre script singoli come da README.
   - Confermare exit code 0 e creare/aggiornare benchmark/results/smokes_report.txt.
6. (Opzionale) Verifica benchmark rapida:
   - python benchmark/scripts/quick_benchmark.py
   - Confermare la corretta esecuzione e la generazione di benchmark/results/quick_benchmark_results.json (se creato e ritenuto non necessario, può essere rimosso in una pulizia successiva seguendo lo stesso criterio “quick_*”).
7. Report finale:
   - Aggiornare/controllare benchmark/results/resoconto_stato_attuale.txt se già presente o generato dagli script; assicurare che lo stato sia consistente dopo la pulizia.

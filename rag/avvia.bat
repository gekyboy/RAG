@echo off
echo ======================================================
echo Processo Completo RAG - Configurazione HIGH
echo ======================================================
echo.
echo Questo script esegue in sequenza tutte le fasi del processo RAG:
echo 1. INGESTIONE: Estrazione testo dai PDF
echo 2. CHUNKING: Suddivisione documenti in chunk
echo 3. ARRICCHIMENTO: NER e metadati strutturali
echo 4. GRAFO DI CONOSCENZA: Relazioni gerarchiche tra documenti
echo 5. VETTORIALIZZAZIONE: Calcolo embedding con normalizzazione
echo 6. INDICIZZAZIONE: Popolamento vector store con HNSW ottimizzato
echo 7. VALIDAZIONE: Test con domande specifiche
echo.
echo ======================================================

REM Impostazione percorsi e variabili
set "DATA_DIR=data"
set "LOGS_DIR=data\logs"
set "CORPUS_DIR=procedure sistema"
set "CONFIG_TYPE=high"
set "PYTHONPATH=%cd%"

REM Crea le directory necessarie
if not exist "%DATA_DIR%" mkdir "%DATA_DIR%"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

REM Salva il timestamp di inizio
set "START_TIME=%time%"
echo [%date% %time%] Inizio processo completo >> "%LOGS_DIR%\processo.log"

echo.
echo [FASE 1/7] INGESTIONE: Estrazione testo dai PDF
echo.
python ingest_procedura_sistema.py --extract_text --output_dir "%DATA_DIR%"
if errorlevel 1 goto error

echo.
echo [FASE 2/7] CHUNKING: Suddivisione documenti in chunk
echo.
python scripts\process_chunking.py --input_dir "%DATA_DIR%\pdf_texts" --output_dir "%DATA_DIR%\chunks" --chunk_size 800 --overlap 200 --hybrid
if errorlevel 1 goto error

echo.
echo [FASE 3/7] ARRICCHIMENTO: NER e metadati strutturali
echo.
python scripts\process_enrichment.py --input_dir "%DATA_DIR%\chunks" --output_dir "%DATA_DIR%\enriched"
if errorlevel 1 goto error

echo.
echo [FASE 4/7] GRAFO DI CONOSCENZA: Relazioni gerarchiche tra documenti
echo.
python scripts\build_knowledge_graph.py --corpus_dir "%CORPUS_DIR%" --output "%DATA_DIR%\knowledge_graph.json"
if errorlevel 1 goto error

echo.
echo [FASE 5/7] VETTORIALIZZAZIONE: Calcolo embedding con normalizzazione
echo.
python scripts\process_vectorization.py --input_dir "%DATA_DIR%\enriched" --config "%CONFIG_TYPE%"
if errorlevel 1 goto error

echo.
echo [FASE 6/7] INDICIZZAZIONE: Popolamento vector store con HNSW ottimizzato
echo.
python scripts\populate_vectorstore.py --input_dir "%DATA_DIR%\embeddings" --config "%CONFIG_TYPE%" --vector_store "chroma"
if errorlevel 1 goto error

echo.
echo [FASE 7/7] VALIDAZIONE: Test con domande specifiche
echo.
python scripts\run_validation_tests.py --config "%CONFIG_TYPE%" --test_suite "tests\qa_il_suite.json"
if errorlevel 1 goto error

REM Salva il timestamp di fine
echo [%date% %time%] Processo completato con successo >> "%LOGS_DIR%\processo.log"
set "END_TIME=%time%"

echo.
echo ======================================================
echo PROCESSO COMPLETATO CON SUCCESSO!
echo ======================================================
echo.
echo I risultati sono disponibili nella cartella "data"
echo Il grafo di conoscenza è stato salvato in "data\knowledge_graph.json"
echo Il vector store è stato creato in "data\vector_stores\%CONFIG_TYPE%"
echo.
echo Ora è possibile eseguire query sul sistema RAG utilizzando:
echo   python scripts\run_query.py --config %CONFIG_TYPE% --query "La tua domanda"
echo.

goto end

:error
echo [%date% %time%] ERRORE: Il processo è stato interrotto >> "%LOGS_DIR%\processo.log"
echo.
echo ======================================================
echo ERRORE: Il processo è stato interrotto
echo ======================================================
echo.
echo Controlla i log in "%LOGS_DIR%" per maggiori dettagli.

:end
pause







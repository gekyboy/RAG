@echo off
REM Script per eseguire l'intera pipeline di benchmark RAG

echo =====================================================
echo Pipeline di Benchmark RAG OVV - Multi-Backend
echo =====================================================
echo.

REM Verifica prerequisiti
echo [1/7] Verifica prerequisiti...
python tools/preflight_check.py
if %ERRORLEVEL% neq 0 (
    echo ERRORE: Verifica prerequisiti fallita
    exit /b 1
)
echo OK - Prerequisiti verificati
echo.

REM Esecuzione vettorializzazione completa
echo [2/7] Esecuzione vettorializzazione completa (tutti i backend)...
python tools/full_vectorization_new.py --backends all --batch-size 64 --concurrency 4 --cache-embeddings --recreate
if %ERRORLEVEL% neq 0 (
    echo ERRORE: Vettorializzazione fallita
    exit /b 1
)
echo OK - Vettorializzazione completata
echo.

REM Smoke test
echo [3/7] Esecuzione smoke test...
python scripts/test_full_vectorization.py --backend all
if %ERRORLEVEL% neq 0 (
    echo ERRORE: Smoke test fallito
    exit /b 1
)
echo OK - Smoke test completato
echo.

REM Validazione schema
echo [4/7] Validazione schema metadati...
python tools/check_metadata_schema.py
if %ERRORLEVEL% neq 0 (
    echo AVVISO: Validazione schema non riuscita
    echo Continuazione del benchmark...
)
echo OK - Validazione schema completata
echo.

REM Benchmark retrieval
echo [5/7] Benchmark retrieval performance...
python tools/bench_vectorstores_opt.py --output bench_opt/results.json
if %ERRORLEVEL% neq 0 (
    echo ERRORE: Benchmark retrieval fallito
    exit /b 1
)
echo OK - Benchmark retrieval completato
echo.

REM QA con citazioni
echo [6/7] Test QA con citazioni...
python tools/qa_citations.py --questions bench_opt/tests.json --output bench_opt/qa_results.json
if %ERRORLEVEL% neq 0 (
    echo ERRORE: QA test fallito
    exit /b 1
)
echo OK - QA test completato
echo.

REM Generazione report
echo [7/7] Generazione report finale...
python tools/generate_bench_report.py --retrieval bench_opt/results.json --qa bench_opt/qa_results.json --output bench_opt/report.md
if %ERRORLEVEL% neq 0 (
    echo ERRORE: Generazione report fallita
    exit /b 1
)
echo OK - Report generato
echo.

echo =====================================================
echo Pipeline di Benchmark completata con successo!
echo Risultati disponibili in bench_opt/report.md
echo =====================================================

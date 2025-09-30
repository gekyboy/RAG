@echo off
REM Script per l'esecuzione ottimizzata del processo RAG
REM Utilizza l'orchestratore per gestire la memoria in modo efficiente

echo === Esecuzione Ottimizzata del Processo RAG ===
echo.

REM Imposta il percorso Python
set PYTHON_PATH=python

REM Verifica che Python sia disponibile
%PYTHON_PATH% --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Errore: Python non trovato nel PATH.
    exit /b 1
)

REM Verifica che le librerie necessarie siano installate
%PYTHON_PATH% -c "import psutil, tqdm" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installazione delle librerie necessarie...
    %PYTHON_PATH% -m pip install psutil tqdm
    if %ERRORLEVEL% neq 0 (
        echo Errore nell'installazione delle librerie. Eseguire manualmente: pip install psutil tqdm
        exit /b 1
    )
)

REM Crea le directory necessarie
mkdir "D:\OVV_RAG\rag\output" 2>nul
mkdir "D:\OVV_RAG\rag\temp" 2>nul

REM Parametri configurabili
set CONFIG=configs/high.yaml
set INPUT_DIR=procedure sistema
set OUTPUT_DIR=output
set TEMP_DIR=temp
set PHASES=all
set MAX_FILES=
set MEMORY_LIMIT=0
set BATCH_SIZE=1
set SKIP_ERRORS=
set VERBOSE=

REM Menu di configurazione
echo Configurazione:
echo.
echo 1. Esegui tutte le fasi (default)
echo 2. Esegui solo ingestione
echo 3. Esegui solo ingestione e chunking
echo 4. Esegui da ingestione a arricchimento
echo 5. Esegui da ingestione a vettorializzazione
echo 6. Limita a 5 file
echo 7. Limita a 10 file
echo 8. Abilita logging dettagliato
echo 9. Ignora errori
echo.
echo 0. Avvia elaborazione
echo.

:menu
set /p CHOICE="Seleziona un'opzione (0-9): "

if "%CHOICE%"=="1" (
    set PHASES=all
    goto menu
)
if "%CHOICE%"=="2" (
    set PHASES=ingest
    goto menu
)
if "%CHOICE%"=="3" (
    set PHASES=ingest,chunk
    goto menu
)
if "%CHOICE%"=="4" (
    set PHASES=ingest,chunk,enrich
    goto menu
)
if "%CHOICE%"=="5" (
    set PHASES=ingest,chunk,enrich,vectorize
    goto menu
)
if "%CHOICE%"=="6" (
    set MAX_FILES=--max-files 5
    goto menu
)
if "%CHOICE%"=="7" (
    set MAX_FILES=--max-files 10
    goto menu
)
if "%CHOICE%"=="8" (
    set VERBOSE=--verbose
    goto menu
)
if "%CHOICE%"=="9" (
    set SKIP_ERRORS=--skip-errors
    goto menu
)
if "%CHOICE%"=="0" (
    goto start
) else (
    echo Opzione non valida.
    goto menu
)

:start
echo.
echo Avvio elaborazione con i seguenti parametri:
echo - Configurazione: %CONFIG%
echo - Directory input: %INPUT_DIR%
echo - Directory output: %OUTPUT_DIR%
echo - Directory temporanea: %TEMP_DIR%
echo - Fasi: %PHASES%
if defined MAX_FILES (
    echo - Limite file: %MAX_FILES%
) else (
    echo - Limite file: Nessuno
)
echo - Dimensione batch: %BATCH_SIZE%
if defined SKIP_ERRORS (
    echo - Ignora errori: Sì
) else (
    echo - Ignora errori: No
)
if defined VERBOSE (
    echo - Logging dettagliato: Sì
) else (
    echo - Logging dettagliato: No
)
echo.

REM Esegui lo script ottimizzato
echo Esecuzione del processo RAG ottimizzato...
%PYTHON_PATH% D:\OVV_RAG\rag\run_rag_optimized.py --config %CONFIG% --input-dir %INPUT_DIR% --output-dir %OUTPUT_DIR% --temp-dir %TEMP_DIR% --phases %PHASES% %MAX_FILES% --memory-limit %MEMORY_LIMIT% --batch-size %BATCH_SIZE% %SKIP_ERRORS% %VERBOSE%

if %ERRORLEVEL% neq 0 (
    echo.
    echo Processo fallito! Controlla gli errori sopra.
    exit /b 1
) else (
    echo.
    echo Processo completato con successo!
)

echo.
echo I risultati dettagliati sono disponibili nella directory "%OUTPUT_DIR%".
echo.
echo Premi un tasto per continuare...
pause >nul




@echo off
REM Script per l'esecuzione ottimizzata del processo RAG (versione diretta)
REM Esegue direttamente il processo RAG con i parametri specificati

echo === Esecuzione Ottimizzata del Processo RAG (Versione Diretta) ===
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

REM Esegui lo script ottimizzato con parametri predefiniti
echo Esecuzione del processo RAG ottimizzato (versione diretta)...
echo Parametri:
echo - Fasi: ingest,chunk
echo - Limite file: 5
echo - Dimensione batch: 1
echo - Logging dettagliato: Sì
echo - Ignora errori: Sì
echo.

%PYTHON_PATH% D:\OVV_RAG\rag\run_rag_optimized.py --config configs/high.yaml --input-dir "procedure sistema" --output-dir "output" --temp-dir "temp" --phases ingest,chunk --max-files 5 --batch-size 1 --skip-errors --verbose

if %ERRORLEVEL% neq 0 (
    echo.
    echo Processo fallito! Controlla gli errori sopra.
    exit /b 1
) else (
    echo.
    echo Processo completato con successo!
)

echo.
echo I risultati dettagliati sono disponibili nella directory "output".
echo.
echo Premi un tasto per continuare...
pause >nul




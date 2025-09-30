@echo off
REM Script per eseguire il test di ingestione ottimizzato per la memoria con parametri ottimizzati

echo === Test di Ingestione Ottimizzato per la Memoria (Parametri Ottimizzati) ===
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
%PYTHON_PATH% -c "import colorama, tqdm, fitz, psutil" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installazione delle librerie necessarie...
    %PYTHON_PATH% -m pip install colorama tqdm PyMuPDF psutil
    if %ERRORLEVEL% neq 0 (
        echo Errore nell'installazione delle librerie. Eseguire manualmente: pip install colorama tqdm PyMuPDF psutil
        exit /b 1
    )
)

REM Crea le directory necessarie
mkdir "D:\OVV_RAG\rag\output" 2>nul
mkdir "D:\OVV_RAG\rag\output\ingest_reports" 2>nul

echo Avvio elaborazione con parametri ottimizzati:
echo - Batch size: 1 (elaborazione sequenziale per risparmiare memoria)
echo - Limite file: 5 (test su un sottoinsieme di file)
echo - OCR: Disabilitato
echo - GPU: Abilitata (se disponibile)
echo - MAX_PREVIEW_CHUNKS: 1 (ridotto per risparmiare memoria)
echo.

REM Esegui lo script di test ottimizzato con parametri specifici
echo Esecuzione del test di ingestione ottimizzato...
%PYTHON_PATH% D:\OVV_RAG\rag\examples\full_ingest_test_light.py --batch-size 1 --limit 5

if %ERRORLEVEL% neq 0 (
    echo.
    echo Test fallito! Controlla gli errori sopra.
    exit /b 1
) else (
    echo.
    echo Test completato con successo!
)

echo.
echo I risultati dettagliati sono disponibili nella directory "output\ingest_reports".
echo.
echo Premi un tasto per continuare...
pause >nul




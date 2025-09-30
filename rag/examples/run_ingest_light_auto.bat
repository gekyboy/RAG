@echo off
REM Script per eseguire il test di ingestione ottimizzato per la memoria (avvio automatico)

echo === Test di Ingestione Ottimizzato per la Memoria (Avvio Automatico) ===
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

REM Parametri configurabili (predefiniti per elaborare tutti i file)
set BATCH_SIZE=2
set LIMIT=
set OCR=
set NO_GPU=

echo Avvio elaborazione con i seguenti parametri:
echo - Batch size: %BATCH_SIZE%
echo - Limite file: Nessuno (elaborazione completa)
echo - OCR: Disabilitato
echo - GPU: Abilitata (se disponibile)
echo.

REM Esegui lo script di test ottimizzato
echo Esecuzione del test di ingestione ottimizzato...
%PYTHON_PATH% D:\OVV_RAG\rag\examples\full_ingest_test_light.py --batch-size %BATCH_SIZE% %LIMIT% %OCR% %NO_GPU%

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






@echo off
REM Script per eseguire il test di ingestione ottimizzato per la memoria

echo === Test di Ingestione Ottimizzato per la Memoria ===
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

REM Parametri configurabili
set BATCH_SIZE=2
set LIMIT=
set OCR=
set NO_GPU=

REM Menu di configurazione
echo Configurazione:
echo.
echo 1. Elabora tutti i file (default)
echo 2. Limita a 5 file
echo 3. Limita a 10 file
echo 4. Abilita OCR
echo 5. Disabilita GPU
echo 6. Modifica dimensione batch (attuale: %BATCH_SIZE%)
echo.
echo 0. Avvia elaborazione
echo.

:menu
set /p CHOICE="Seleziona un'opzione (0-6): "

if "%CHOICE%"=="1" (
    set LIMIT=
    goto menu
)
if "%CHOICE%"=="2" (
    set LIMIT=--limit 5
    goto menu
)
if "%CHOICE%"=="3" (
    set LIMIT=--limit 10
    goto menu
)
if "%CHOICE%"=="4" (
    set OCR=--ocr
    goto menu
)
if "%CHOICE%"=="5" (
    set NO_GPU=--no-gpu
    goto menu
)
if "%CHOICE%"=="6" (
    set /p BATCH_SIZE="Inserisci dimensione batch (1-10): "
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
echo - Batch size: %BATCH_SIZE%
if defined LIMIT (
    echo - Limite file: %LIMIT%
) else (
    echo - Limite file: Nessuno
)
if defined OCR (
    echo - OCR: Abilitato
) else (
    echo - OCR: Disabilitato
)
if defined NO_GPU (
    echo - GPU: Disabilitata
) else (
    echo - GPU: Abilitata (se disponibile)
)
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






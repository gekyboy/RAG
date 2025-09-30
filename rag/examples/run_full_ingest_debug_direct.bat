@echo off
REM Script per eseguire il test di ingestione completa con debug avanzato (versione diretta)

echo === Test di Ingestione Completa con Debug Avanzato (Versione Diretta) ===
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
%PYTHON_PATH% -c "import colorama, tqdm, fitz" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installazione delle librerie necessarie...
    %PYTHON_PATH% -m pip install colorama tqdm PyMuPDF
    if %ERRORLEVEL% neq 0 (
        echo Errore nell'installazione delle librerie. Eseguire manualmente: pip install colorama tqdm PyMuPDF
        exit /b 1
    )
)

REM Crea le directory necessarie
mkdir "D:\OVV_RAG\rag\output" 2>nul
mkdir "D:\OVV_RAG\rag\output\ingest_reports" 2>nul

REM Esegui lo script di test con debug avanzato
echo Esecuzione del test di ingestione completa con debug avanzato (versione diretta)...
%PYTHON_PATH% D:\OVV_RAG\rag\examples\full_ingest_test_direct.py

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


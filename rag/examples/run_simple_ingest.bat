@echo off
REM Script per eseguire il test di ingestione semplificato

echo === Test di Ingestione Semplificato ===
echo.

REM Imposta il percorso Python
set PYTHON_PATH=python

REM Verifica che Python sia disponibile
%PYTHON_PATH% --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Errore: Python non trovato nel PATH.
    exit /b 1
)

REM Verifica che PyMuPDF sia installato
%PYTHON_PATH% -c "import fitz" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Errore: PyMuPDF (fitz) non trovato. Installalo con: pip install PyMuPDF
    exit /b 1
)

REM Crea le directory necessarie
mkdir "D:\OVV_RAG\rag\output" 2>nul
mkdir "D:\OVV_RAG\rag\output\ingest_reports" 2>nul

REM Esegui lo script di test
echo Esecuzione del test di ingestione semplificato...
%PYTHON_PATH% D:\OVV_RAG\rag\examples\simple_ingest_test.py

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


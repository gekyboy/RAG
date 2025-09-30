@echo off
REM Script per l'esecuzione automatica del processo RAG ottimizzato con supporto GPU
REM Esegue direttamente il processo RAG su tutti i file PDF senza input utente
REM Utilizza la GPU NVIDIA 1 per l'elaborazione

echo === Esecuzione Automatica del Processo RAG Ottimizzato (GPU) ===
echo.

REM Imposta il percorso Python
set PYTHON_PATH=python

REM Imposta la GPU NVIDIA 1
set CUDA_VISIBLE_DEVICES=1

echo Utilizzo GPU NVIDIA: %CUDA_VISIBLE_DEVICES%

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

echo Avvio elaborazione automatica con i seguenti parametri:
echo - Configurazione: configs/high.yaml
echo - Directory input: procedure sistema
echo - Directory output: output
echo - Directory temporanea: temp
echo - Fasi: ingest,chunk,enrich
echo - Limite file: Nessuno (elaborazione completa)
echo - Dimensione batch: 1 (elaborazione sequenziale)
echo - Ignora errori: Sì
echo - GPU: NVIDIA %CUDA_VISIBLE_DEVICES%
echo.

REM Esegui lo script direttamente con i parametri predefiniti
echo Esecuzione del processo RAG ottimizzato con GPU...

REM Esegui lo script Python direttamente con supporto GPU
%PYTHON_PATH% D:\OVV_RAG\rag\examples\full_ingest_test_direct.py --use-gpu

if %ERRORLEVEL% neq 0 (
    echo.
    echo Processo fallito! Controlla gli errori sopra.
    exit /b 1
) else (
    echo.
    echo Processo completato con successo!
)

echo.
echo I risultati dettagliati sono disponibili nella directory "output\ingest_reports".
echo.
echo Premi un tasto per continuare...
pause >nul




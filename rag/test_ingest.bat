@echo off
REM Script per testare la configurazione e l'ingestione con un sottoinsieme di dati

echo === Test di Configurazione e Ingestione ===
echo.

REM Imposta il percorso Python
set PYTHON_PATH=python

REM Verifica che Python sia disponibile
%PYTHON_PATH% --version >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Errore: Python non trovato nel PATH.
    exit /b 1
)

REM Esegui lo script di test
echo Esecuzione dei test di configurazione...
%PYTHON_PATH% rag\test_config.py

if %ERRORLEVEL% neq 0 (
    echo.
    echo Test falliti! Controlla gli errori sopra.
    exit /b 1
) else (
    echo.
    echo Test completati con successo!
)

echo.
echo Premi un tasto per continuare...
pause >nul




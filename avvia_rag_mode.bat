@echo off
setlocal
cd /d "%~dp0"
echo ================================
echo  Avvio RAG - Real Pipeline Mode
echo ================================

echo NOTE:
echo - Assicurati che i modelli e i dati del pipeline siano presenti in rag_local\
echo   (vedi rag_local\config.fast.yaml / config.quality.yaml e rag_local\Readme.md)
echo - Il server resta in bind su 127.0.0.1 e CORS su http://localhost:3000
echo - Avvio Ollama in una nuova finestra...

REM Avvia Ollama in una nuova finestra
start "Ollama Server" cmd /k "ollama serve"
timeout /t 5 /nobreak > nul
echo - Verifico modelli LLM e embedding in Ollama...

REM Verifica Ollama
curl -s -m 2 http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
  echo [ERRORE] Ollama non raggiungibile su http://localhost:11434
  echo Avvia Ollama prima di eseguire questo script.
  goto :end
)

REM Verifica modelli necessari
set LLM_MISSING=0
set EMBEDDING_MISSING=0

curl -s -m 2 http://localhost:11434/api/tags | findstr "llama3.1:8b-instruct" >nul
if errorlevel 1 set LLM_MISSING=1

curl -s -m 2 http://localhost:11434/api/tags | findstr "embeddinggemma" >nul
if errorlevel 1 set EMBEDDING_MISSING=1

if %LLM_MISSING%==1 (
  echo [AVVISO] Modello LLM llama3.1:8b-instruct-q4_K_M non trovato in Ollama
  echo          Eseguire: ollama pull llama3.1:8b-instruct-q4_K_M
)

if %EMBEDDING_MISSING%==1 (
  echo [AVVISO] Modello di embedding embeddinggemma:latest non trovato in Ollama
  echo          Eseguire: ollama pull embeddinggemma:latest
)

if %LLM_MISSING%==1 goto :end
if %EMBEDDING_MISSING%==1 goto :end

REM Verifica dati vettorizzati
if not exist "data\chroma_new\chroma.sqlite3" (
  echo [ERRORE] Database vettoriale non trovato in data\chroma_new
  echo Esegui prima avvia_indicizzazione.bat per creare il database.
  goto :end
)

echo [OK] Modelli e dati verificati. Avvio server...

REM Avvia Server (Real) in una nuova finestra
if not exist "temp_venv\Scripts\activate.bat" (
  echo [ERRORE] Virtualenv non trovato: temp_venv
  echo Crea e installa i requirements:
  echo   python -m venv temp_venv
  echo   .\temp_venv\Scripts\activate
  echo   pip install -r apps\server\requirements.txt
) else (
  start "RAG Server (Real)" cmd /k "call temp_venv\Scripts\activate.bat && set DEV_MODE_MOCKS=0 && set ENABLE_UPLOADS_PLACEHOLDER=1 && set ENABLE_LOCAL_TELEMETRY=0 && set CORS_ORIGINS=http://localhost:3000 && set DEBUG_SSE_LOG=1 && set PYTHONUNBUFFERED=1 && python -m uvicorn apps.server.main:app --host 127.0.0.1 --port 8000 --reload"
)

REM Avvia UI in una nuova finestra (porta 3000 di default)
start "RAG UI (Next.js)" cmd /k "set PATH=C:\Program Files\nodejs;%APPDATA%\npm;%PATH% && pushd ""%~dp0apps\ui"" && npm install && npm run dev"

echo.
echo Server: http://127.0.0.1:8000
echo UI:     http://localhost:3000
echo.
echo Se la porta 3000 e' occupata, esegui manualmente:
echo   cd apps\ui ^&^& npm run dev -- -p 3001
echo e prima di avviare il server imposta:
echo   set CORS_ORIGINS=http://localhost:3000,http://localhost:3001
echo.

:end
endlocal
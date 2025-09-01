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

REM Avvia Server (Real) in una nuova finestra
if not exist ".venv\Scripts\activate.bat" (
  echo [ERRORE] Virtualenv non trovato: .venv
  echo Crea e installa i requirements:
  echo   python -m venv .venv
  echo   .\.venv\Scripts\activate
  echo   pip install -r apps\server\requirements.txt
) else (
  start "RAG Server (Real)" cmd /k "call .venv\Scripts\activate.bat && set DEV_MODE_MOCKS=0 && set ENABLE_UPLOADS_PLACEHOLDER=1 && set ENABLE_LOCAL_TELEMETRY=0 && set CORS_ORIGINS=http://localhost:3000 && set DEBUG_SSE_LOG=1 && set PYTHONUNBUFFERED=1 && python -m uvicorn apps.server.main:app --host 127.0.0.1 --port 8000 --reload"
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
endlocal

@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================
echo   Avvio NUOVA INDICIZZAZIONE (Pipeline RAG)
echo ============================================
echo.

REM 0) Controllo virtualenv
if not exist ".venv\Scripts\activate.bat" (
  echo [ERRORE] Virtualenv non trovato: .venv
  echo Crea e installa i requirements:
  echo   python -m venv .venv
  echo   .\.venv\Scripts\activate
  echo   pip install -r requirements-full.txt
  exit /b 1
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
  echo [ERRORE] Attivazione virtualenv fallita.
  exit /b 1
)

echo Python:
python -V
echo.

REM 1) Verifica Ollama
echo [CHECK] Verifica Ollama e modelli richiesti...
curl -s -m 2 http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
  echo [ATTENZIONE] Ollama non raggiungibile su http://localhost:11434
  echo Avvia Ollama e assicurati di avere i modelli:
  echo  - bge-m3
  echo  - llama3.1:8b-instruct-q4_K_M
  echo Procedo comunque...
) else (
  echo [OK] Ollama raggiungibile.
)
echo.

REM 2) Allineamento config (usando configurazione personalizzata):
echo [INFO] Persistenza: data\chroma_new  ^|  Collection: docs_pc
echo [INFO] Usando config qualità personalizzata
echo.

IF EXIST "data\chroma_new" (
  echo [INFO] Rimozione database vettoriale esistente per re-indicizzazione...
  rmdir /s /q "data\chroma_new"
  echo [INFO] Database rimosso.
)
echo.

REM 3) Genera/Aggiorna corpus da PDF
echo [STEP] Estrazione corpus dai PDF (QUALITY)...
python rag_local\main.py --mode index --config quality
if errorlevel 1 (
  echo [ERRORE] Estrazione corpus fallita.
  goto :err
)
echo.

REM 4) Popola il Vector Store con metadati sanificati (Chroma 0.5.x safe)
echo [STEP] Popolamento store con metadati sanificati...
python scripts\bulk_upsert_sanitized.py
if errorlevel 1 (
  echo [ERRORE] Popolamento store fallito.
  goto :err
)
echo.

REM 5) Verifica count e collezioni
echo [STEP] Verifica conteggio documenti nello store...
python scripts\inspect_counts.py
if errorlevel 1 (
  echo [ERRORE] Verifica conteggio fallita.
  goto :err
)
echo.

REM 6) Smoke test recupero (QUALITY)
echo [STEP] Smoke test recupero (QUALITY)...
python -c "from rag_local.rag.config import load_config; from rag_local.rag.pipeline import RAGPipeline; cfg=load_config('quality'); pipe=RAGPipeline(cfg); res=pipe.retriever.search('rifiuti'); print('QUALITY hits:', len(res))"
if errorlevel 1 (
  echo [ERRORE] Smoke test recupero fallito.
  goto :err
)
echo.

echo ============================================
echo   COMPLETATO
echo   - Store popolato in: data\chroma_new (collection: docs_pc)
echo   - Per avviare il server:
echo       uvicorn apps.server.main:app --host 127.0.0.1 --port 8000
echo   - Per avviare la UI:
echo       cd apps\ui ^&^& npm run dev
echo ============================================
goto :eof

:err
echo.
echo [FALLITO] Nuova indicizzazione non completata. Vedi messaggi sopra.
exit /b 1

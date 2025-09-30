@echo off
echo =========================================
echo Ottimizzazione RAG OVV con ChromaDB
echo =========================================

set PYTHONPATH=.
set PYTHON_CMD=python

echo.
echo Verifica delle dipendenze...
%PYTHON_CMD% -c "import chromadb; print('ChromaDB OK')" || (
    echo ChromaDB non disponibile. Installa: pip install chromadb
    exit /b 1
)

echo.
echo Assicurati che Ollama sia in esecuzione con il modello bge-m3:latest
echo.
echo Premi un tasto per continuare...
pause > nul

echo.
echo === STEP 1: Ottimizzazione della vettorializzazione ===
%PYTHON_CMD% tools/optimize_vectorization.py --reindex --cache-embeddings

echo.
echo === STEP 2: Esecuzione delle domande di test con configurazione ottimizzata ===
mkdir Cursor\archivio\optimized 2>nul
%PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.high_chroma_optimized.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/optimized

echo.
echo =========================================
echo Ottimizzazione completata!
echo Le risposte sono state salvate in Cursor/archivio/optimized/
echo =========================================
pause

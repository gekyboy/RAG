@echo off
echo =========================================
echo RAG OVV - Risposte alle Domande di Test
echo =========================================

set PYTHONPATH=.
set PYTHON_CMD=python

echo.
echo Verifica delle dipendenze...
%PYTHON_CMD% -c "import chromadb; import faiss; import qdrant_client; print('Dipendenze OK')" || (
    echo Dipendenze mancanti. Installare chromadb, faiss-cpu e qdrant-client.
    exit /b 1
)

echo.
echo Assicurati che Ollama sia in esecuzione con i modelli necessari:
echo - llama3.1:8b-instruct-q4_K_M
echo - embeddinggemma:latest
echo.
echo Premi un tasto per continuare...
pause > nul

echo.
echo Seleziona l'operazione da eseguire:
echo 1. Vettorializza e poi esegui domande di test
echo 2. Solo esecuzione domande (vettorializzazione già fatta)
echo.

set /p OPERATION=Scelta [1-2]: 

if "%OPERATION%"=="1" (
    echo.
    echo Vettorializzazione con ChromaDB e EmbeddingGemma...
    %PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt/chroma_gemma --backend chroma --collection bench_gemma_chroma --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 50
    
    echo.
    echo Vettorializzazione completata!
)

echo.
echo Esecuzione delle domande di test con Llama3.1...
mkdir Cursor\archivio 2>nul
%PYTHON_CMD% tools/rag_qa_direct.py --config high_chroma_gemma --questions tests/qa_il_suite.json --output-dir Cursor/archivio

echo.
echo Esecuzione completata! Le risposte sono state salvate in Cursor/archivio/
echo.
pause

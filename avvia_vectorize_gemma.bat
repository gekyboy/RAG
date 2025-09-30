@echo off
echo =========================================
echo Vettorializzazione con EmbeddingGemma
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
echo Seleziona il tipo di database da utilizzare:
echo 1. ChromaDB (Alta qualità, buone prestazioni complessive)
echo 2. Qdrant (Bilanciato, filtri avanzati)
echo 3. FAISS-HNSW (Performance massima, basso uso risorse)
echo.

set /p DB_CHOICE=Scelta [1-3]: 

if "%DB_CHOICE%"=="1" (
    echo.
    echo Vettorializzazione con ChromaDB...
    %PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt/chroma_gemma --backend chroma --collection bench_gemma_chroma --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 50
) else if "%DB_CHOICE%"=="2" (
    echo.
    echo Vettorializzazione con Qdrant...
    %PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt --backend qdrant --collection bench_gemma_qdrant --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 50
) else if "%DB_CHOICE%"=="3" (
    echo.
    echo Vettorializzazione con FAISS-HNSW...
    %PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.fast.jsonl --output-dir bench_opt/faiss_gemma --backend faiss --collection bench_gemma_faiss_hnsw --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 40
) else (
    echo.
    echo Scelta non valida.
    exit /b 1
)

echo.
echo Vettorializzazione completata!
echo.
pause

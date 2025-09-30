@echo off
echo =========================================
echo Vettorializzazione per tutte le configurazioni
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

mkdir -p data\corpus > nul 2>&1

echo.
echo === 1/6 Vettorializzazione con HIGH (ChromaDB) ===
echo.
%PYTHON_CMD% tools/full_vectorization_new.py --backends chroma --corpus-jsonl data/corpus.smart.quality.jsonl --persist-dir bench_opt/high_chroma --recreate --cache-embeddings

echo.
echo === 2/6 Vettorializzazione con HIGH GEMMA (ChromaDB + EmbeddingGemma) ===
echo.
%PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt/high_chroma_gemma --backend chroma --collection bench_gemma_chroma --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 50

echo.
echo === 3/6 Vettorializzazione con MEDIUM (Qdrant) ===
echo.
%PYTHON_CMD% tools/full_vectorization_new.py --backends qdrant --corpus-jsonl data/corpus.smart.quality.jsonl --persist-dir bench_opt/medium_qdrant --recreate --cache-embeddings

echo.
echo === 4/6 Vettorializzazione con MEDIUM GEMMA (Qdrant + EmbeddingGemma) ===
echo.
%PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt/medium_qdrant --backend qdrant --collection bench_gemma_qdrant --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 50

echo.
echo === 5/6 Vettorializzazione con SMALL (FAISS-HNSW) ===
echo.
%PYTHON_CMD% tools/full_vectorization_new.py --backends faiss --corpus-jsonl data/corpus.smart.quality.jsonl --persist-dir bench_opt/small_faiss --recreate --cache-embeddings

echo.
echo === 6/6 Vettorializzazione con SMALL GEMMA (FAISS-HNSW + EmbeddingGemma) ===
echo.
%PYTHON_CMD% tools/full_vectorization_gemma.py --corpus data/corpus.smart.quality.jsonl --output-dir bench_opt/small_faiss_gemma --backend faiss --collection bench_gemma_faiss --cache bench_opt/embeddings_gemma.npy --hnsw-m 16 --hnsw-ef-construction 100 --hnsw-ef-search 40

echo.
echo =========================================
echo Vettorializzazione completata per tutte le configurazioni!
echo =========================================

echo.
echo Ora si possono eseguire le domande su ogni configurazione:
echo 1. HIGH (ChromaDB): rag_local/config.high_chroma.yaml
echo 2. HIGH Gemma (ChromaDB + EmbeddingGemma): rag_local/config.high_chroma_gemma.yaml
echo 3. MEDIUM (Qdrant): rag_local/config.medium_qdrant.yaml
echo 4. MEDIUM Gemma (Qdrant + EmbeddingGemma): rag_local/config.medium_qdrant_gemma.yaml
echo 5. SMALL (FAISS-HNSW): rag_local/config.small_faiss_hnsw.yaml
echo 6. SMALL Gemma (FAISS-HNSW + EmbeddingGemma): rag_local/config.small_faiss_hnsw_gemma.yaml
echo.

pause

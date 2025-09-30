@echo off
echo =========================================
echo Esecuzione domande su tutte le configurazioni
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

mkdir Cursor\archivio 2>nul

echo.
echo Seleziona la configurazione da utilizzare:
echo 1. HIGH (ChromaDB)
echo 2. HIGH Gemma (ChromaDB + EmbeddingGemma)
echo 3. MEDIUM (Qdrant)
echo 4. MEDIUM Gemma (Qdrant + EmbeddingGemma)
echo 5. SMALL (FAISS-HNSW)
echo 6. SMALL Gemma (FAISS-HNSW + EmbeddingGemma)
echo 7. TUTTE (esegui su tutte le configurazioni)
echo.

set /p CONFIG_CHOICE=Scelta [1-7]: 

if "%CONFIG_CHOICE%"=="1" (
    echo.
    echo Esecuzione domande con HIGH (ChromaDB)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.high_chroma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/high_chroma
) else if "%CONFIG_CHOICE%"=="2" (
    echo.
    echo Esecuzione domande con HIGH GEMMA (ChromaDB + EmbeddingGemma)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.high_chroma_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/high_chroma_gemma
) else if "%CONFIG_CHOICE%"=="3" (
    echo.
    echo Esecuzione domande con MEDIUM (Qdrant)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.medium_qdrant.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/medium_qdrant
) else if "%CONFIG_CHOICE%"=="4" (
    echo.
    echo Esecuzione domande con MEDIUM GEMMA (Qdrant + EmbeddingGemma)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.medium_qdrant_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/medium_qdrant_gemma
) else if "%CONFIG_CHOICE%"=="5" (
    echo.
    echo Esecuzione domande con SMALL (FAISS-HNSW)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.small_faiss_hnsw.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/small_faiss
) else if "%CONFIG_CHOICE%"=="6" (
    echo.
    echo Esecuzione domande con SMALL GEMMA (FAISS-HNSW + EmbeddingGemma)...
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.small_faiss_hnsw_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/small_faiss_gemma
) else if "%CONFIG_CHOICE%"=="7" (
    echo.
    echo Esecuzione domande con tutte le configurazioni...
    
    echo.
    echo === 1/6 Esecuzione domande con HIGH (ChromaDB) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.high_chroma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/high_chroma
    
    echo.
    echo === 2/6 Esecuzione domande con HIGH GEMMA (ChromaDB + EmbeddingGemma) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.high_chroma_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/high_chroma_gemma
    
    echo.
    echo === 3/6 Esecuzione domande con MEDIUM (Qdrant) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.medium_qdrant.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/medium_qdrant
    
    echo.
    echo === 4/6 Esecuzione domande con MEDIUM GEMMA (Qdrant + EmbeddingGemma) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.medium_qdrant_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/medium_qdrant_gemma
    
    echo.
    echo === 5/6 Esecuzione domande con SMALL (FAISS-HNSW) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.small_faiss_hnsw.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/small_faiss
    
    echo.
    echo === 6/6 Esecuzione domande con SMALL GEMMA (FAISS-HNSW + EmbeddingGemma) ===
    %PYTHON_CMD% tools/rag_qa_direct.py --config rag_local/config.small_faiss_hnsw_gemma.yaml --questions tests/qa_il_suite.json --output-dir Cursor/archivio/small_faiss_gemma
) else (
    echo.
    echo Scelta non valida.
    exit /b 1
)

echo.
echo Esecuzione completata! Le risposte sono state salvate in Cursor/archivio/
echo.
pause

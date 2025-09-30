@echo off
REM Script batch per eseguire i test di domande e risposte

echo ===== Test di Domande e Risposte sul Sistema RAG =====

REM Imposta le variabili
set CONFIG_DIR=configs
set TESTS_DIR=tests
set RESULTS_DIR=results\qa_tests

REM Crea la directory dei risultati se non esiste
if not exist %RESULTS_DIR% mkdir %RESULTS_DIR%

echo.
echo Seleziona la configurazione da testare:
echo 1. HIGH ChromaDB (bge-m3)
echo 2. HIGH ChromaDB (EmbeddingGemma)
echo 3. MEDIUM Qdrant (bge-m3)
echo 4. MEDIUM Qdrant (EmbeddingGemma)
echo 5. SMALL FAISS-HNSW (bge-m3)
echo 6. SMALL FAISS-HNSW (EmbeddingGemma)
echo.

set /p CONFIG_CHOICE="Inserisci il numero della configurazione (1-6): "

if "%CONFIG_CHOICE%"=="1" (
    set CONFIG_FILE=%CONFIG_DIR%\high_chroma.yaml
    set CONFIG_NAME=high_chroma
) else if "%CONFIG_CHOICE%"=="2" (
    set CONFIG_FILE=%CONFIG_DIR%\high_chroma_gemma.yaml
    set CONFIG_NAME=high_chroma_gemma
) else if "%CONFIG_CHOICE%"=="3" (
    set CONFIG_FILE=%CONFIG_DIR%\medium_qdrant.yaml
    set CONFIG_NAME=medium_qdrant
) else if "%CONFIG_CHOICE%"=="4" (
    set CONFIG_FILE=%CONFIG_DIR%\medium_qdrant_gemma.yaml
    set CONFIG_NAME=medium_qdrant_gemma
) else if "%CONFIG_CHOICE%"=="5" (
    set CONFIG_FILE=%CONFIG_DIR%\small_faiss_hnsw.yaml
    set CONFIG_NAME=small_faiss_hnsw
) else if "%CONFIG_CHOICE%"=="6" (
    set CONFIG_FILE=%CONFIG_DIR%\small_faiss_hnsw_gemma.yaml
    set CONFIG_NAME=small_faiss_hnsw_gemma
) else (
    echo Scelta non valida. Uscita.
    exit /b 1
)

echo.
echo Seleziona il set di domande:
echo 1. Suite di test standard (qa_test_suite.json)
echo 2. Suite di test IL (qa_il_suite.json)
echo 3. Altro file di test personalizzato
echo.

set /p QUESTIONS_CHOICE="Inserisci il numero del set di domande (1-3): "

if "%QUESTIONS_CHOICE%"=="1" (
    set QUESTIONS_FILE=%TESTS_DIR%\qa_test_suite.json
) else if "%QUESTIONS_CHOICE%"=="2" (
    set QUESTIONS_FILE=%TESTS_DIR%\qa_il_suite.json
) else if "%QUESTIONS_CHOICE%"=="3" (
    set /p QUESTIONS_FILE="Inserisci il percorso del file di domande: "
) else (
    echo Scelta non valida. Uscita.
    exit /b 1
)

echo.
echo Seleziona la modalità di output:
echo 1. Standard (solo risultati principali)
echo 2. Verbose (risultati dettagliati)
echo.

set /p VERBOSE_CHOICE="Inserisci il numero della modalità di output (1-2): "

if "%VERBOSE_CHOICE%"=="1" (
    set VERBOSE=
) else if "%VERBOSE_CHOICE%"=="2" (
    set VERBOSE=--verbose
) else (
    echo Scelta non valida. Uscita.
    exit /b 1
)

echo.
echo Esecuzione dei test con:
echo - Configurazione: %CONFIG_FILE%
echo - Domande: %QUESTIONS_FILE%
echo - Output: %RESULTS_DIR%\%CONFIG_NAME%
echo.

REM Esegui lo script Python
python scripts\test_qa.py --config %CONFIG_FILE% --questions %QUESTIONS_FILE% --output-dir %RESULTS_DIR%\%CONFIG_NAME% %VERBOSE%

echo.
echo Test completati. I risultati sono disponibili in %RESULTS_DIR%\%CONFIG_NAME%
echo.

pause

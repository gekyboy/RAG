@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo  Ottimizzazione Avanzata Sistema RAG OVV
echo ========================================================
echo.

REM Verifica che Ollama sia in esecuzione
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% neq 0 (
    echo [ERRORE] Ollama non sembra essere in esecuzione.
    echo Avvia Ollama prima di procedere.
    exit /b 1
)

REM Verifica che i modelli necessari siano disponibili
echo Verifica disponibilità modelli Ollama...
curl -s http://localhost:11434/api/tags | findstr "llama3:8b" > nul
if %errorlevel% neq 0 (
    echo [AVVISO] Il modello llama3:8b non è disponibile.
    echo Vuoi scaricarlo ora? (S/N)
    set /p download_model=
    if /i "!download_model!"=="S" (
        echo Scaricamento di llama3:8b in corso...
        curl -s -X POST http://localhost:11434/api/pull -d "{\"name\":\"llama3:8b\"}" > nul
    ) else (
        echo Operazione annullata.
        exit /b 1
    )
)

REM Menu principale
:menu
cls
echo ========================================================
echo  Ottimizzazione Avanzata Sistema RAG OVV
echo ========================================================
echo.
echo Seleziona un'operazione:
echo.
echo 1. Estrai entità dai documenti (NER)
echo 2. Esegui chunking semantico
echo 3. Costruisci knowledge graph
echo 4. Arricchisci metadati
echo 5. Esegui pipeline RAG avanzata completa
echo 6. Esci
echo.
set /p choice=Scelta: 

if "%choice%"=="1" goto ner
if "%choice%"=="2" goto chunking
if "%choice%"=="3" goto graph
if "%choice%"=="4" goto metadata
if "%choice%"=="5" goto pipeline
if "%choice%"=="6" goto end

echo Scelta non valida.
timeout /t 2 > nul
goto menu

:ner
cls
echo ========================================================
echo  Estrazione Entità (NER)
echo ========================================================
echo.
echo Seleziona la directory di input:
echo 1. data/pdfs
echo 2. Specifica un'altra directory
echo.
set /p input_choice=Scelta: 

if "%input_choice%"=="1" (
    set input_dir=data/pdfs
) else (
    set /p input_dir=Directory di input: 
)

echo.
set /p output_file=File di output (JSON): 

echo.
echo Esecuzione estrazione entità in corso...
python tools/ner_extraction.py --input "%input_dir%" --output "%output_file%" --model llama3:8b

echo.
echo Operazione completata.
pause
goto menu

:chunking
cls
echo ========================================================
echo  Chunking Semantico
echo ========================================================
echo.
echo Seleziona la directory di input:
echo 1. data/pdfs
echo 2. Specifica un'altra directory
echo.
set /p input_choice=Scelta: 

if "%input_choice%"=="1" (
    set input_dir=data/pdfs
) else (
    set /p input_dir=Directory di input: 
)

echo.
set /p output_file=File di output (JSON): 
echo.
set /p chunk_size=Dimensione chunk (default: 800): 
if "%chunk_size%"=="" set chunk_size=800

echo.
echo Esecuzione chunking semantico in corso...
python tools/semantic_chunking.py --input "%input_dir%" --output "%output_file%" --model llama3:8b --chunk-size %chunk_size%

echo.
echo Operazione completata.
pause
goto menu

:graph
cls
echo ========================================================
echo  Costruzione Knowledge Graph
echo ========================================================
echo.
echo Seleziona la directory di input:
echo 1. data/pdfs
echo 2. Specifica un'altra directory
echo.
set /p input_choice=Scelta: 

if "%input_choice%"=="1" (
    set input_dir=data/pdfs
) else (
    set /p input_dir=Directory di input: 
)

echo.
set /p output_file=File di output (JSON): 
echo.
set /p visualize=Visualizzare il grafo? (S/N): 
if /i "%visualize%"=="S" (
    set /p image_file=File immagine (PNG): 
    set visualize_param=--visualize --image "%image_file%"
) else (
    set visualize_param=
)

echo.
echo Costruzione knowledge graph in corso...
python tools/document_graph.py --input "%input_dir%" --output "%output_file%" %visualize_param%

echo.
echo Operazione completata.
pause
goto menu

:metadata
cls
echo ========================================================
echo  Arricchimento Metadati
echo ========================================================
echo.
echo Seleziona il tipo di input:
echo 1. Directory di documenti
echo 2. File corpus JSONL
echo.
set /p input_type=Scelta: 

if "%input_type%"=="1" (
    echo.
    echo Seleziona la directory di input:
    echo 1. data/pdfs
    echo 2. Specifica un'altra directory
    echo.
    set /p input_choice=Scelta: 
    
    if "%input_choice%"=="1" (
        set input_path=data/pdfs
    ) else (
        set /p input_path=Directory di input: 
    )
    
    echo.
    set /p output_file=File di output (JSON): 
    echo.
    echo Arricchimento metadati in corso...
    python tools/metadata_enricher.py --input "%input_path%" --output "%output_file%" --model llama3:8b
) else (
    echo.
    set /p input_file=File corpus JSONL di input: 
    echo.
    set /p output_file=File corpus JSONL di output: 
    echo.
    echo Arricchimento metadati corpus in corso...
    python tools/metadata_enricher.py --input "%input_file%" --output "%output_file%" --model llama3:8b --jsonl
)

echo.
echo Operazione completata.
pause
goto menu

:pipeline
cls
echo ========================================================
echo  Pipeline RAG Avanzata Completa
echo ========================================================
echo.
echo Questa operazione eseguirà l'intera pipeline:
echo 1. Elaborazione PDF
echo 2. Estrazione entità
echo 3. Chunking semantico
echo 4. Costruzione knowledge graph
echo 5. Arricchimento metadati
echo 6. Creazione vector store
echo 7. Test di valutazione
echo.
echo Vuoi procedere? (S/N)
set /p confirm=

if /i not "%confirm%"=="S" goto menu

echo.
echo Seleziona la directory dei PDF:
echo 1. data/pdfs
echo 2. Specifica un'altra directory
echo.
set /p input_choice=Scelta: 

if "%input_choice%"=="1" (
    set pdf_dir=data/pdfs
) else (
    set /p pdf_dir=Directory PDF: 
)

echo.
set /p output_dir=Directory di output (default: data/enhanced): 
if "%output_dir%"=="" set output_dir=data/enhanced

echo.
set /p config_file=File configurazione RAG (default: rag_local/config.high_chroma_optimized.yaml): 
if "%config_file%"=="" set config_file=rag_local/config.high_chroma_optimized.yaml

echo.
set /p collection_name=Nome collection (default: enhanced_rag): 
if "%collection_name%"=="" set collection_name=enhanced_rag

echo.
set /p test_file=File test (opzionale): 
if not "%test_file%"=="" (
    set /p results_file=File risultati test (default: %output_dir%/test_results.json): 
    if "%results_file%"=="" set results_file=%output_dir%/test_results.json
    set test_params=--test-file "%test_file%" --results-file "%results_file%"
) else (
    set test_params=
)

echo.
set /p use_ocr=Usare OCR? (S/N, default: N): 
if /i "%use_ocr%"=="S" (
    set ocr_param=--use-ocr
) else (
    set ocr_param=
)

echo.
echo Esecuzione pipeline RAG avanzata in corso...
python tools/enhanced_rag_pipeline.py --pdf-dir "%pdf_dir%" --output-dir "%output_dir%" --rag-config "%config_file%" --collection-name "%collection_name%" --model llama3:8b %test_params% %ocr_param%

echo.
echo Operazione completata.
pause
goto menu

:end
echo.
echo Grazie per aver utilizzato lo strumento di ottimizzazione RAG avanzato.
echo.
endlocal
exit /b 0

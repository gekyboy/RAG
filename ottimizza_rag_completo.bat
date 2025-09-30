@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo  Pipeline RAG Completa con Ottimizzazioni Avanzate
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
echo  Pipeline RAG Completa con Ottimizzazioni Avanzate
echo ========================================================
echo.
echo Seleziona un'operazione:
echo.
echo 1. Estrazione avanzata di entità (NER)
echo 2. Chunking ibrido
echo 3. Costruzione knowledge graph
echo 4. Arricchimento avanzato dei metadati
echo 5. Validazione e miglioramento delle risposte
echo 6. Esegui pipeline RAG completa
echo 7. Esci
echo.
set /p choice=Scelta: 

if "%choice%"=="1" goto ner
if "%choice%"=="2" goto chunking
if "%choice%"=="3" goto graph
if "%choice%"=="4" goto metadata
if "%choice%"=="5" goto validation
if "%choice%"=="6" goto pipeline
if "%choice%"=="7" goto end

echo Scelta non valida.
timeout /t 2 > nul
goto menu

:ner
cls
echo ========================================================
echo  Estrazione Avanzata di Entità (NER)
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
echo Esecuzione estrazione avanzata di entità in corso...
python tools/enhanced_ner.py --input "%input_dir%" --output "%output_file%" --model llama3:8b

echo.
echo Operazione completata.
pause
goto menu

:chunking
cls
echo ========================================================
echo  Chunking Ibrido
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
set /p overlap=Sovrapposizione (default: 200): 
if "%overlap%"=="" set overlap=200

echo.
echo Esecuzione chunking ibrido in corso...
python tools/hybrid_chunking.py --input "%input_dir%" --output "%output_file%" --model llama3:8b --chunk-size %chunk_size% --overlap %overlap%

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
echo  Arricchimento Avanzato dei Metadati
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
    echo Arricchimento avanzato dei metadati in corso...
    python tools/enhanced_metadata.py --input "%input_path%" --output "%output_file%" --model llama3:8b
) else (
    echo.
    set /p input_file=File corpus JSONL di input: 
    echo.
    set /p output_file=File corpus JSONL di output: 
    echo.
    echo Arricchimento avanzato dei metadati corpus in corso...
    python tools/enhanced_metadata.py --input "%input_file%" --output "%output_file%" --model llama3:8b --jsonl
)

echo.
echo Operazione completata.
pause
goto menu

:validation
cls
echo ========================================================
echo  Validazione e Miglioramento delle Risposte
echo ========================================================
echo.
echo Seleziona il tipo di input:
echo 1. Directory di risposte
echo 2. File risposta singolo
echo.
set /p input_type=Scelta: 

if "%input_type%"=="1" (
    echo.
    set /p input_dir=Directory di input: 
    echo.
    set /p output_dir=Directory di output: 
    echo.
    echo Validazione e miglioramento delle risposte in corso...
    python tools/response_validator.py --input "%input_dir%" --output "%output_dir%" --model llama3:8b
) else (
    echo.
    set /p input_file=File risposta di input: 
    echo.
    set /p output_file=File risposta di output: 
    echo.
    set /p question=Domanda: 
    echo.
    echo Inserisci i termini che devono essere inclusi nella risposta (separati da spazi):
    set /p must_include=
    echo.
    echo Validazione e miglioramento della risposta in corso...
    python tools/response_validator.py --input "%input_file%" --output "%output_file%" --model llama3:8b --question "%question%" --must-include %must_include%
)

echo.
echo Operazione completata.
pause
goto menu

:pipeline
cls
echo ========================================================
echo  Pipeline RAG Completa
echo ========================================================
echo.
echo Questa operazione eseguirà l'intera pipeline:
echo 1. Estrazione avanzata di entità
echo 2. Chunking ibrido
echo 3. Costruzione knowledge graph
echo 4. Arricchimento avanzato dei metadati
echo 5. Creazione vector store ottimizzato
echo 6. Esecuzione delle domande di test
echo 7. Validazione e miglioramento delle risposte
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
set /p output_dir=Directory di output (default: data/enhanced_complete): 
if "%output_dir%"=="" set output_dir=data/enhanced_complete

echo.
set /p config_file=File configurazione RAG (default: rag_local/config.high_chroma_optimized.yaml): 
if "%config_file%"=="" set config_file=rag_local/config.high_chroma_optimized.yaml

echo.
set /p collection_name=Nome collection (default: enhanced_complete): 
if "%collection_name%"=="" set collection_name=enhanced_complete

echo.
set /p test_file=File test (default: tests/qa_il_suite.json): 
if "%test_file%"=="" set test_file=tests/qa_il_suite.json

echo.
set /p results_dir=Directory risultati (default: results_enhanced): 
if "%results_dir%"=="" set results_dir=results_enhanced

echo.
mkdir "%output_dir%" 2>nul
mkdir "%results_dir%" 2>nul

echo.
echo 1. Estrazione avanzata di entità in corso...
python tools/enhanced_ner.py --input "%pdf_dir%" --output "%output_dir%/entities.json" --model llama3:8b

echo.
echo 2. Chunking ibrido in corso...
python tools/hybrid_chunking.py --input "%pdf_dir%" --output "%output_dir%/chunks.json" --model llama3:8b --chunk-size 800 --overlap 200

echo.
echo 3. Costruzione knowledge graph in corso...
python tools/document_graph.py --input "%pdf_dir%" --output "%output_dir%/document_graph.json"

echo.
echo 4. Preparazione corpus JSONL...
python tools/rag_local/rag/pdf_ingest.py --pdf-dir "%pdf_dir%" --output "%output_dir%/corpus.jsonl" --chunk-size 800 --chunk-overlap 200

echo.
echo 5. Arricchimento avanzato dei metadati in corso...
python tools/enhanced_metadata.py --input "%output_dir%/corpus.jsonl" --output "%output_dir%/corpus_enriched.jsonl" --model llama3:8b --jsonl

echo.
echo 6. Creazione vector store ottimizzato in corso...
python tools/full_vectorization_new.py --corpus-jsonl "%output_dir%/corpus_enriched.jsonl" --persist-dir "%output_dir%/vector_store" --config "%config_file%" --collection-name "%collection_name%" --recreate

echo.
echo 7. Esecuzione delle domande di test in corso...
python tools/rag_qa_direct.py --config "%config_file%" --questions "%test_file%" --output-dir "%results_dir%"

echo.
echo 8. Validazione e miglioramento delle risposte in corso...
python tools/response_validator.py --input "%results_dir%" --output "%results_dir%_validated" --model llama3:8b

echo.
echo Pipeline RAG completa eseguita con successo!
echo Risultati salvati in %results_dir% e %results_dir%_validated
echo.
pause
goto menu

:end
echo.
echo Grazie per aver utilizzato la Pipeline RAG Completa con Ottimizzazioni Avanzate.
echo.
endlocal
exit /b 0

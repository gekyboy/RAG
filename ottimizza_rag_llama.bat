@echo off
setlocal enabledelayedexpansion

echo ========================================================
echo  Pipeline RAG Ottimizzata con Llama3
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
        ollama pull llama3:8b
    ) else (
        echo Operazione annullata.
        exit /b 1
    )
)

REM Menu principale
:menu
cls
echo ========================================================
echo  Pipeline RAG Ottimizzata con Llama3
echo ========================================================
echo.
echo Seleziona un'operazione:
echo.
echo 1. Testa una singola domanda
echo 2. Testa tutte le domande dal file di test
echo 3. Ottimizza i parametri di retrieval
echo 4. Verifica disponibilità di LLaMAntino
echo 5. Esci
echo.
set /p choice=Scelta: 

if "%choice%"=="1" goto single_question
if "%choice%"=="2" goto test_all
if "%choice%"=="3" goto optimize_params
if "%choice%"=="4" goto check_llamantino
if "%choice%"=="5" goto end

echo Scelta non valida.
timeout /t 2 > nul
goto menu

:single_question
cls
echo ========================================================
echo  Test Singola Domanda
echo ========================================================
echo.
set /p question=Domanda: 
echo.
set /p corpus=File corpus (default: data/corpus.enriched.jsonl): 
if "%corpus%"=="" set corpus=data/corpus.enriched.jsonl
echo.
set /p output_dir=Directory output (default: results_llama): 
if "%output_dir%"=="" set output_dir=results_llama

echo.
echo Esecuzione test in corso...
python run_rag_optimized.py --documents "%corpus%" --question "%question%" --model llama3:8b --output-dir "%output_dir%"

echo.
echo Operazione completata.
pause
goto menu

:test_all
cls
echo ========================================================
echo  Test Tutte le Domande
echo ========================================================
echo.
set /p questions_file=File domande (default: tests/qa_il_suite.json): 
if "%questions_file%"=="" set questions_file=tests/qa_il_suite.json
echo.
set /p corpus=File corpus (default: data/corpus.enriched.jsonl): 
if "%corpus%"=="" set corpus=data/corpus.enriched.jsonl
echo.
set /p output_dir=Directory output (default: results_llama): 
if "%output_dir%"=="" set output_dir=results_llama

echo.
echo Esecuzione test in corso...
python run_rag_optimized.py --documents "%corpus%" --questions-file "%questions_file%" --model llama3:8b --output-dir "%output_dir%"

echo.
echo Operazione completata.
pause
goto menu

:optimize_params
cls
echo ========================================================
echo  Ottimizzazione Parametri Retrieval
echo ========================================================
echo.
set /p questions_file=File domande (default: tests/qa_il_suite.json): 
if "%questions_file%"=="" set questions_file=tests/qa_il_suite.json
echo.
set /p corpus=File corpus (default: data/corpus.enriched.jsonl): 
if "%corpus%"=="" set corpus=data/corpus.enriched.jsonl
echo.
set /p output_dir=Directory output (default: results_optimized): 
if "%output_dir%"=="" set output_dir=results_optimized
echo.

echo Configurazione pesi retriever:
echo.
set /p tfidf_weight=Peso TF-IDF (default: 0.3): 
if "%tfidf_weight%"=="" set tfidf_weight=0.3
echo.
set /p bm25_weight=Peso BM25 (default: 0.3): 
if "%bm25_weight%"=="" set bm25_weight=0.3
echo.
set /p embedding_weight=Peso Embedding (default: 0.4): 
if "%embedding_weight%"=="" set embedding_weight=0.4
echo.
set /p top_k=Numero documenti da recuperare (default: 5): 
if "%top_k%"=="" set top_k=5

echo.
echo Esecuzione test con parametri ottimizzati in corso...
python run_rag_optimized.py --documents "%corpus%" --questions-file "%questions_file%" --model llama3:8b --output-dir "%output_dir%" --tfidf-weight %tfidf_weight% --bm25-weight %bm25_weight% --embedding-weight %embedding_weight% --top-k %top_k%

echo.
echo Operazione completata.
pause
goto menu

:check_llamantino
cls
echo ========================================================
echo  Verifica Disponibilità LLaMAntino
echo ========================================================
echo.
echo Ricerca di LLaMAntino in corso...
curl -s https://huggingface.co/api/models/swap-uniba/LLaMAntino-7B-Instruct > nul 2>&1
if %errorlevel% equ 0 (
    echo.
    echo LLaMAntino è disponibile su Hugging Face!
    echo.
    echo Modello: swap-uniba/LLaMAntino-7B-Instruct
    echo URL: https://huggingface.co/swap-uniba/LLaMAntino-7B-Instruct
    echo.
    echo Per utilizzarlo con Ollama, è necessario convertirlo in formato GGUF.
    echo.
    echo Vuoi visualizzare le istruzioni per la conversione? (S/N)
    set /p show_instructions=
    if /i "!show_instructions!"=="S" (
        echo.
        echo Istruzioni per la conversione di LLaMAntino in formato GGUF:
        echo 1. Clona il repository: git clone https://huggingface.co/swap-uniba/LLaMAntino-7B-Instruct
        echo 2. Installa llama.cpp: git clone https://github.com/ggerganov/llama.cpp
        echo 3. Compila llama.cpp: cd llama.cpp ^&^& make
        echo 4. Converti il modello: python convert.py --outfile llamantino.gguf --outtype f16 ../LLaMAntino-7B-Instruct
        echo 5. Crea un modello Ollama: ollama create llamantino -f Modelfile
        echo.
        echo Contenuto del Modelfile:
        echo FROM llamantino.gguf
        echo PARAMETER temperature 0.7
        echo PARAMETER top_p 0.9
        echo PARAMETER stop "USER:"
        echo PARAMETER stop "ASSISTANT:"
        echo TEMPLATE """{{- if .System }}SYSTEM: {{.System}}{{end}}
        echo USER: {{.Prompt}}
        echo ASSISTANT: """
    )
) else (
    echo.
    echo LLaMAntino non è disponibile o si è verificato un errore nella verifica.
    echo.
    echo Alternativa: puoi utilizzare il modello Llama3:8b che è già disponibile.
)

echo.
pause
goto menu

:end
echo.
echo Grazie per aver utilizzato la Pipeline RAG Ottimizzata con Llama3.
echo.
endlocal
exit /b 0

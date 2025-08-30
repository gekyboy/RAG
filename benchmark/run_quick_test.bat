@echo off
REM Script aggiornato per il sistema completo di benchmark RAG
REM Include tutte le opzioni disponibili e risultati reali

echo.
echo ███████╗██╗███████╗████████╗███████╗███╗   ███╗ █████╗     ██████╗ ███████╗███╗   ██╗ ██████╗██╗  ██╗
echo ██╔════╝██║██╔════╝╚══██╔══╝██╔════╝████╗ ████║██╔══██╗    ██╔══██╗██╔════╝████╗  ██║██╔════╝██║  ██║
echo ███████╗██║███████╗   ██║   █████╗  ██╔████╔██║███████║    ██████╔╝█████╗  ██╔██╗ ██║██║     ███████║
echo ╚════██║██║╚════██║   ██║   ██╔══╝  ██║╚██╔╝██║██╔══██║    ██╔══██╗██╔══╝  ██║╚██╗██║██║     ██╔══██║
echo ███████║███████║███████╗   ██║   ███████╗██║ ╚═╝ ██║██║ ╚═╝    ██║  ██║███████╗██║ ╚████║╚██████╗██║  ██║
echo ╚══════╝╚══════╝╚══════╝   ╚═╝   ╚══════╝╚═╝     ╚═╝╚═╝        ╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝ ╚═════╝╚═╝  ╚═╝
echo.
echo ================================= SISTEMA BENCHMARK RAG =================================
echo.

REM Verifica se siamo nella directory corretta
if not exist "scripts" (
    echo ❌ Directory scripts non trovata!
    echo Esegui questo script dalla directory benchmark/
    pause
    exit /b 1
)

cd scripts

echo 🔧 TEST DEL SISTEMA...
echo ──────────────────────
python test_benchmark.py
if %errorlevel% neq 0 (
    echo ❌ Test fallito! Verifica i requisiti del sistema.
    echo.
    echo 🔍 Possibili problemi:
    echo    - Python non installato o non nel PATH
    echo    - Librerie RAG mancanti
    echo    - File di configurazione non trovati
    echo.
    pause
    exit /b 1
)

echo.
echo ✅ SISTEMA FUNZIONANTE!
echo ───────────────────────
echo.

echo 📊 OPZIONI DISPONIBILI:
echo ──────────────────────
echo.
echo [1] 🏆 BENCHMARK COMPLETO (Raccomandato)
echo     └── Testa tutte le 5 configurazioni con statistiche complete
echo     └── Tempo stimato: ~40 minuti
echo     └── Comando: python benchmark_auto.py
echo.
echo [2] ⚡ BENCHMARK RAPIDO
echo     └── Testa 2 configurazioni principali
echo     └── Tempo stimato: ~15 minuti
echo     └── Comando: python quick_benchmark.py
echo.
echo [3] 🎮 BENCHMARK INTERATTIVO
echo     └── Controllo completo su configurazioni e parametri
echo     └── Tempo definito dall'utente
echo     └── Comando: python benchmark_complete.py
echo.
echo [4] 📊 ANALISI RISULTATI ESISTENTI
echo     └── Analizza risultati benchmark precedenti
echo     └── Tempo: ~10 secondi
echo     └── Comando: python analyze_results.py ../results/benchmark_results_20250830_140801.json
echo.

echo 🏆 RISULTATI PRECEDENTI (Benchmark completato):
echo ──────────────────────────────────────────────
echo.
echo 🥇 fast_no_rerank: 0.472 ⭐ VINCITORE
echo    └── Velocità: 9.8s | Qualità: 42.0%
echo.
echo 🥈 quality_full: 0.212
echo    └── Velocità: 20.6s | Qualità: 42.5%
echo.
echo 💡 Il reranker NON migliora significativamente la qualità
echo    ma rallenta 2x il sistema per documenti aziendali!
echo.

echo 🔍 SCELTA OPERAZIONE:
echo ────────────────────
echo.
echo Premi un tasto per scegliere:
echo [1] Benchmark completo automatico
echo [2] Benchmark rapido
echo [3] Benchmark interattivo
echo [4] Analisi risultati esistenti
echo [Q] Esci
echo.

choice /c 1234Q /n /m "Seleziona opzione (1-4,Q): "
if %errorlevel% equ 1 goto benchmark_completo
if %errorlevel% equ 2 goto benchmark_rapido
if %errorlevel% equ 3 goto benchmark_interattivo
if %errorlevel% equ 4 goto analisi_risultati
if %errorlevel% equ 5 goto quit

:benchmark_completo
echo.
echo 🚀 AVVIO BENCHMARK COMPLETO AUTOMATICO...
echo ──────────────────────────────────────────
echo Questo testerà tutte le 5 configurazioni con 10 domande ciascuna
echo Tempo stimato: ~40 minuti
echo.
python benchmark_auto.py
goto fine

:benchmark_rapido
echo.
echo ⚡ AVVIO BENCHMARK RAPIDO...
echo ────────────────────────────
echo Questo testerà 2 configurazioni con 10 domande ciascuna
echo Tempo stimato: ~15 minuti
echo.
python quick_benchmark.py
goto fine

:benchmark_interattivo
echo.
echo 🎮 AVVIO BENCHMARK INTERATTIVO...
echo ─────────────────────────────────
echo Segui le istruzioni a schermo per configurare il benchmark
echo.
python benchmark_complete.py
goto fine

:analisi_risultati
echo.
echo 📊 ANALISI RISULTATI ESISTENTI...
echo ────────────────────────────────
if exist "../results/benchmark_results_20250830_140801.json" (
    python analyze_results.py ../results/benchmark_results_20250830_140801.json
) else (
    echo ❌ File risultati non trovato!
    echo Esegui prima un benchmark per generare risultati.
)
goto fine

:quit
echo.
echo 👋 Arrivederci!
goto fine

:fine
echo.
echo 🎯 OPERAZIONE COMPLETATA
echo ────────────────────────
echo.
echo 📁 Risultati salvati in: benchmark/results/
echo 📄 Report finale: report_finale_ovv.txt
echo 📊 Grafico: grafico_risultati.txt
echo 📋 Dati grezzi: benchmark_results_*.json
echo.
echo 💡 Per analizzare i risultati:
echo    python scripts/analyze_results.py results/benchmark_results_*.json
echo.
pause

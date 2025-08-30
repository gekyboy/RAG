@echo off
REM Script batch per eseguire un test rapido del sistema di benchmark RAG
REM Utile per verificare velocemente il funzionamento

echo 🚀 TEST RAPIDO SISTEMA BENCHMARK RAG
echo ======================================
echo.

cd scripts

echo 🔧 Eseguendo test del sistema...
python test_benchmark.py
if %errorlevel% neq 0 (
    echo ❌ Test fallito! Verifica i requisiti.
    pause
    exit /b 1
)

echo.
echo ✅ Sistema funzionante!
echo.
echo 🔍 Eseguendo esempio di benchmark rapido...
echo (Questo testerà solo 2 domande con 2 configurazioni)
echo.

REM Nota: Questo comando è commentato perché richiede Ollama attivo
REM Per abilitarlo, rimuovi REM dalla riga seguente:
REM python benchmark_runner.py --configs fast_test quality_test --speed-runs 1

echo 💡 Per eseguire il benchmark completo:
echo    python scripts/benchmark_runner.py
echo.
echo 💡 Per test rapido (2 domande):
echo    python scripts/benchmark_runner.py --configs fast_no_rerank quality_full --speed-runs 1
echo.
echo 💡 Per analizzare risultati:
echo    python scripts/analyze_results.py results/benchmark_results.json
echo.

pause

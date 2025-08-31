@echo off
setlocal enabledelayedexpansion

REM Esegue gli smoke test di base (chat streaming QUALITY/FAST + test diretto)
REM Nota: Tutti i percorsi sono relativi alla root del repository.

REM Porta la working dir alla root del repo (la cartella superiore a questa .bat)
pushd "%~dp0\.."

echo.
echo ================== SMOKE TEST RAG (QUALITY/FAST + DIRECT) ==================
echo.

REM Verifica Python disponibile
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python non trovato nel PATH.
    popd
    exit /b 1
)

echo [1/3] 🔄 Chat streaming (QUALITY - default) ...
python benchmark/scripts/smoke_chat.py
if %errorlevel% neq 0 (
    echo ❌ Smoke chat QUALITY fallito.
    popd
    exit /b 1
)

echo.
echo [2/3] ⚡ Chat streaming (FAST) ...
python benchmark/scripts/smoke_chat.py --config fast
if %errorlevel% neq 0 (
    echo ❌ Smoke chat FAST fallito.
    popd
    exit /b 1
)

echo.
echo [3/3] 📌 Test diretto non-interattivo (QUALITY) ...
python benchmark/scripts/direct_test.py
if %errorlevel% neq 0 (
    echo ❌ Direct test QUALITY fallito.
    popd
    exit /b 1
)

echo.
echo ✅ Tutti gli smoke test sono passati.
echo ============================================================================
echo.

popd
exit /b 0

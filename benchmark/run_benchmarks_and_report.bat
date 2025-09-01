@echo off
setlocal

rem Navigate to repository root (parent of this script's directory)
pushd "%~dp0\.."

rem Activate virtual environment
call .venv\Scripts\activate.bat >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Could not activate .venv. Make sure dependencies are installed.
  popd
  exit /b 1
)

set "RESULTS_DIR=benchmark\results"
if not exist "%RESULTS_DIR%" mkdir "%RESULTS_DIR%"

echo [1/6] Indexing (FAST)...
python rag_local\main.py --mode index --config fast
if errorlevel 1 goto :fail

echo [2/6] Indexing (QUALITY)...
python rag_local\main.py --mode index --config quality
if errorlevel 1 goto :fail

echo [3/6] Creating baselines if missing...
if not exist "%RESULTS_DIR%\baseline_fast.json" (
  echo    -> baseline_fast.json missing: running FAST baseline...
  python benchmark\scripts\benchmark_runner.py --configs fast_no_rerank --speed-runs 3 --output baseline_fast.json
  if errorlevel 1 goto :fail
) else (
  echo    -> baseline_fast.json exists: skipping baseline FAST
)
if not exist "%RESULTS_DIR%\baseline_quality.json" (
  echo    -> baseline_quality.json missing: running QUALITY baseline...
  python benchmark\scripts\benchmark_runner.py --configs quality_full --speed-runs 3 --output baseline_quality.json
  if errorlevel 1 goto :fail
) else (
  echo    -> baseline_quality.json exists: skipping baseline QUALITY
)

echo [4/6] Running post benchmarks (FAST, QUALITY)...
python benchmark\scripts\benchmark_runner.py --configs fast_no_rerank --speed-runs 3 --output post_fast.json
if errorlevel 1 goto :fail
python benchmark\scripts\benchmark_runner.py --configs quality_full --speed-runs 3 --output post_quality.json
if errorlevel 1 goto :fail

echo [5/6] Generating A/B report (ab_report.md)...
python benchmark\scripts\ab_report.py --results-dir "%RESULTS_DIR%" --baseline-fast baseline_fast.json --post-fast post_fast.json --baseline-quality baseline_quality.json --post-quality post_quality.json --out ab_report.md
if errorlevel 1 goto :fail

echo [6/6] Running decision (KEEP/REVERT)...
python benchmark\scripts\compare_and_decide.py --baseline "%RESULTS_DIR%\baseline_quality.json" --experimental "%RESULTS_DIR%\post_quality.json" --min-quality-gain 0.00 --max-time-regression 0.20 --max-p95-regression 0.20 --quality-tolerance 0.01 --decision-file decision_quality.txt
if errorlevel 1 goto :fail

echo.
echo Done. Open the report: %RESULTS_DIR%\ab_report.md
echo Decision written to: %RESULTS_DIR%\decision_quality.txt

popd
endlocal
exit /b 0

:fail
echo.
echo [FAILED] See console output and %RESULTS_DIR%\runner_log.txt for details.
popd
endlocal
exit /b 1

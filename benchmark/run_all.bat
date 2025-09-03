@echo off
setlocal enabledelayedexpansion
REM Ensure we run from repo root (parent of this benchmark folder)
cd /d "%~dp0.."

REM ============================================================
REM Unified Benchmark Runner (Windows)
REM - Activates .venv if present
REM - Ensures indexing (FAST profile)
REM - Runs QUALITY benchmarks for legacy (baseline) and current (post) profiles
REM - Generates A/B markdown report
REM - Prints KEEP/REVERT decisions for QUALITY and FAST
REM ============================================================

REM Activate virtual environment if available
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
)

set PYTHONUNBUFFERED=1
set RDIR=benchmark\results
if not exist "%RDIR%" mkdir "%RDIR%"
set PERSIST_DIR=data\chroma_new
if exist "%PERSIST_DIR%\*" (
  echo [1/5] Persisted vector store found at %PERSIST_DIR% - skipping indexing.
  set DO_INDEX=0
) else (
  set DO_INDEX=1
)

if "%DO_INDEX%"=="1" (
echo [1/5] Indexing corpus ^(FAST profile^) to ensure vector store is ready...
  python -c "from rag_local.rag.config import load_config; from rag_local.rag.pipeline import RAGPipeline; cfg=load_config('fast'); RAGPipeline(cfg).index()"
  if errorlevel 1 (
    echo [ERROR] Indexing failed. Aborting.
    exit /b 1
  )
) else (
echo [1/5] Skipping indexing ^(persisted vector store detected^)
)

echo [2/5] Running baseline QUALITY ^(legacy^)^...
python -m benchmark.suite.cli --results-dir "%RDIR%" quality --profile quality_legacy --out "%RDIR%\baseline_quality.json"
if errorlevel 1 exit /b 1

echo [3/5] Running post QUALITY ^(current^)^...
python -m benchmark.suite.cli --results-dir "%RDIR%" quality --profile quality_full --out "%RDIR%\post_quality.json"
if errorlevel 1 exit /b 1

echo [4/5] Running FAST baselines and post ^(optional, for info^)^...
python -m benchmark.suite.cli --results-dir "%RDIR%" quality --profile fast_legacy --out "%RDIR%\baseline_fast.json"
if errorlevel 1 exit /b 1
python -m benchmark.suite.cli --results-dir "%RDIR%" quality --profile fast_no_rerank --out "%RDIR%\post_fast.json"
if errorlevel 1 exit /b 1

echo [5/5] Generating A/B report and decisions...
python -m benchmark.suite.gen_reports --baseline-fast "%RDIR%\baseline_fast.json" --post-fast "%RDIR%\post_fast.json" --baseline-quality "%RDIR%\baseline_quality.json" --post-quality "%RDIR%\post_quality.json" --out "%RDIR%\ab_report.md" --decision-quality "%RDIR%\decision_quality.txt" --decision-fast "%RDIR%\decision_fast.txt"
if errorlevel 1 exit /b 1

echo ==========================================
echo Benchmark run completed.
echo - Results dir: %RDIR%
echo - A/B report : %RDIR%\ab_report.md
echo - Decisions  : %RDIR%\decision_quality.txt, %RDIR%\decision_fast.txt
echo ==========================================
exit /b 0

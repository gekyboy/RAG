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

echo [1/4] Indexing (FAST) to ensure smoke tests have data...
python rag_local\main.py --mode index --config fast
if errorlevel 1 goto :fail

echo [2/4] Indexing (QUALITY) to ensure smoke tests have data...
python rag_local\main.py --mode index --config quality
if errorlevel 1 goto :fail

echo [3/4] Running smoke tests suite...
python benchmark\scripts\run_smokes_and_report.py
set "SMOKE_ERR=%ERRORLEVEL%"

echo [4/4] Opening smoke test report...
if exist "%RESULTS_DIR%\smokes_report.txt" (
  start "" "%RESULTS_DIR%\smokes_report.txt"
) else (
  echo [WARN] smoke report not found at %RESULTS_DIR%\smokes_report.txt
)

if %SMOKE_ERR% NEQ 0 (
  echo.
  echo [SMOKES FAILED] One or more smoke tests failed. See the report above.
  popd
  endlocal
  exit /b %SMOKE_ERR%
)

echo.
echo [SMOKES OK] All smoke tests passed. Report: %RESULTS_DIR%\smokes_report.txt

popd
endlocal
exit /b 0

:fail
echo.
echo [FAILED] See console output for details.
popd
endlocal
exit /b 1

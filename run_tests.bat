@echo off
setlocal enabledelayedexpansion

REM ============================================================
REM Unified test runner wrapper (Windows)
REM - Activates local .venv if present
REM - Invokes Python runner: scripts\run_all_tests.py
REM - Forwards all arguments to the Python script
REM
REM Usage examples:
REM   run_tests.bat
REM   run_tests.bat --py-only -k health
REM   run_tests.bat --ui-only --ui-grep "Smoke"
REM   run_tests.bat --py-path tests\server\test_health.py
REM   run_tests.bat --ui-spec e2e\smoke.spec.ts
REM ============================================================

REM Activate virtual environment if available
if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
)

REM Ensure Python is available
where python >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python not found on PATH. Please install Python 3.11 and/or activate your venv.
  exit /b 1
)

REM Run the unified test runner, forwarding all args
python "scripts\run_all_tests.py" %*
set EXIT_CODE=%ERRORLEVEL%

REM Propagate exit code
exit /b %EXIT_CODE%

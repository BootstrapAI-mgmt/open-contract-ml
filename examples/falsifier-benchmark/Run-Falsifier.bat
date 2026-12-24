@echo off
REM ============================================================
REM  Falsifier Benchmark - SHORT RUN (click-to-run)
REM  Double-click this file to run every problem and family at its
REM  smallest settings, in a few minutes, and to compare what comes
REM  out with the tables in results. It writes NOTHING.
REM  The full run takes about a quarter of an hour, OVERWRITES the
REM  tables and is a deliberate typed command:
REM  python falsifier_benchmark.py
REM ============================================================
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo   Python was not found on this computer.
  echo   The benchmark needs Python with numpy, scipy and scikit-learn.
  echo.
  pause
  exit /b 1
)
if "%~1"=="" (
  python "%~dp0falsifier_benchmark.py" --short
) else (
  python "%~dp0falsifier_benchmark.py" %*
)
echo.
pause

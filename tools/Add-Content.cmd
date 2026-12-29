@echo off
rem Makes the page for a new tract, article, book, chart or set of recordings.
rem Double-click this file. The steps are in ADDING-CONTENT.md.
rem The Gospel from Gravel Hill - built and maintained by From Gravel Hill Enterprises
rem https://fromgravelhill.ca/
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python isn't installed. Get it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" while installing.
  goto end
)
%PY% tools\new_post.py
if errorlevel 1 goto end
echo.
echo Checking the site's pages...
%PY% tools\check_content.py
:end
echo.
pause

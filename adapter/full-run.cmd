@echo off
title Second Brain benchmark (Ctrl-C stops it, running this again goes on)
cd /d "%~dp0"
set PYTHONUTF8=1
.venv\Scripts\python.exe -u bench.py full %*
pause

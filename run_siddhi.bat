@echo off
REM Double-click to start Siddhi (after installing it into .venv, see README)
cd /d "%~dp0"
call .venv\Scripts\activate
siddhi-obe
pause

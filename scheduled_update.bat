@echo off
setlocal
title Creator Research Toolkit
cd /d "%~dp0"
call run_python.bat collect >> scheduled_update.log 2>&1
if errorlevel 1 exit /b 1
call run_python.bat export >> scheduled_update.log 2>&1
exit /b %errorlevel%

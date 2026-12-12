@echo off
setlocal
title Creator Research Toolkit
cd /d "%~dp0"
call run_python.bat collect
if errorlevel 1 (pause & exit /b 1)
call run_python.bat export
set "result=%errorlevel%"
pause
exit /b %result%

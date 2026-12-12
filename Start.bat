@echo off
setlocal
title Creator Research Toolkit
cd /d "%~dp0"
call run_python.bat dashboard --open-browser
if errorlevel 1 pause

@echo off
rem The studio commands. Usage:  .\studio.cmd ready
setlocal
set "ROOT=%~dp0"
set "PYTHONPATH=%ROOT%tools"
"%ROOT%.venv\Scripts\python.exe" -m fast %*

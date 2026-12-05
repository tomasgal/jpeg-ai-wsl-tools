@echo off
"%~dp0..\runtime\venv\Scripts\python.exe" "%~dp0jai.py" %*
exit /b %errorlevel%

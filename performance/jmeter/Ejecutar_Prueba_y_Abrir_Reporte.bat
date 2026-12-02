@echo off
cd /d "%~dp0\..\.."
powershell -ExecutionPolicy Bypass -File "infra\scripts\run-jmeter.ps1" -Mode run -OpenBrowser
pause

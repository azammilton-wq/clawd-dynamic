@echo off
rem Starts OpenDuet from this folder. Close this window to stop it.
cd /d "%~dp0"
title OpenDuet
bin\bun.exe deploy\local\start.ts
echo.
pause

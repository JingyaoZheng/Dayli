@echo off
REM Emergency-kill the pet process. Use when the tray/right-click menu is
REM unresponsive (e.g. event loop hung). Nuclear; safe because pythonw is
REM only used here.

echo Killing all pythonw.exe processes (this is what pet.py runs under)...
taskkill /F /IM pythonw.exe 2>nul

if %ERRORLEVEL% EQU 0 (
    echo Done.
) else (
    echo No pythonw.exe was running.
)

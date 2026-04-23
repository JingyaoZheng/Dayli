@echo off
REM Create a shortcut in the user's Windows Startup folder so the pet
REM auto-launches on login. Uses pythonw.exe (no console window).
REM
REM Edit CONDA_ROOT and ENV_NAME below if yours differ.

setlocal
set CONDA_ROOT=D:\anoconda3
set ENV_NAME=dayli

REM Resolve PROJECT to the parent of this script, so the repo can live anywhere.
for %%I in ("%~dp0..") do set "PROJECT=%%~fI"

set PYTHONW=%CONDA_ROOT%\envs\%ENV_NAME%\pythonw.exe
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
set LINK=%STARTUP%\Dayli.lnk

if not exist "%PYTHONW%" (
    echo ERROR: pythonw.exe not found at %PYTHONW%
    echo Make sure the conda env "%ENV_NAME%" exists and has PySide6 installed.
    exit /b 1
)

if not exist "%PROJECT%\pet.py" (
    echo ERROR: pet.py not found at %PROJECT%\pet.py
    exit /b 1
)

REM Single-quoted PS strings are literal — no backslash-escape is honored.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%LINK%');" ^
  "$s.TargetPath='%PYTHONW%';" ^
  "$s.Arguments='%PROJECT%\pet.py';" ^
  "$s.WorkingDirectory='%PROJECT%';" ^
  "$s.WindowStyle=7;" ^
  "$s.Save()"

if errorlevel 1 (
    echo ERROR: failed to create shortcut
    exit /b 2
)

echo.
echo Installed:  %LINK%
echo Target:     %PYTHONW% "%PROJECT%\pet.py"
echo.
echo The pet will auto-launch next time you log into Windows.
echo To run it now without rebooting:  pythonw "%PROJECT%\pet.py"
echo To uninstall:  scripts\uninstall_startup.cmd

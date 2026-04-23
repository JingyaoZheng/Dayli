@echo off
set LINK=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Dayli.lnk
if exist "%LINK%" (
    del "%LINK%"
    echo Removed %LINK%
) else (
    echo No shortcut to remove at %LINK%
)

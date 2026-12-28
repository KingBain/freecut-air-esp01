@echo off
setlocal
title Freecut - Inkscape Wi-Fi extension
set "DST=%APPDATA%\inkscape\extensions"
if not defined APPDATA goto fail
if not exist "%~dp0freecut_wifi.inx" goto fail
if not exist "%~dp0freecut_wifi.py" goto fail
if not exist "%DST%" mkdir "%DST%"
if not exist "%DST%" goto fail
echo Installing Freecut into "%DST%"
if exist "%DST%\freecut_wifi.inx" goto update
if exist "%DST%\freecut_wifi.py" goto update
goto install
:update
choice /m "Replace the existing Freecut extension files"
if errorlevel 2 exit /b 1
:install
copy /y "%~dp0freecut_wifi.py" "%DST%\freecut_wifi.py" >nul || goto fail
copy /y "%~dp0freecut_wifi.inx" "%DST%\freecut_wifi.inx" >nul || goto fail
echo Installed. Restart Inkscape, then open Extensions - Freecut - Send to Cricut.
echo Click Check connection to test the connection without movement.
echo No keys were read or copied.
pause
exit /b 0
:fail
echo Could not install. Extract the ZIP first or follow the manual steps in README.md.
pause
exit /b 1

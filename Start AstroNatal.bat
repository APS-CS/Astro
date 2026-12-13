@echo off
rem Starts AstroNatal from the project folder. Double-click to start.
rem Uses the built app in dist\AstroNatal if it exists, otherwise the source
rem code with the virtual environment in .venv. Downloads nothing.
setlocal
pushd "%~dp0"
title AstroNatal

if not exist "dist\AstroNatal\Start.bat" goto source
call "dist\AstroNatal\Start.bat"
goto end

:source
set "MISSING="
if not exist ".venv\Scripts\python.exe" set "MISSING=1" & echo Missing: .venv\ - Python 3.11 with pyswisseph
if not exist "data\geonames\cities1000.zip" set "MISSING=1" & echo Missing: data\geonames\ - the place names
if not exist "data\zoneinfo\Europe\Stockholm" set "MISSING=1" & echo Missing: data\zoneinfo\ - the time zones
if defined MISSING goto missing
rem -E -s: environment variables and user packages are ignored. -I cannot be
rem used here, since it also leaves out this folder, where the code is.
".venv\Scripts\python.exe" -E -s -B -m astrocal.natal_app --data data
if errorlevel 1 goto failed
goto end

:missing
echo.
echo AstroNatal cannot start from this folder yet. Either:
echo  1. copy a built AstroNatal folder to dist\AstroNatal here, or
echo  2. add what is missing above, as described in README.md.
echo If you opened this file inside a ZIP file, unpack the ZIP file first.
pause
goto end

:failed
echo.
echo AstroNatal could not start. The reason is shown above.
pause

:end
popd
endlocal

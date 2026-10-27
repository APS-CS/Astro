@echo off
rem Starts AstroNatal from this folder. Double-click to start; close the window to quit.
setlocal
rem pushd also works when the folder is on a network path (\\server\share),
rem where cd cannot change to it; it then maps a temporary drive letter.
pushd "%~dp0"
title AstroNatal
rem -I: isolated mode, nothing outside this folder is imported. -B: no bytecode
rem files are written, so the folder stays exactly as delivered.
"python\python.exe" -I -B -m astrocal.natal_app --data data
if errorlevel 1 (
  echo.
  echo AstroNatal could not start. The reason is shown above.
  pause
)
popd
endlocal

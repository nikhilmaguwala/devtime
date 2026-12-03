@echo off
rem Double-click on Windows.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 setup_devtime.py) || (python setup_devtime.py)
pause

@echo off
cd /d "%~dp0"
venv\Scripts\python.exe -m pip install vtracer==1.0.0 opencv-python-headless
pause

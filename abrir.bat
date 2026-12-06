@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist venv\Scripts\pythonw.exe (
  echo Rode o instalar.bat primeiro.
  pause
  exit /b 1
)
venv\Scripts\python.exe -c "import tkinter, PIL.ImageTk" 2>nul
if errorlevel 1 (
  echo Faltou o componente da janela. Reinstale o Python marcando "tcl/tk and IDLE" e rode o instalar.bat de novo.
  pause
  exit /b 1
)
start "" venv\Scripts\pythonw.exe app.py

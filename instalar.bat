@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale o Python de 64 bits e marque "Add python.exe to PATH".
  pause
  exit /b 1
)
python -m venv venv
call venv\Scripts\activate
python -m pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
if errorlevel 1 goto erro
pip install numpy pillow spandrel vtracer==1.0.0 opencv-python-headless
if errorlevel 1 goto erro
python melhorar.py --baixar
if errorlevel 1 goto erro
echo.
echo Instalacao concluida. Agora use o abrir.bat
pause
exit /b 0
:erro
echo.
echo *** DEU ERRO NA INSTALACAO. Copie o texto acima e me envie. ***
pause
exit /b 1

@echo off
rem Gera o HUB em modo pasta (onedir): dist\HUB\HUB.exe + arquivos ao lado
python -m pip install --upgrade -r requirements.txt pyinstaller
pyinstaller --noconfirm HUB.spec
echo.
echo Pronto: o programa ficou em dist\HUB\HUB.exe
pause

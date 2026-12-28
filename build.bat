@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --onefile --windowed --name JobPilot --icon jobpilot\jobpilot_icon.ico --add-data "jobpilot\jobpilot_icon.ico;jobpilot" --collect-submodules jobpilot --collect-data docx run.py || exit /b 1
echo Done: dist\JobPilot.exe

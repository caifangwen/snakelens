@echo off
cd /d "%~dp0"
if not exist env\Scripts\python.exe python -m venv env || exit /b 1
call env\Scripts\activate.bat
python -m pip install -r requirements.lock || exit /b 1
python models.py || exit /b 1
python document.py || exit /b 1
python files.py || exit /b 1
python -m unittest -v || exit /b 1
python -m PyInstaller -y WebsiteSEOAuditor.spec || exit /b 1
python test_agent.py dist\WebsiteSEOAuditor\seo.exe || exit /b 1
python verify_readonly.py dist\WebsiteSEOAuditor\seo.exe || exit /b 1
python release.py || exit /b 1

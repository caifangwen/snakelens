@echo off
cd /d "%~dp0"
if not exist env\Scripts\python.exe python -m venv env || exit /b 1
call env\Scripts\activate.bat
python -m pip install -r requirements.lock || exit /b 1
python -m snakelens.core.models || exit /b 1
python -m scripts.document || exit /b 1
python -m snakelens.storage.files || exit /b 1
python -m unittest -v || exit /b 1
python -m PyInstaller -y SnakeLens.spec || exit /b 1
python -m tests.test_agent dist\SnakeLens\snakelens-cli.exe || exit /b 1
python -m tests.verify_readonly dist\SnakeLens\snakelens-cli.exe || exit /b 1
python -m scripts.release || exit /b 1

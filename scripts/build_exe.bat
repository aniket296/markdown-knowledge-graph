@echo off
setlocal
cd /d "%~dp0\.."

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment .venv not found. Run run_local.bat or create .venv first.
    exit /b 1
)

call ".venv\Scripts\activate.bat"

echo [STEP 1/3] Running automated unit tests (pytest)...
python -m pytest -v
if errorlevel 1 (
    echo [ERROR] Unit tests failed. Aborting executable build.
    exit /b 1
)

echo [STEP 2/3] Generating multi-resolution icon asset...
python scripts\generate_icon.py
if errorlevel 1 (
    echo [ERROR] Icon generation failed.
    exit /b 1
)

echo [STEP 3/3] Building standalone Windows executable via PyInstaller...
pyinstaller --clean --noconfirm build_windows.spec
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

if not exist "dist\MarkdownKnowledgeGraph.exe" (
    echo [ERROR] Expected output dist\MarkdownKnowledgeGraph.exe was not created.
    exit /b 1
)

echo [SUCCESS] Built standalone executable: dist\MarkdownKnowledgeGraph.exe
exit /b 0

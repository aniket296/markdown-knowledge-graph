@echo off
setlocal
cd /d "%~dp0\.."

echo ============================================================
echo  Building Standalone Executable + Windows Installer
echo ============================================================

call "scripts\build_exe.bat"
if errorlevel 1 (
    echo [ERROR] Executable build failed. Aborting installer build.
    exit /b 1
)

set "ISCC_PATH="

if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
) else if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=%ProgramFiles%\Inno Setup 6\ISCC.exe"
) else if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" (
    set "ISCC_PATH=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
) else (
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do (
        if not defined ISCC_PATH set "ISCC_PATH=%%I"
    )
)

if defined ISCC_PATH (
    echo [INFO] Found Inno Setup compiler: "%ISCC_PATH%"
    "%ISCC_PATH%" "installer\setup.iss"
    if errorlevel 1 (
        echo [ERROR] Inno Setup compilation failed.
        exit /b 1
    )
    echo [SUCCESS] Windows installer created at: dist_installer\MarkdownKnowledgeGraph_Setup.exe
    exit /b 0
) else (
    echo.
    echo [NOTICE] Inno Setup 6 ^(ISCC.exe^) was not found on this machine.
    echo [INFO]   Your standalone executable is ready at: dist\MarkdownKnowledgeGraph.exe
    echo [INFO]   To compile the Windows Setup wizard installer, install Inno Setup 6 from:
    echo [INFO]   https://jrsoftware.org/isdl.php
    echo [INFO]   Then re-run scripts\build_installer.bat.
    echo.
    exit /b 0
)

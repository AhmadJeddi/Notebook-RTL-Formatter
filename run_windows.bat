@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ==========================================
echo        Notebook RTL Formatter
echo ==========================================
echo.

where py >nul 2>&1
if errorlevel 1 (
    set "PYTHON=python"
) else (
    set "PYTHON=py -3"
)

%PYTHON% -c "import mistune; major=int(mistune.__version__.split('.')[0]); assert major >= 3 and major < 4" >nul 2>&1
if errorlevel 1 (
    echo Installing the required Python package...
    %PYTHON% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ERROR: Package installation failed.
        echo Check your Python and pip installation, then try again.
        echo.
        pause
        exit /b 1
    )
)

echo Launching the application...
echo.
%PYTHON% notebook_rtl_formatter.py
if errorlevel 1 (
    echo.
    echo The application exited with an error.
)
echo.
pause
endlocal

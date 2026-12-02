@echo off
chcp 65001 >nul
setlocal

cd /d "%~dp0"
set PYTHONUTF8=1

echo ==================================================
echo   NovelBox 個人小說收藏與下載管理器
echo ==================================================

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [錯誤] 找不到 Python 3.12+，請先安裝 Python 並勾選 Add Python to PATH。
        pause
        exit /b 1
    )
    set "PYTHON_EXE=python"
)

echo 使用 Python: %PYTHON_EXE%
"%PYTHON_EXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 (
    echo [提示] 偵測到尚未安裝必要套件，正在執行 pip install -r requirements.txt ...
    "%PYTHON_EXE%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [錯誤] 套件安裝失敗，請檢查網路或 Python 環境。
        pause
        exit /b 1
    )
)

echo 正在啟動 NovelBox ...
"%PYTHON_EXE%" main.py
if errorlevel 1 (
    echo.
    echo [錯誤] NovelBox 異常結束，請查看 logs\novelbox.log 取得詳細資訊。
    pause
    exit /b 1
)

endlocal

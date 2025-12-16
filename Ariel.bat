@echo off
setlocal
title Ariel - Deep Research Agent

echo ===================================================
echo   Ariel v1.0 - Local Research Assistant
echo ===================================================
echo.

:: 1. Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.10+ from python.org and try again.
    pause
    exit /b
)

:: 2. Check/Create Virtual Environment
if not exist ".venv" (
    echo [SETUP] Creating virtual environment...
    python -m venv .venv
    
    echo [SETUP] Installing dependencies (This may take a minute)...
    .venv\Scripts\python -m pip install --upgrade pip
    :: Install CUDA-enabled Llama.cpp first to ensure GPU support
    .venv\Scripts\python -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu121
    .venv\Scripts\python -m pip install -r requirements.txt
    
    echo [SETUP] Installation complete.
)

:: 3. Launch App
echo [BOOT] Starting Ariel...
echo [INFO] First run might be slow as it loads models.
echo.

:: Enforce singleton is handled by app.py internal guard, but good to be clean
.venv\Scripts\streamlit run app.py

pause

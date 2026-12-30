@echo off
title Compressku
cd /d "%~dp0"
py -3 --version >nul 2>nul
if not errorlevel 1 goto pakai_py
python --version >nul 2>nul
if not errorlevel 1 goto pakai_python
echo Python belum terpasang, Compressku belum bisa jalan.
echo Install Python dari https://www.python.org/downloads/
echo Saat install, centang "Add python.exe to PATH", atau install dari Microsoft Store.
echo Sesudah itu dobel klik Compressku.bat lagi.
pause
exit /b 1
:pakai_py
py -3 -m compressku %*
goto selesai
:pakai_python
python -m compressku %*
:selesai
set "KODE=%ERRORLEVEL%"
if not "%KODE%"=="0" (
    echo.
    echo Compressku berhenti dengan error (kode %KODE%). Baca pesan di atas.
    echo Bila error menyebut Pillow, jalankan sekali: py -m pip install Pillow
    pause
)
exit /b %KODE%

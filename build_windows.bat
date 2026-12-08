@echo off
chcp 65001 >nul
REM === 아라리 오디오 Windows 빌드 ===  준비물: Python 3.11 이상, (설치 파일까지 만들려면) Inno Setup 6
python -m venv .venv || goto :err
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || goto :err
pyinstaller arariaudio.spec --noconfirm --clean || goto :err
echo [완료] dist\ArariAudio\ArariAudio.exe
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
  "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" installer\windows.iss && echo [완료] dist\ArariAudio-Setup.exe
)
pause
exit /b 0
:err
echo 빌드 실패
pause
exit /b 1

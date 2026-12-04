@echo off
setlocal
cd /d "%~dp0"
if not exist tools mkdir tools
for %%T in (ffmpeg ffprobe) do (
  if not exist "tools\%%T.exe" for /f "delims=" %%P in ('where.exe %%T 2^>nul') do if not exist "tools\%%T.exe" copy /y "%%P" "tools\%%T.exe" >nul
)
for %%T in (ffmpeg ffprobe TAppDecoder) do (
  if not exist "tools\%%T.exe" (
    echo Missing tools\%%T.exe
    goto fail
  )
)
python -m pip install -r requirements.txt pyinstaller || goto fail
python -m PyInstaller --noconfirm --clean CodecLab.spec || goto fail
echo Built dist\CodecLab.exe
pause
exit /b 0
:fail
echo Build failed. Check messages above.
pause
exit /b 1

@echo off
chcp 65001 >nul
REM ==========================================================
REM  在【一台】装有 Python 3 的 Windows 电脑上运行本脚本，
REM  生成独立的 xml2csv.exe，之后把 exe 拷到各机台即可，
REM  其他机台无需安装 Python。
REM ==========================================================

echo [1/2] 安装打包工具 PyInstaller ...
python -m pip install --upgrade pyinstaller
if errorlevel 1 (
  echo 安装失败，请确认已安装 Python 并能联网。
  pause
  exit /b 1
)

echo [2/2] 开始打包（带图标）...
python -m PyInstaller --onefile --console --name xml2csv --icon app.ico xml2csv.py

echo.
echo ========================================================
echo  完成！生成的程序在  dist\xml2csv.exe
echo  把它(只需 exe 这一个文件)拷到机台电脑任意目录运行即可。
echo  首次运行会在 exe 同目录自动生成 config.ini 和
echo  header_template.csv，按需修改后重新运行。
echo ========================================================
pause

@echo off
chcp 65001 >nul
echo ========================================
echo   HeadeepBot 一键打包工具
echo ========================================
echo.

:: 检查 Python 环境
if not exist "venv312\Scripts\python.exe" (
    echo [错误] 未找到 venv312 虚拟环境，请先创建:
    echo   python -m venv venv312
    echo   venv312\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

:: 安装 PyInstaller（如果没有）
echo [1/3] 检查 PyInstaller...
venv312\Scripts\pip.exe show pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo   正在安装 PyInstaller...
    venv312\Scripts\pip.exe install pyinstaller --timeout 300
)

:: 清理旧的构建
echo [2/3] 清理旧构建...
if exist "dist\HeadeepBot" rmdir /s /q "dist\HeadeepBot"
if exist "build" rmdir /s /q "build"

:: 执行打包
echo [3/3] 开始打包...
venv312\Scripts\pyinstaller.exe headeep-bot.spec --clean --noconfirm

if %errorlevel% neq 0 (
    echo.
    echo [错误] 打包失败！请检查上面的错误信息。
    pause
    exit /b 1
)

:: 复制运行时需要的文件
echo.
echo 复制运行时文件...
if not exist "dist\HeadeepBot\data" mkdir "dist\HeadeepBot\data"
if not exist "dist\HeadeepBot\logs" mkdir "dist\HeadeepBot\logs"

:: 复制 config 目录（始终覆盖）
xcopy /E /I /Y "config" "dist\HeadeepBot\config" >nul
:: 复制 data 目录
copy /Y "data\*" "dist\HeadeepBot\data\" >nul 2>nul

echo.
echo ========================================
echo   打包完成！
echo   输出目录: dist\HeadeepBot\
echo   主程序:   dist\HeadeepBot\HeadeepBot.exe
echo.
echo   可将 dist\HeadeepBot 整个文件夹
echo   复制到目标机器运行
echo ========================================
echo.

:: 询问是否生成安装包
set /p make_installer="是否生成安装包 (.exe)? (需要 Inno Setup) [Y/N]: "
if /i "%make_installer%"=="Y" (
    if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
        echo 正在生成安装包...
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
        if %errorlevel% equ 0 (
            echo.
            echo ========================================
            echo   安装包已生成！
            echo   位置: dist\HeadeepBot_Setup.exe
            echo ========================================
        )
    ) else (
        echo [提示] 未检测到 Inno Setup 6
        echo   下载地址: https://jrsoftware.org/isdl.php
        echo   安装后重新运行此脚本即可生成安装包
    )
)

pause

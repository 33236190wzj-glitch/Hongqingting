@echo off
chcp 936 >nul
title 红蜻蜓跑步记录工具
cd /d "%~dp0hqt_tool"

echo ==============================================
echo    红蜻蜓跑步记录工具
echo ==============================================
echo.

echo [1/3] 查询当前成绩（只读，安全）...
echo.
python hqt.py --check
echo.

echo [2/3] 填写这次跑步的参数
echo.
set /p MILES=  里程（公里，例如 1.5）: 
set /p DATE=   日期（YYYY-MM-DD，例如 2026-10-25）: 
set /p TIME=   开始时间（HH:MM，例如 07:10）: 
set /p CAMPUS= 校区（benbu 本部 / honghu 红湖 / beiqu 北区）: 

if "%CAMPUS%"=="" set CAMPUS=benbu
if "%TIME%"=="" set TIME=07:10

echo.
echo ----------------------------------------------
echo   里程    : %MILES% 公里
echo   日期    : %DATE%
echo   开始时间: %TIME%
echo   校区    : %CAMPUS%
echo ----------------------------------------------
echo.

echo [3/3] 测试一遍（不提交），确认参数无误...
echo.
python hqt.py --miles %MILES% --date %DATE% --time %TIME% --campus %CAMPUS% --dry-run
echo.

set /p OK=确认上传？输入 y 回车提交，其它键退出: 
if /i not "%OK%"=="y" goto END

echo.
echo 正在上传...
echo.
python hqt.py --miles %MILES% --date %DATE% --time %TIME% --campus %CAMPUS%
echo.
echo ==============================================
echo   上传流程结束
echo   30 分钟后再运行本工具，看成绩有没有涨
echo ==============================================

:END
echo.
pause

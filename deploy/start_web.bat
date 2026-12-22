@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo [1/2] 正在检查部署环境...
if not exist "venv\Scripts\python.exe" (
  echo 未找到虚拟环境 venv，请先按部署文档创建并安装依赖。
  pause
  exit /b 1
)
"venv\Scripts\python.exe" scripts\check_deploy.py
if errorlevel 1 (
  echo 环境自检未通过，请先处理上面的 FAIL 项。
  pause
  exit /b 1
)
echo [2/2] 正在启动网页问答服务（首次加载约 1~2 分钟）...
set "TCM_WEB_HOST=127.0.0.1"
set "TCM_WEB_PORT=7860"
"venv\Scripts\python.exe" scripts\web_demo.py
pause

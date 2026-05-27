@echo off
chcp 65001 >nul
echo ================================
echo 客户尽调与软通合作机会识别 Skill
echo ================================
set /p company=请输入客户公司名称：
python main.py --company "%company%"
pause

#!/bin/bash
cd "$(dirname "$0")"
echo "================================"
echo "客户尽调与软通合作机会识别 Skill"
echo "================================"
read -p "请输入客户公司名称：" company
python3 main.py --company "$company"
read -n 1 -s -r -p "按任意键退出..."

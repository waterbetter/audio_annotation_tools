#!/bin/bash
cd "$(dirname "$0")"

echo "=============================="
echo "  音频标注工具 - 环境检查"
echo "=============================="

# 检查 Python3
if ! command -v python3 &>/dev/null; then
    echo "❌ 未检测到 Python3，请先访问 https://www.python.org 下载安装。"
    read -p "按回车键退出..."
    exit 1
fi

PYTHON=$(command -v python3)
echo "✅ Python: $($PYTHON --version)"

# 安装依赖（首次约需 1~3 分钟）
echo ""
echo "正在检查/安装依赖库..."
$PYTHON -m pip install -r requirements.txt --quiet

if [ $? -ne 0 ]; then
    echo "❌ 依赖安装失败，请检查网络连接后重试。"
    read -p "按回车键退出..."
    exit 1
fi

echo "✅ 依赖就绪，正在启动工具..."
echo ""
$PYTHON main.py

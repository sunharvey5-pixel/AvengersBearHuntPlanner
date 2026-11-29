#!/bin/bash
# 双击启动隔离环境中的计算器，并打开成员页面。关闭窗口不会停止后台容器。
cd "$(dirname "$0")" || exit 1
exec python3 calculator/isolated_runtime.py start --open

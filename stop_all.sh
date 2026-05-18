#!/bin/bash
# 抢票系统一键停止脚本

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_DIR="$PROJECT_DIR/pids"

echo "=== 停止抢票系统 ==="

if [ ! -d "$PID_DIR" ]; then
    echo "没有正在运行的服务"
    exit 0
fi

for pidfile in "$PID_DIR"/*.pid; do
    [ -f "$pidfile" ] || continue
    name=$(basename "$pidfile" .pid)
    pid=$(cat "$pidfile")
    if kill -0 "$pid" 2>/dev/null; then
        kill "$pid"
        echo "  已停止: $name (PID $pid)"
    else
        echo "  已退出: $name (PID $pid)"
    fi
    rm -f "$pidfile"
done

echo ""
echo "全部服务已停止"
echo "如需停止中间件: docker compose down"

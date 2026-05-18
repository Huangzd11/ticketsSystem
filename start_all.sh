#!/bin/bash
# 抢票系统一键启动脚本
# 启动全部 6 个微服务 + 2 个 MQ 消费者

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
PID_DIR="$PROJECT_DIR/pids"

mkdir -p "$LOG_DIR" "$PID_DIR"

echo "=== 抢票系统启动 ==="
echo "项目目录: $PROJECT_DIR"
echo ""

# 检查中间件是否可达
echo "[检查] 中间件连通性..."
python3 -c "
import socket, sys
checks = [('PostgreSQL', 'localhost', 5432), ('Redis', 'localhost', 6379), ('RabbitMQ', 'localhost', 5672)]
failed = False
for name, host, port in checks:
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect((host, port))
        print(f'  ✓ {name} ({host}:{port})')
    except:
        print(f'  ✗ {name} ({host}:{port}) - 不可达')
        failed = True
    finally:
        s.close()
if failed:
    print('\n错误: 请先启动中间件 (docker compose up -d)')
    sys.exit(1)
"
echo ""

start_service() {
    local name="$1"
    local module="$2"
    local port="$3"

    echo "[启动] $name (端口 $port)..."
    cd "$PROJECT_DIR"
    python3 -m uvicorn "$module" --host 0.0.0.0 --port "$port" \
        > "$LOG_DIR/${name}.log" 2>&1 &
    echo $! > "$PID_DIR/${name}.pid"
    echo "  PID: $! | 日志: logs/${name}.log"
}

start_consumer() {
    local name="$1"
    local module="$2"

    echo "[启动] $name..."
    cd "$PROJECT_DIR"
    python3 -m "$module" \
        > "$LOG_DIR/${name}.log" 2>&1 &
    echo $! > "$PID_DIR/${name}.pid"
    echo "  PID: $! | 日志: logs/${name}.log"
}

# 启动微服务
start_service "user_service"    "services.user_service.app:app"    8001
start_service "event_service"   "services.event_service.app:app"   8002
start_service "ticket_service"  "services.ticket_service.app:app"  8003
start_service "order_service"   "services.order_service.app:app"   8004
start_service "payment_service" "services.payment_service.app:app" 8005
start_service "notify_service"  "services.notify_service.app:app"  8006

# 启动消费者
start_consumer "order_consumer"  "services.order_service.consumer_main"
start_consumer "notify_consumer" "services.notify_service.consumer_main"

echo ""
echo "=== 全部启动完成 ==="
echo ""
echo "服务地址:"
echo "  用户服务:   http://localhost:8001/docs"
echo "  活动服务:   http://localhost:8002/docs"
echo "  抢票服务:   http://localhost:8003/docs"
echo "  订单服务:   http://localhost:8004/docs"
echo "  支付服务:   http://localhost:8005/docs"
echo "  通知服务:   http://localhost:8006/docs (WebSocket)"
echo ""
echo "管理界面:"
echo "  RabbitMQ:   http://localhost:15672 (tickets/tickets123)"
echo ""
echo "停止所有服务: bash stop_all.sh"

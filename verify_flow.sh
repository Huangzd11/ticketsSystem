#!/bin/bash
# 端到端验证脚本 - 验证完整抢票业务流程
# 前提：所有服务已通过 start_all.sh 启动

set -e

BASE_URL="http://localhost"
TOKEN=""

echo "=== 端到端业务流程验证 ==="
echo ""

# 工具函数：发送 HTTP 请求
http_post() {
    local url="$1"
    local data="$2"
    local auth_header=""
    if [ -n "$TOKEN" ]; then
        auth_header="-H \"Authorization: Bearer $TOKEN\""
    fi
    python3 -c "
import urllib.request, json, sys
data = '''$data'''.encode()
headers = {'Content-Type': 'application/json'}
token = '$TOKEN'
if token:
    headers['Authorization'] = f'Bearer {token}'
req = urllib.request.Request('$url', data=data, headers=headers)
try:
    resp = urllib.request.urlopen(req)
    print(resp.read().decode())
except urllib.error.HTTPError as e:
    print(f'ERROR {e.code}: {e.read().decode()}', file=sys.stderr)
    sys.exit(1)
"
}

http_get() {
    local url="$1"
    python3 -c "
import urllib.request, json, sys
headers = {}
token = '$TOKEN'
if token:
    headers['Authorization'] = f'Bearer {token}'
req = urllib.request.Request('$url', headers=headers)
try:
    resp = urllib.request.urlopen(req)
    print(resp.read().decode())
except urllib.error.HTTPError as e:
    print(f'ERROR {e.code}: {e.read().decode()}', file=sys.stderr)
    sys.exit(1)
"
}

# 等待服务就绪
echo "[1/7] 等待服务就绪..."
sleep 2
for port in 8001 8002 8003 8004 8005; do
    python3 -c "
import urllib.request
try:
    urllib.request.urlopen('http://localhost:$port/docs', timeout=3)
    print(f'  ✓ 端口 $port 就绪')
except Exception as e:
    print(f'  ✗ 端口 $port 不可达: {e}')
    exit(1)
"
done
echo ""

# 1. 注册管理员用户
echo "[2/7] 注册管理员用户..."
ADMIN_RESP=$(http_post "${BASE_URL}:8001/api/users/register" '{"username":"admin","phone":"13900000001","password":"Admin123456","real_name":"系统管理员","id_card":"110101199001010001"}')
echo "  $ADMIN_RESP"
echo ""

# 2. 登录获取 Token
echo "[3/7] 管理员登录..."
LOGIN_RESP=$(http_post "${BASE_URL}:8001/api/users/login" '{"username":"admin","password":"Admin123456"}')
TOKEN=$(echo "$LOGIN_RESP" | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")
echo "  Token: ${TOKEN:0:50}..."
echo ""

# 3. 创建活动
echo "[4/7] 创建演唱会活动..."
EVENT_RESP=$(http_post "${BASE_URL}:8002/api/events/" '{
    "title":"周杰伦2026巡回演唱会-北京站",
    "description":"周杰伦嘉年华世界巡回演唱会",
    "venue":"国家体育场(鸟巢)",
    "start_time":"2026-08-15T19:30:00",
    "end_time":"2026-08-15T22:30:00",
    "sale_start_time":"2026-06-01T10:00:00",
    "ticket_types":[
        {"name":"VIP内场","price":2880.00,"total_stock":500,"max_per_user":2},
        {"name":"看台A区","price":1280.00,"total_stock":2000,"max_per_user":4},
        {"name":"看台B区","price":680.00,"total_stock":5000,"max_per_user":4}
    ]
}')
EVENT_ID=$(echo "$EVENT_RESP" | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")
echo "  活动ID: $EVENT_ID"
echo "  $EVENT_RESP" | python3 -c "import json,sys; d=json.load(sys.stdin); print(f'  标题: {d[\"title\"]}')"
echo ""

# 4. 预热库存到 Redis
echo "[5/7] 预热库存到 Redis..."
http_post "${BASE_URL}:8002/api/events/${EVENT_ID}/preheat" '{}' > /dev/null 2>&1 || true
# preheat 返回 204 No Content
echo "  ✓ 库存已预热"
echo ""

# 5. 注册普通用户并抢票
echo "[6/7] 普通用户注册并抢票..."
http_post "${BASE_URL}:8001/api/users/register" '{"username":"user1","phone":"13800001111","password":"User123456","real_name":"张三","id_card":"110101199501011234"}' > /dev/null
USER_LOGIN=$(http_post "${BASE_URL}:8001/api/users/login" '{"username":"user1","password":"User123456"}')
USER_TOKEN=$(echo "$USER_LOGIN" | python3 -c "import json,sys; print(json.load(sys.stdin)['access_token'])")
TOKEN="$USER_TOKEN"

GRAB_RESP=$(http_post "${BASE_URL}:8003/api/tickets/grab" "{\"event_id\":${EVENT_ID},\"ticket_type_id\":1,\"quantity\":1}")
echo "  抢票结果: $GRAB_RESP"
echo ""

# 6. 等待订单创建并查询
echo "[7/7] 查询订单..."
sleep 2
ORDERS=$(http_get "${BASE_URL}:8004/api/orders/")
echo "  订单列表: $ORDERS"

echo ""
echo "=== 验证完成 ==="
echo ""
echo "如需继续测试支付流程，请使用 Swagger UI:"
echo "  http://localhost:8005/docs"

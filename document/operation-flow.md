# 抢票系统操作流程

## 一、管理员操作流程

### 1.1 创建并发布活动

```
步骤 1: 管理员登录
  POST /api/users/login
  请求: { "username": "admin", "password": "admin_pass" }
  返回: { "access_token": "eyJhbGciOi..." }
       ↓
步骤 2: 创建活动和票种
  POST /api/events/
  Headers: Authorization: Bearer <token>
  请求: {
    "title": "2026 周杰伦巡回演唱会",
    "venue": "北京国家体育场",
    "start_time": "2026-07-15T19:00:00+08:00",
    "end_time": "2026-07-15T22:00:00+08:00",
    "sale_start_time": "2026-06-15T10:00:00+08:00",
    "ticket_types": [
      { "name": "VIP", "price": 1280.00, "total_stock": 100, "max_per_user": 2 },
      { "name": "普通", "price": 580.00, "total_stock": 500, "max_per_user": 4 }
    ]
  }
  返回: { "id": 1, "title": "...", "status": 0, ... }
       ↓
步骤 3: 发布活动
  PUT /api/events/1
  Headers: Authorization: Bearer <token>
  请求: { "status": 1 }
  返回: { "id": 1, "status": 1, ... }
       ↓
步骤 4: 开售前预热库存到 Redis
  POST /api/events/1/preheat
  Headers: Authorization: Bearer <token>
  返回: 204 No Content
```

**注意**: 步骤 4（库存预热）必须在开售前执行，将数据库库存同步到 Redis，否则抢票时 Redis 无库存数据。

---

## 二、用户操作流程

### 2.1 注册与登录

```
步骤 1: 用户注册
  POST /api/users/register
  请求: {
    "username": "zhangsan",
    "phone": "13800138000",
    "password": "my_secure_pass",
    "real_name": "张三"
  }
  返回: { "id": 1, "username": "zhangsan", "phone": "13800138000", ... }
       ↓
步骤 2: 用户登录
  POST /api/users/login
  请求: { "username": "zhangsan", "password": "my_secure_pass" }
  返回: { "access_token": "eyJhbGciOi...", "token_type": "bearer" }
```

保存返回的 `access_token`，后续所有请求在 Header 中携带：
`Authorization: Bearer eyJhbGciOi...`

### 2.2 浏览活动

```
步骤 3: 查看已发布的活动列表
  GET /api/events/?status=1
  返回: [
    {
      "id": 1,
      "title": "2026 周杰伦巡回演唱会",
      "venue": "北京国家体育场",
      "sale_start_time": "2026-06-15T10:00:00+08:00",
      "ticket_types": [
        { "id": 1, "name": "VIP", "price": 1280.00, "remaining_stock": 100 },
        { "id": 2, "name": "普通", "price": 580.00, "remaining_stock": 500 }
      ]
    }
  ]
       ↓
步骤 4: 查看活动详情
  GET /api/events/1
  返回: 活动完整信息（含票种和剩余库存）
```

### 2.3 建立实时通知连接（可选）

```
步骤 5: 连接 WebSocket 接收实时通知
  WebSocket ws://localhost:8006/ws?token=eyJhbGciOi...

  → 连接成功后，系统会实时推送抢票结果和订单状态变更
```

### 2.4 抢票

```
步骤 6: 开售时间到达，发起抢票
  POST /api/tickets/grab
  Headers: Authorization: Bearer <token>
  请求: {
    "event_id": 1,
    "ticket_type_id": 1,
    "quantity": 1
  }
  返回（三种情况）:
    成功: { "status": "queued", "message": "抢票成功，订单创建中" }
    售罄: { "status": "failed", "message": "库存不足，票已售罄" }
    重复: { "status": "failed", "message": "您已购买过该票种" }
```

**关键说明**:
- 返回 `"queued"` 表示抢票成功，系统正在后台创建订单
- 不是直接返回订单，订单通过消息队列异步创建
- 用户可通过 WebSocket 或轮询查看订单状态

### 2.5 查询抢票状态

```
步骤 7: 查询是否抢到票
  GET /api/tickets/status/1/1
  Headers: Authorization: Bearer <token>
  返回: { "purchased": true }
```

### 2.6 查看订单并支付

```
步骤 8: 查看我的订单列表
  GET /api/orders/
  Headers: Authorization: Bearer <token>
  返回: [
    {
      "id": 1,
      "order_no": "1716000000000123456",
      "event_id": 1,
      "ticket_type_id": 1,
      "quantity": 1,
      "total_price": 1280.00,
      "status": 0,            ← 0=待支付
      "expired_at": "2026-06-15T10:15:00+08:00"
    }
  ]
       ↓
步骤 9: 发起支付（15分钟内）
  POST /api/payments/
  Headers: Authorization: Bearer <token>
  请求: { "order_id": 1, "payment_method": "alipay" }
  返回: { "id": 1, "order_id": 1, "amount": 1280.00, "status": 0 }
       ↓
步骤 10: 支付网关回调（系统自动处理）
  POST /api/payments/callback/1?success=true&transaction_id=ALI_TX_001
  返回: { "status": "ok" }
       ↓
步骤 11: 确认支付成功
  GET /api/orders/1
  Headers: Authorization: Bearer <token>
  返回: { ..., "status": 1 }   ← 1=已支付，购票完成！
```

### 2.7 取消订单（可选）

```
如果不想要了，在支付前取消:
  POST /api/orders/1/cancel
  Headers: Authorization: Bearer <token>
  返回: { ..., "status": 2 }   ← 2=已取消，库存已回补
```

### 2.8 申请退款（可选）

```
已支付的订单申请退款:
  POST /api/payments/1/refund
  Headers: Authorization: Bearer <token>
  返回: { "status": "refunded", "order_id": 1 }
  订单状态变为: 3=已退款，库存已回补
```

---

## 三、完整流程图

```
用户注册 → 用户登录 → 获取 Token
                         ↓
                    浏览活动列表
                         ↓
                   （等待开售时间）
                         ↓
              ┌──── 发起抢票 ────┐
              ↓                  ↓
          抢票成功            抢票失败
          (queued)         (库存不足/已购买)
              ↓
        异步创建订单
              ↓
         查看订单详情
         (状态: 待支付)
              ↓
     ┌────── 15分钟内 ──────┐
     ↓                      ↓
   发起支付              超时未支付
     ↓                      ↓
  支付回调             自动取消订单
  (成功/失败)           回补库存
     ↓
   ┌───────┐
   ↓       ↓
 支付成功  支付失败
   ↓       ↓
 购票完成  可重新支付
   ↓
 (可选) 申请退款
   ↓
 退款成功，库存回补
```

---

## 四、订单状态说明

| 状态码 | 含义 | 可进行的操作 |
|--------|------|-------------|
| 0 | 待支付 | 发起支付、取消订单 |
| 1 | 已支付 | 申请退款 |
| 2 | 已取消 | 无（终态） |
| 3 | 已退款 | 无（终态） |

状态流转：

```
          ┌──→ 已支付(1) ──→ 已退款(3)
待支付(0) ─┤
          └──→ 已取消(2)
              (用户主动/超时自动)
```

---

## 五、使用 curl 的完整示例

```bash
# 1. 注册
curl -X POST http://localhost:8001/api/users/register \
  -H "Content-Type: application/json" \
  -d '{"username":"demo","phone":"13800000001","password":"demo123"}'

# 2. 登录
TOKEN=$(curl -s -X POST http://localhost:8001/api/users/login \
  -H "Content-Type: application/json" \
  -d '{"username":"demo","password":"demo123"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 3. 创建活动（需管理员身份）
curl -X POST http://localhost:8002/api/events/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "title":"测试演唱会","venue":"体育馆",
    "start_time":"2026-08-01T19:00:00+08:00",
    "end_time":"2026-08-01T22:00:00+08:00",
    "sale_start_time":"2026-07-01T10:00:00+08:00",
    "ticket_types":[{"name":"VIP","price":1280,"total_stock":100,"max_per_user":2}]
  }'

# 4. 预热库存
curl -X POST http://localhost:8002/api/events/1/preheat \
  -H "Authorization: Bearer $TOKEN"

# 5. 抢票
curl -X POST http://localhost:8003/api/tickets/grab \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"event_id":1,"ticket_type_id":1,"quantity":1}'

# 6. 查看订单
curl http://localhost:8004/api/orders/ \
  -H "Authorization: Bearer $TOKEN"

# 7. 支付
curl -X POST http://localhost:8005/api/payments/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"order_id":1,"payment_method":"alipay"}'
```

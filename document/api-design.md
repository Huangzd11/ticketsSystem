# API 接口设计文档

## 用户服务 (/api/users)

### POST /api/users/register
注册新用户

**请求体:**
```json
{
  "username": "string (3-50字符)",
  "phone": "string (手机号)",
  "password": "string (6-50字符)",
  "real_name": "string (可选)",
  "id_card": "string (可选)"
}
```

### POST /api/users/login
用户登录，返回 JWT Token

**请求体:**
```json
{
  "username": "string",
  "password": "string"
}
```

**响应:** `{ "access_token": "...", "token_type": "bearer" }`

### GET /api/users/me
获取当前用户信息 (需认证)

---

## 活动服务 (/api/events)

### POST /api/events/ (需认证)
创建活动及票种

### GET /api/events/
获取活动列表，可选 `?status=1` 筛选

### GET /api/events/{event_id}
获取活动详情（含票种信息）

### PUT /api/events/{event_id} (需认证)
更新活动信息

### POST /api/events/{event_id}/preheat (需认证)
将活动库存预热到 Redis

---

## 抢票服务 (/api/tickets)

### POST /api/tickets/grab (需认证)
发起抢票

**请求体:**
```json
{
  "event_id": 1,
  "ticket_type_id": 1,
  "quantity": 1
}
```

**响应:**
- 成功: `{ "status": "queued", "message": "抢票成功，订单创建中" }`
- 已购买: `{ "status": "failed", "message": "您已购买过该票种" }`
- 售罄: `{ "status": "failed", "message": "库存不足，票已售罄" }`

### GET /api/tickets/status/{event_id}/{ticket_type_id} (需认证)
查询抢票状态

---

## 订单服务 (/api/orders)

### GET /api/orders/ (需认证)
查看当前用户的订单列表

### GET /api/orders/{order_id} (需认证)
查看订单详情

### POST /api/orders/{order_id}/cancel (需认证)
取消订单（仅待支付状态可取消）

---

## 支付服务 (/api/payments)

### POST /api/payments/ (需认证)
发起支付

**请求体:**
```json
{
  "order_id": 1,
  "payment_method": "alipay|wechat|card"
}
```

### POST /api/payments/callback/{payment_id}
支付回调（由支付网关调用）

### POST /api/payments/{order_id}/refund (需认证)
申请退款

---

## 通知服务

### WebSocket /ws?token={jwt_token}
实时通知连接，推送抢票结果和订单状态变更

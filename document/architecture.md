# 抢票系统架构设计文档

## 技术栈

- **Web 框架**: FastAPI (异步高性能)
- **数据库**: PostgreSQL + SQLAlchemy (异步ORM)
- **缓存**: Redis (库存预扣减、分布式锁、限流)
- **消息队列**: RabbitMQ (订单异步创建、削峰填谷)
- **认证**: JWT + bcrypt
- **测试**: pytest + pytest-asyncio (TDD)

## 微服务架构

| 服务 | 端口 | 职责 |
|------|------|------|
| 用户服务 | 8001 | 注册、登录、JWT认证 |
| 活动服务 | 8002 | 活动CRUD、票种管理、库存预热 |
| 抢票服务 | 8003 | Redis Lua原子扣减、MQ投递 |
| 订单服务 | 8004 | MQ消费创建订单、状态机、超时处理 |
| 支付服务 | 8005 | 支付发起、回调处理、退款 |
| 通知服务 | 8006 | WebSocket推送、MQ消费通知 |

## 核心流程

1. 活动创建后，管理员预热库存到 Redis
2. 用户发起抢票，抢票服务通过 Redis Lua 脚本原子扣减库存
3. 扣减成功后投递消息到 RabbitMQ
4. 订单服务消费消息，在 PostgreSQL 中创建订单
5. 用户在15分钟内完成支付，否则自动取消并回补库存
6. 通知服务通过 WebSocket 实时推送结果

## 防超卖机制

- Redis Lua 脚本保证库存检查和扣减的原子性
- 数据库层面 remaining_stock 字段做兜底校验
- 唯一约束防止同一用户对同一活动重复下单

## 运行测试

```bash
python3 -m pytest -v
```

## 启动中间件

```bash
docker-compose up -d
```

## 启动服务（开发环境）

```bash
uvicorn services.user_service.app:app --port 8001 --reload
uvicorn services.event_service.app:app --port 8002 --reload
uvicorn services.ticket_service.app:app --port 8003 --reload
uvicorn services.order_service.app:app --port 8004 --reload
uvicorn services.payment_service.app:app --port 8005 --reload
uvicorn services.notify_service.app:app --port 8006 --reload
```

## 压力测试

```bash
locust -f tests/load/locustfile.py --host=http://localhost:8003
```

# 抢票系统使用说明

## 1. 环境要求

| 依赖 | 最低版本 | 说明 |
|------|----------|------|
| Python | 3.10+ | 运行环境 |
| Docker | 20.0+ | 运行中间件 |
| docker-compose | 2.0+ | 编排中间件 |
| pip | 最新版 | 包管理器 |

---

## 2. 安装部署

### 2.1 克隆项目

```bash
cd /path/to/workspace
git clone <仓库地址> tickets
cd tickets
```

### 2.2 安装 Python 依赖

```bash
pip install -r requirements.txt
# 测试需要额外安装 SQLite 异步驱动
pip install aiosqlite
```

### 2.3 启动中间件

```bash
docker-compose up -d
```

启动后各中间件端口：

| 服务 | 端口 | 管理界面 |
|------|------|----------|
| PostgreSQL | 5432 | - |
| Redis | 6379 | - |
| RabbitMQ | 5672 | http://localhost:15672 (tickets/tickets123) |

验证中间件状态：

```bash
docker-compose ps
```

### 2.4 环境配置

默认配置可直接使用开发环境。如需修改，在项目根目录创建 `.env` 文件：

```env
TICKETS_DB_HOST=localhost
TICKETS_DB_PORT=5432
TICKETS_DB_USER=tickets
TICKETS_DB_PASSWORD=tickets123
TICKETS_DB_NAME=tickets

TICKETS_REDIS_HOST=localhost
TICKETS_REDIS_PORT=6379

TICKETS_MQ_HOST=localhost
TICKETS_MQ_PORT=5672
TICKETS_MQ_USER=tickets
TICKETS_MQ_PASSWORD=tickets123

TICKETS_JWT_SECRET=your-production-secret-key
TICKETS_JWT_EXPIRE_MINUTES=60
TICKETS_PAYMENT_TIMEOUT_MINUTES=15
```

### 2.5 启动各微服务

每个服务独立启动，建议使用不同终端窗口：

```bash
# 用户服务
uvicorn services.user_service.app:app --host 0.0.0.0 --port 8001 --reload

# 活动服务
uvicorn services.event_service.app:app --host 0.0.0.0 --port 8002 --reload

# 抢票服务
uvicorn services.ticket_service.app:app --host 0.0.0.0 --port 8003 --reload

# 订单服务
uvicorn services.order_service.app:app --host 0.0.0.0 --port 8004 --reload

# 支付服务
uvicorn services.payment_service.app:app --host 0.0.0.0 --port 8005 --reload

# 通知服务
uvicorn services.notify_service.app:app --host 0.0.0.0 --port 8006 --reload
```

每个服务启动后可通过 Swagger UI 查看接口文档：

- 用户服务: http://localhost:8001/docs
- 活动服务: http://localhost:8002/docs
- 抢票服务: http://localhost:8003/docs
- 订单服务: http://localhost:8004/docs
- 支付服务: http://localhost:8005/docs

---

## 3. 运行测试

### 3.1 运行全部测试

```bash
python3 -m pytest -v
```

### 3.2 运行单个服务测试

```bash
# 用户服务测试
python3 -m pytest services/user_service/tests/ -v

# 抢票服务测试
python3 -m pytest services/ticket_service/tests/ -v

# 集成测试
python3 -m pytest tests/integration/ -v
```

### 3.3 运行测试并生成覆盖率报告

```bash
python3 -m pytest --cov=services --cov-report=html -v
```

### 3.4 运行压力测试

需要先启动所有服务和中间件：

```bash
# 启动 Locust Web 界面
locust -f tests/load/locustfile.py --host=http://localhost:8003

# 无界面模式（100用户，每秒增加10用户，运行60秒）
locust -f tests/load/locustfile.py --host=http://localhost:8003 \
    --headless -u 100 -r 10 --run-time 60s
```

Locust Web 界面: http://localhost:8089

---

## 4. 项目目录结构

```
tickets/
├── .cursorrules                 # 项目规则配置
├── .env                         # 环境变量（需自行创建）
├── conftest.py                  # pytest 全局配置和 fixtures
├── pytest.ini                   # pytest 配置
├── requirements.txt             # Python 依赖
├── docker-compose.yml           # 中间件编排
├── document/                    # 文档目录
│   ├── architecture.md          #   架构设计文档
│   ├── api-design.md            #   API 接口文档
│   ├── requirements.md          #   需求文档
│   ├── user-guide.md            #   使用说明
│   └── operation-flow.md        #   操作流程
├── services/                    # 微服务源码
│   ├── common/                  #   公共模块
│   │   ├── config.py            #     配置管理
│   │   ├── database.py          #     数据库连接
│   │   ├── redis_client.py      #     Redis 客户端
│   │   ├── mq_client.py         #     RabbitMQ 客户端
│   │   ├── models/              #     ORM 数据模型
│   │   ├── schemas/             #     Pydantic 请求/响应模型
│   │   ├── middleware/          #     中间件（认证、限流）
│   │   └── utils/               #     工具函数
│   ├── user_service/            #   用户服务
│   ├── event_service/           #   活动服务
│   ├── ticket_service/          #   抢票服务（核心）
│   │   └── lua_scripts/         #     Redis Lua 脚本
│   ├── order_service/           #   订单服务
│   ├── payment_service/         #   支付服务
│   └── notify_service/          #   通知服务
└── tests/                       # 测试目录
    ├── integration/             #   集成测试
    └── load/                    #   压力测试
```

---

## 5. 常见问题

### Q: 测试不需要启动中间件吗？

不需要。单元测试和集成测试使用 SQLite 内存数据库 + Mock Redis/MQ，无需任何外部依赖。

### Q: 如何只运行不依赖中间件的测试？

```bash
python3 -m pytest -v  # 所有测试默认都不依赖中间件
```

### Q: 如何修改支付超时时间？

在 `.env` 文件中设置 `TICKETS_PAYMENT_TIMEOUT_MINUTES=30`（默认 15 分钟）。

### Q: 密码忘记了怎么办？

当前版本未实现密码重置功能，需直接操作数据库更新 `password_hash` 字段。

### Q: 如何查看 RabbitMQ 消息队列状态？

访问 http://localhost:15672，使用 tickets/tickets123 登录管理界面。

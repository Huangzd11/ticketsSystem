"""
压力测试: 使用 Locust 模拟高并发抢票场景

启动方式:
    locust -f tests/load/locustfile.py --host=http://localhost:8000

需要先启动所有服务和中间件。
"""

import random
from locust import HttpUser, task, between


class TicketGrabUser(HttpUser):
    """模拟抢票用户"""
    wait_time = between(0.1, 0.5)

    def on_start(self):
        """注册并登录获取 token"""
        suffix = random.randint(100000, 999999)
        self.username = f"load_user_{suffix}"
        self.phone = f"138{suffix:08d}"[:11]

        # 注册
        self.client.post("/api/users/register", json={
            "username": self.username,
            "phone": self.phone,
            "password": "loadtest123",
        })

        # 登录
        resp = self.client.post("/api/users/login", json={
            "username": self.username,
            "password": "loadtest123",
        })
        if resp.status_code == 200:
            self.token = resp.json()["access_token"]
            self.headers = {"Authorization": f"Bearer {self.token}"}
        else:
            self.headers = {}

    @task(10)
    def grab_ticket(self):
        """抢票（最高频操作）"""
        self.client.post(
            "/api/tickets/grab",
            json={"event_id": 1, "ticket_type_id": 1, "quantity": 1},
            headers=self.headers,
        )

    @task(3)
    def list_events(self):
        """查看活动列表"""
        self.client.get("/api/events/")

    @task(2)
    def list_orders(self):
        """查看我的订单"""
        self.client.get("/api/orders/", headers=self.headers)

    @task(1)
    def check_status(self):
        """查询抢票状态"""
        self.client.get(
            "/api/tickets/status/1/1",
            headers=self.headers,
        )

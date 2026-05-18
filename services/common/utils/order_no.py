"""订单号生成器"""

import time
import random


def generate_order_no() -> str:
    """生成唯一订单号: 时间戳(毫秒) + 6位随机数"""
    ts = int(time.time() * 1000)
    rand = random.randint(100000, 999999)
    return f"{ts}{rand}"

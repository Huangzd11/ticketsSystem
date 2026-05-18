import logging
import warnings

from pydantic_settings import BaseSettings
from pydantic import model_validator
from functools import lru_cache

logger = logging.getLogger(__name__)

_INSECURE_DEFAULTS = {"dev-secret-change-in-production", "tickets123"}


class Settings(BaseSettings):
    """全局配置，通过环境变量或 .env 文件加载"""

    # PostgreSQL
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "tickets"
    db_password: str = "tickets123"
    db_name: str = "tickets"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    # RabbitMQ
    mq_host: str = "localhost"
    mq_port: int = 5672
    mq_user: str = "tickets"
    mq_password: str = "tickets123"

    @property
    def mq_url(self) -> str:
        return f"amqp://{self.mq_user}:{self.mq_password}@{self.mq_host}:{self.mq_port}/"

    # JWT
    jwt_secret: str = "dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    # 业务配置
    payment_timeout_minutes: int = 15

    model_config = {"env_prefix": "TICKETS_", "env_file": ".env"}

    @model_validator(mode="after")
    def _warn_insecure_defaults(self):
        """检测不安全的默认配置，在非测试环境下发出警告"""
        secrets = {"jwt_secret": self.jwt_secret, "db_password": self.db_password, "mq_password": self.mq_password}
        for name, value in secrets.items():
            if value in _INSECURE_DEFAULTS:
                warnings.warn(
                    f"[安全警告] {name} 使用了默认值，请通过环境变量 TICKETS_{name.upper()} 设置安全密钥",
                    stacklevel=2,
                )
        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()

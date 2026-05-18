from pydantic_settings import BaseSettings
from functools import lru_cache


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


@lru_cache()
def get_settings() -> Settings:
    return Settings()

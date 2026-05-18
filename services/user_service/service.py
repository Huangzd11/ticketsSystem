from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.user import User
from services.common.utils.security import hash_password, verify_password
from services.common.middleware.auth import create_access_token


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def register(
        self, username: str, phone: str, password: str,
        real_name: str | None = None, id_card: str | None = None,
    ) -> User:
        """用户注册"""
        # 检查用户名重复
        existing = await self.session.execute(
            select(User).where(User.username == username)
        )
        if existing.scalar_one_or_none():
            raise ValueError("用户名已存在")

        # 检查手机号重复
        existing = await self.session.execute(
            select(User).where(User.phone == phone)
        )
        if existing.scalar_one_or_none():
            raise ValueError("手机号已注册")

        user = User(
            username=username,
            phone=phone,
            password_hash=hash_password(password),
            real_name=real_name,
            id_card=id_card,
            status=1,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def login(self, username: str, password: str) -> str:
        """用户登录，返回 JWT Token"""
        result = await self.session.execute(
            select(User).where(User.username == username)
        )
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.password_hash):
            raise ValueError("用户名或密码错误")

        if user.status == 0:
            raise ValueError("账户已被禁用")

        return create_access_token({
            "user_id": user.id, "username": user.username, "role": user.role,
        })

    async def get_user_by_id(self, user_id: int) -> User | None:
        """根据 ID 获取用户"""
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

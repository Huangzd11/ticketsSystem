"""用户服务单元测试 - TDD: 先写测试再实现"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.user import User
from services.user_service.service import UserService


class TestUserRegister:
    """注册功能测试"""

    async def test_register_success(self, db_session: AsyncSession):
        svc = UserService(db_session)
        user = await svc.register(
            username="testuser",
            phone="13800138000",
            password="password123",
        )
        assert user.id is not None
        assert user.username == "testuser"
        assert user.phone == "13800138000"
        assert user.password_hash != "password123"  # 密码应被哈希
        assert user.status == 1

    async def test_register_duplicate_username(self, db_session: AsyncSession):
        svc = UserService(db_session)
        await svc.register(
            username="testuser", phone="13800138000", password="pass123"
        )
        with pytest.raises(ValueError, match="用户名已存在"):
            await svc.register(
                username="testuser", phone="13800138001", password="pass123"
            )

    async def test_register_duplicate_phone(self, db_session: AsyncSession):
        svc = UserService(db_session)
        await svc.register(
            username="user1", phone="13800138000", password="pass123"
        )
        with pytest.raises(ValueError, match="手机号已注册"):
            await svc.register(
                username="user2", phone="13800138000", password="pass123"
            )


class TestUserLogin:
    """登录功能测试"""

    async def test_login_success(self, db_session: AsyncSession):
        svc = UserService(db_session)
        await svc.register(
            username="testuser", phone="13800138000", password="pass123"
        )
        token = await svc.login(username="testuser", password="pass123")
        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 0

    async def test_login_wrong_password(self, db_session: AsyncSession):
        svc = UserService(db_session)
        await svc.register(
            username="testuser", phone="13800138000", password="pass123"
        )
        with pytest.raises(ValueError, match="用户名或密码错误"):
            await svc.login(username="testuser", password="wrongpass")

    async def test_login_user_not_found(self, db_session: AsyncSession):
        svc = UserService(db_session)
        with pytest.raises(ValueError, match="用户名或密码错误"):
            await svc.login(username="nonexist", password="pass123")

    async def test_login_disabled_user(self, db_session: AsyncSession):
        svc = UserService(db_session)
        user = await svc.register(
            username="testuser", phone="13800138000", password="pass123"
        )
        # 手动禁用用户
        user.status = 0
        db_session.add(user)
        await db_session.flush()

        with pytest.raises(ValueError, match="账户已被禁用"):
            await svc.login(username="testuser", password="pass123")


class TestGetUser:
    """获取用户信息测试"""

    async def test_get_user_by_id(self, db_session: AsyncSession):
        svc = UserService(db_session)
        created = await svc.register(
            username="testuser", phone="13800138000", password="pass123"
        )
        user = await svc.get_user_by_id(created.id)
        assert user is not None
        assert user.username == "testuser"

    async def test_get_user_not_found(self, db_session: AsyncSession):
        svc = UserService(db_session)
        user = await svc.get_user_by_id(99999)
        assert user is None

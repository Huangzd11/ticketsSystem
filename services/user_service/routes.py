from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.database import get_db
from services.common.schemas.user import (
    UserCreate, UserLogin, UserResponse, TokenResponse,
)
from services.common.middleware.auth import get_current_user_id
from services.user_service.service import UserService

router = APIRouter(prefix="/api/users", tags=["用户"])


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(body: UserCreate, db: AsyncSession = Depends(get_db)):
    svc = UserService(db)
    try:
        user = await svc.register(
            username=body.username,
            phone=body.phone,
            password=body.password,
            real_name=body.real_name,
            id_card=body.id_card,
        )
        return user
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login", response_model=TokenResponse)
async def login(body: UserLogin, db: AsyncSession = Depends(get_db)):
    svc = UserService(db)
    try:
        token = await svc.login(username=body.username, password=body.password)
        return TokenResponse(access_token=token)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.get("/me", response_model=UserResponse)
async def get_me(
    user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = UserService(db)
    user = await svc.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user

"""令牌桶限流中间件"""

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

from services.common.redis_client import get_redis

# 限流 Lua 脚本: 令牌桶算法
# KEYS[1] = 限流 key
# ARGV[1] = 最大令牌数, ARGV[2] = 补充速率(个/秒), ARGV[3] = 当前时间戳
RATE_LIMIT_SCRIPT = """
local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local bucket = redis.call('hmget', key, 'tokens', 'last_refill')
local tokens = tonumber(bucket[1])
local last_refill = tonumber(bucket[2])

if tokens == nil then
    tokens = max_tokens
    last_refill = now
end

local elapsed = now - last_refill
local new_tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

if new_tokens < 1 then
    return 0
end

new_tokens = new_tokens - 1
redis.call('hmset', key, 'tokens', new_tokens, 'last_refill', now)
redis.call('expire', key, math.ceil(max_tokens / refill_rate) + 1)
return 1
"""


class RateLimitMiddleware(BaseHTTPMiddleware):
    """基于 Redis 令牌桶的限流中间件"""

    def __init__(self, app, max_tokens: int = 10, refill_rate: float = 2.0):
        super().__init__(app)
        self.max_tokens = max_tokens
        self.refill_rate = refill_rate
        self._script_sha: str | None = None

    async def dispatch(self, request: Request, call_next):
        import time

        # 优先使用用户维度限流（从 Authorization header 提取），回退到 IP
        client_ip = request.client.host if request.client else "unknown"
        limit_key = f"rate_limit:{client_ip}"

        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            from services.common.middleware.auth import decode_access_token
            try:
                payload = decode_access_token(auth_header[7:])
                user_id = payload.get("user_id")
                if user_id:
                    limit_key = f"rate_limit:user:{user_id}"
            except HTTPException:
                pass

        try:
            rd = await get_redis()
            now = time.time()

            if self._script_sha is None:
                self._script_sha = await rd.script_load(RATE_LIMIT_SCRIPT)

            allowed = await rd.evalsha(
                self._script_sha, 1, limit_key,
                str(self.max_tokens), str(self.refill_rate), str(now),
            )

            if not allowed:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="请求过于频繁，请稍后再试",
                )
        except HTTPException:
            raise
        except Exception:
            pass  # Redis 不可用时放行，保证可用性

        return await call_next(request)

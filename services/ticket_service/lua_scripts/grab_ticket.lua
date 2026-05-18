-- 原子抢票脚本（支持限购）
-- KEYS[1]: 库存 key (stock:{event_id}:{ticket_type_id})
-- KEYS[2]: 已购用户哈希 key (purchased:{event_id}:{ticket_type_id})
-- ARGV[1]: 用户 ID
-- ARGV[2]: 购买数量
-- ARGV[3]: 每人限购数量 (max_per_user)
-- 返回: 1=成功, 0=库存不足, -1=超出限购

local quantity = tonumber(ARGV[2])
local max_per_user = tonumber(ARGV[3])

-- 检查用户已购数量
local bought = tonumber(redis.call('hget', KEYS[2], ARGV[1]) or 0) or 0
if bought + quantity > max_per_user then
    return -1
end

-- 检查库存
local stock = tonumber(redis.call('get', KEYS[1]))
if stock == nil or stock < quantity then
    return 0
end

-- 扣库存 + 记录购买数量
redis.call('decrby', KEYS[1], quantity)
redis.call('hincrby', KEYS[2], ARGV[1], quantity)
return 1

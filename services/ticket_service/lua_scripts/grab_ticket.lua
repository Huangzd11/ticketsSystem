-- 原子抢票脚本
-- KEYS[1]: 库存 key (stock:{event_id}:{ticket_type_id})
-- KEYS[2]: 已购用户集合 key (purchased:{event_id}:{ticket_type_id})
-- ARGV[1]: 用户 ID
-- ARGV[2]: 购买数量
-- 返回: 1=成功, 0=库存不足, -1=已购买

if redis.call('sismember', KEYS[2], ARGV[1]) == 1 then
    return -1
end

local stock = tonumber(redis.call('get', KEYS[1]))
if stock == nil or stock < tonumber(ARGV[2]) then
    return 0
end

redis.call('decrby', KEYS[1], ARGV[2])
redis.call('sadd', KEYS[2], ARGV[1])
return 1

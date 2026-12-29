"""
Sentinel Room Before a Login

A stranger can start sessions without ever logging in (/v1). So all of an app's sessions without a user share a fixed part of Redis (issue 70).
When it is full, blocked sessions end first (issue 78): the block itself is in Postgres and goes on, so nothing is lost, and else each newcomer would
end somebody who is typing. Then those with more than 3 strikes, then the one that would end first by itself. One with an unsettled report never does, nor one with
fewer strikes while they fade, at most a minute from its first one; when only those are left, a new visitor is refused. A session with a user isn't counted here and never ends for this.

Redis does the counting, in one script, so that two requests at once can't both take the last room:
    OPEN_ENDS   → the sessions without a user, and the answers given in them, sorted by when each ends by itself: the blocked ones before all others (BLOCKED), then STRUCK
    OPEN_HELD   → those that must stay, sorted by until when
    OPEN_SIZES  → how many bytes each takes, under "" all of them together, and under "held" those that must stay
"""

import json
from typing import Any, List

from .connection import name_of

# KEYS: ends, held, sizes. ARGV: what to do ("count" or "room"), the ID of a session or of an answer ("v1:..."), the name of the answers, the names that a
# session has with "*" for its ID (first the session itself), the name of its notes, of its lock, how long the three keys last.
# "room" also gets the bytes that the ID will have, the share, and how many it may end in this call. It answers 0 (no room, and nobody ended),
# 1 (there is room) or 2 (so many ended, and it needs more: ask again).
SCRIPT = """
local ends, held, sizes = KEYS[1], KEYS[2], KEYS[3]
local what, id, answers, names, notes, lock, lasts = ARGV[1], ARGV[2], ARGV[3], cjson.decode(ARGV[4]), ARGV[5], ARGV[6], ARGV[7]
local INDEX = 400  -- what the three keys themselves take for one ID, and two small names that are written without a count
local BLOCKED, STRUCK, OTHERS = -2e13, -1e13, 0  -- added to the time at which one ends, so each kind stands before the next
local time = redis.call('TIME')
local now = time[1] * 1000 + math.floor(time[2] / 1000)

local function keys_of(one)
    if string.find(one, ':', 1, true) then return {answers .. one} end
    local found = {}
    for i, name in ipairs(names) do found[i] = (string.gsub(name, '%*', one)) end
    return found
end

local function forget(one)
    local size = tonumber(redis.call('HGET', sizes, one) or 0)
    redis.call('ZREM', ends, one)
    local stayed = redis.call('ZREM', held, one)
    if size > 0 then
        if stayed == 1 then redis.call('HINCRBY', sizes, 'held', -size) end
        redis.call('HDEL', sizes, one)
        redis.call('HINCRBY', sizes, '', -size)
    end
end

local function place_of(one, session, last)  -- until when it must stay, and its kind
    if session.was_blocked or session.last_decision == 'BLOCK' then return 0, BLOCKED end  -- its note too: a report counts nowhere without the session
    if redis.call('EXISTS', notes .. one) == 1 then return last, OTHERS end
    local strikes = session.strikes or 0
    if strikes > 3 then return 0, STRUCK end  -- the next question is a BLOCK, or takes 3 away at most. A new session has none of them
    if strikes <= 0 then return 0, OTHERS end
    local fade, once = (session.last_strike_decay_ts or now) + math.ceil(strikes * 2) * 10000, (session.first_strike_ts or session.started_ts or 0) + 60000
    return math.min(fade, once), OTHERS  -- a question starts the first time again, nothing the second (P-165)
end

local function count(one)
    forget(one)
    local all = keys_of(one)
    local left = redis.call('PTTL', all[1])
    if left <= 0 then return end
    local last, stays, kind = now + left, 0, OTHERS
    if all[2] then
        local session = cjson.decode(redis.call('GET', all[1]))
        if not session.open then return end  -- it has a user now
        stays, kind = place_of(one, session, last)
    end
    local size = INDEX
    for _, key in ipairs(all) do size = size + (redis.call('MEMORY', 'USAGE', key) or 0) end
    if stays > now then
        redis.call('ZADD', held, stays, one)
        redis.call('HINCRBY', sizes, 'held', size)
    else
        redis.call('ZADD', ends, last + kind, one)
    end
    redis.call('HSET', sizes, one, size)
    redis.call('HINCRBY', sizes, '', size)
end

local function room(bytes, share, most)
    for _, one in ipairs(redis.call('ZRANGEBYSCORE', held, '-inf', now, 'LIMIT', 0, 100)) do count(one) end
    for _, kind in ipairs({BLOCKED, STRUCK, OTHERS}) do
        for _, one in ipairs(redis.call('ZRANGEBYSCORE', ends, kind, kind + now, 'LIMIT', 0, 100)) do count(one) end
    end
    local more = bytes + INDEX - tonumber(redis.call('HGET', sizes, id) or 0)
    if more <= 0 then return 1 end
    local over = tonumber(redis.call('HGET', sizes, '') or 0) + more - share
    if over > 0 and tonumber(redis.call('HGET', sizes, 'held') or 0) + more > share then return 0 end
    local chosen, freed, place = {}, 0, 0
    while freed < over and #chosen < most do
        local one = redis.call('ZRANGE', ends, place, place)[1]
        if not one then return 0 end  -- nobody ended yet, so a refused request costs nobody anything
        place = place + 1
        if one ~= id and redis.call('EXISTS', lock .. one) == 0 then  -- those in use now go on
            chosen[#chosen + 1] = one
            freed = freed + tonumber(redis.call('HGET', sizes, one) or 0)
        end
    end
    for _, one in ipairs(chosen) do
        redis.call('DEL', unpack(keys_of(one)))  -- first, because a full Redis lets a script go on that has made room
        forget(one)
    end
    return freed < over and 2 or 1
end

local answer = 1
if what == 'count' then count(id) else answer = room(tonumber(ARGV[8]), tonumber(ARGV[9]), tonumber(ARGV[10])) end
for _, key in ipairs(KEYS) do redis.call('EXPIRE', key, lasts) end
return answer
"""

END_AT_ONCE = 200  # sessions in one call: Redis answers nobody meanwhile. Many must end when an app is added, because then each part gets smaller
CALLS = 100


def _ask(client: Any, session_names: List[str], what: str, of: str, *more: int) -> Any:
    keys = [name_of(kind) for kind in ("OPEN_ENDS", "OPEN_HELD", "OPEN_SIZES")]
    return client.eval(SCRIPT, 3, *keys, what, of, name_of("EVAL_DEDUP", ""), json.dumps(session_names),
                       name_of("FIRST_TRIES", ""), name_of("LOCK", ""), 1800, *more)


def count_again(client: Any, session_names: List[str], of: str) -> None:
    """
    Count what this session, or this answer, takes now. Call it in the transaction that writes it (client: its pipeline).
    
    For one that has a user by now, or is gone, it ends the counting.
    """
    _ask(client, session_names, "count", of)


def make_room(client: Any, session_names: List[str], of: str, size: int, share: int) -> bool:
    """
    End sessions until `of` can take `size` bytes within the share. False: only those are left that must stay, or that are in use now.
    
    Requests at the same moment can go over the share by what they write, at most AT_ONCE of them (main.py).
    """
    for _ in range(CALLS):
        answer = _ask(client, session_names, "room", of, size, share, END_AT_ONCE)
        if answer != 2:
            return bool(answer)
    return False

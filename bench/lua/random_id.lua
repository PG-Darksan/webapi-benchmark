dofile(os.getenv("LUA_DIR") .. "/common.lua")
-- 1〜10000 のランダムな ID。負荷側の CPU を節約するため 4096 件を先に作って使い回す
local reqs, n, i = {}, 4096, 0
local seed = 0
function setup(thread) seed = seed + 1; thread:set("seed", seed) end
function init(args)
  math.randomseed(20260 + (seed or 0))
  for k = 1, n do reqs[k] = wrk.format("GET", wrk.path .. math.random(1, 10000)) end
end
function request() i = i % n + 1; return reqs[i] end

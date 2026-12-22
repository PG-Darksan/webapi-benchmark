dofile(os.getenv("LUA_DIR") .. "/common.lua")
wrk.method = "POST"
wrk.headers["Content-Type"] = "application/json"
local f = io.open(os.getenv("LUA_DIR") .. "/../order.json"); wrk.body = f:read("*a"); f:close()

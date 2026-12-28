-- K2 autoboot harness. k2run.py writes job.lua next to this file:
--   OUT, APP, SYM_PATH, TEXT_ADDR, COMMANDS
-- Commands: wait_text, wait, read_sym, key, keypost, mouse_move, mouse_button,
--           poke, snapshot, exit.
-- Non-zero: die() logs FAIL and calls machine:exit(); k2run.py checks probe.log.

local job = dofile((os.getenv("K2_JOB") or "job.lua"))
local OUT = job.OUT
local APP = job.APP
local TEXT_ADDR = job.TEXT_ADDR or 0x070000
local COLS, ROWS = 80, 60

local logf = io.open(OUT .. "/probe.log", "w")
local function log(s)
    logf:write(s, "\n")
    logf:flush()
    print(s)
end

local function mem()
    return manager.machine.devices[":maincpu"].spaces["program"]
end
local function r8(a) return mem():read_u8(a) end
local function w8(a, v) mem():write_u8(a, v & 255) end
local function r16(a) return r8(a) + r8(a + 1) * 256 end

local function fill_mem(addr, n, v)
    v = v & 255
    for i = 0, n - 1 do
        w8(addr + i, v)
        if i > 0 and (i % 4096) == 0 then
            emu.wait(0)
        end
    end
    log(string.format(
        "fill $%06X x%d = $%02X readback=$%02X mem0=$%02X mem2000=$%02X",
        addr, n, v, r8(addr), r8(0), r8(0x2000)))
end

local function dump_cpu()
    local cpu = manager.machine.devices[":maincpu"]
    if not cpu then
        log("dump: no maincpu")
        return
    end
    local st = cpu.state
    local names = {"PC", "PB", "A", "X", "Y", "S", "D", "DB", "P", "E"}
    local parts = {}
    for _, n in ipairs(names) do
        local ok, item = pcall(function() return st[n] end)
        if ok and item then
            parts[#parts + 1] = string.format("%s=%s", n, tostring(item.value))
        end
    end
    log("cpu " .. table.concat(parts, " "))
    local bytes = {}
    for i = 0, 15 do bytes[#bytes + 1] = string.format("%02X", r8(0x2000 + i)) end
    log("mem $2000 " .. table.concat(bytes, " "))
    bytes = {}
    for i = 0, 31 do bytes[#bytes + 1] = string.format("%02X", r8(TEXT_ADDR + i)) end
    log(string.format("mem $%06X %s", TEXT_ADDR, table.concat(bytes, " ")))
    bytes = {}
    for i = 0, 15 do bytes[#bytes + 1] = string.format("%02X", r8(0xF01300 + i)) end
    log("mem $F01300 " .. table.concat(bytes, " "))
    log(string.format("k2_frames=$%04X MT_CTRL=$%02X", r16(0x20F8), r8(0xF01300)))
end

local function die(msg)
    log("FAIL: " .. msg)
    pcall(dump_cpu)
    pcall(function()
        for _, scr in pairs(manager.machine.screens) do
            scr:snapshot(OUT .. "/fail.png")
            break
        end
    end)
    pcall(function() manager.machine:exit() end)
    error(msg)
end

local function snap(name)
    local path = OUT .. "/" .. name .. ".png"
    for _, scr in pairs(manager.machine.screens) do
        local err = scr:snapshot(path)
        if err then log("snapshot " .. name .. " failed: " .. tostring(err))
        else log("wrote " .. path) end
        return
    end
    log("no screen for " .. name)
end

local function screen_text()
    local t = {}
    for i = 0, COLS * ROWS - 1 do
        local ch = r8(TEXT_ADDR + i * 2)
        if ch >= 32 and ch < 127 then
            t[#t + 1] = string.char(ch)
        else
            t[#t + 1] = " "
        end
    end
    return table.concat(t)
end

local SYM = {}
if job.SYM_PATH then
    local f = io.open(job.SYM_PATH, "r")
    if f then
        for line in f:lines() do
            local bank, addr, name = line:match("^(%x%x):(%x+) (%S+)")
            if bank then
                SYM[name] = tonumber(bank, 16) * 65536 + tonumber(addr, 16)
            else
                local a, n = line:match("^al (%x+) %.(%S+)")
                if a then SYM[n] = tonumber(a, 16) end
            end
        end
        f:close()
    end
end

-- MAME names LEFT/UP/DOWN with UTF-8 arrows (UTF8_LEFT etc.); RIGHT is "RIGHT".
local KEY_ALIAS = {
    LEFT = {"LEFT", "\226\134\144", "Cursor Left"},
    RIGHT = {"RIGHT", "\226\134\146", "Cursor Right"},
    UP = {"UP", "\226\134\145", "Cursor Up"},
    DOWN = {"DOWN", "\226\134\147", "Cursor Down"},
}

local function find_key(name)
    local aliases = KEY_ALIAS[name] or {name}
    for n = 0, 7 do
        local port = manager.machine.ioport.ports[":ROW" .. n]
        if port then
            for _, want in ipairs(aliases) do
                if port.fields[want] then
                    return port.fields[want]
                end
            end
            for fname, field in pairs(port.fields) do
                if fname == name then
                    return field
                end
                -- arrows: field name may be the glyph itself
                if (name == "LEFT" or name == "RIGHT" or name == "UP" or name == "DOWN")
                    and tostring(fname):find(name, 1, true) then
                    return field
                end
            end
        end
    end
    return nil
end

local function mouse_field(name)
    local port = manager.machine.ioport.ports[":MOUSE_BUTTONS"]
        or manager.machine.ioport.ports[":mouse_buttons"]
    if not port then return nil end
    return port.fields[name] or port.fields["Left Button"] or port.fields["P1 Button 1"]
end

local function mouse_axis(which)
    local names = which == "x"
        and {":MOUSE_X", ":mouse_x", ":HOST_MOUSE_X"}
        or {":MOUSE_Y", ":mouse_y", ":HOST_MOUSE_Y"}
    for _, tag in ipairs(names) do
        local port = manager.machine.ioport.ports[tag]
        if port then
            for _, f in pairs(port.fields) do return f end
        end
    end
    return nil
end

log("harness start app=" .. tostring(APP))
local nk = manager.machine.natkeyboard
if nk then
    pcall(function() nk.in_use = true end)
    log("natkeyboard enabled")
end

if not job.skip_boot then
    emu.wait(job.boot_wait or 6)
    emu.keypost("\n")
    local enter = find_key("ENTER")
    if enter then
        enter:set_value(1)
        emu.wait(0.4)
        enter:clear_value()
    end
    emu.wait(job.prompt_wait or 2)
    for _, cmd in ipairs(job.PRE_COMMANDS or {}) do
        if cmd.op == "fill" then
            fill_mem(cmd.addr, cmd.bytes or 1, cmd.value or 0)
        elseif cmd.op == "poke" then
            w8(cmd.addr, cmd.value)
        else
            die("pre_command " .. tostring(cmd.op) .. " is not fill/poke")
        end
    end
    if APP and APP ~= "" then
        emu.keypost("/- " .. APP .. "\n")
        if enter then
            enter:set_value(1)
            emu.wait(0.4)
            enter:clear_value()
        end
        log("posted /- " .. APP)
    end
    emu.wait(job.after_load or 1)
end

for _, cmd in ipairs(job.COMMANDS or {}) do
    local op = cmd.op
    if op == "wait" then
        emu.wait(cmd.secs or 1)
    elseif op == "wait_text" then
        local want = cmd.text
        local timeout = cmd.timeout or 15
        local seen = false
        local last = ""
        for i = 1, timeout do
            emu.wait(1)
            last = screen_text()
            if last:find(want, 1, true) then
                seen = true
                log(string.format("wait_text ok t=%d '%s'", i, want))
                break
            end
            if i == 1 or i % 5 == 0 then
                log(string.format("wait_text t=%d head='%s'", i, last:sub(1, 80):gsub("%s+$", "")))
            end
        end
        if not seen then
            die("did not see '" .. want .. "'; screen='" .. last:sub(1, 160):gsub("%s+", " ") .. "'")
        end
    elseif op == "read_sym" then
        local addr = SYM[cmd.name]
        if not addr then die("missing symbol " .. tostring(cmd.name)) end
        local n = cmd.bytes or 1
        local v = 0
        for i = 0, n - 1 do
            v = v + r8(addr + i) * (256 ^ i)
        end
        log(string.format("sym %s=$%X value=$%X", cmd.name, addr, v))
        if cmd.expect ~= nil and v ~= cmd.expect then
            die(string.format("symbol %s want $%X got $%X", cmd.name, cmd.expect, v))
        end
    elseif op == "key" then
        local f = find_key(cmd.name)
        if not f then
            local names = {}
            for n = 0, 7 do
                local port = manager.machine.ioport.ports[":ROW" .. n]
                if port then
                    for fname, _ in pairs(port.fields) do
                        names[#names + 1] = string.format("ROW%d:%s", n, tostring(fname))
                    end
                end
            end
            log("keys: " .. table.concat(names, ", "))
            die("no key " .. tostring(cmd.name))
        end
        if cmd.down == false then
            f:clear_value()
        else
            f:set_value(1)
        end
        if cmd.hold then
            emu.wait(cmd.hold)
            f:clear_value()
        end
        if cmd.after then emu.wait(cmd.after) end
    elseif op == "keypost" then
        emu.keypost(cmd.text or "")
        if cmd.after then emu.wait(cmd.after) end
    elseif op == "mouse_button" then
        local f = mouse_field(cmd.name or "Left Button")
        if not f then die("mouse button field not found") end
        if cmd.down == false then f:clear_value() else f:set_value(1) end
        if cmd.hold then
            emu.wait(cmd.hold)
            f:clear_value()
        end
        if cmd.after then emu.wait(cmd.after) end
    elseif op == "mouse_move" then
        -- Absolute host mouse ports when present; otherwise poke guest coords.
        local fx, fy = mouse_axis("x"), mouse_axis("y")
        if fx and fy and fx.set_value then
            pcall(function() fx:set_value(cmd.x or 0) end)
            pcall(function() fy:set_value(cmd.y or 0) end)
        elseif cmd.sym_x and cmd.sym_y and SYM[cmd.sym_x] then
            local x, y = cmd.x or 0, cmd.y or 0
            w8(SYM[cmd.sym_x], x % 256)
            w8(SYM[cmd.sym_x] + 1, math.floor(x / 256) % 256)
            w8(SYM[cmd.sym_y], y % 256)
            w8(SYM[cmd.sym_y] + 1, math.floor(y / 256) % 256)
        else
            log("mouse_move: no axis ports; skipped")
        end
        if cmd.after then emu.wait(cmd.after) end
    elseif op == "fill" then
        fill_mem(cmd.addr, cmd.bytes or 1, cmd.value or 0)
    elseif op == "poke" then
        w8(cmd.addr, cmd.value)
    elseif op == "snapshot" then
        snap(cmd.name or "shot")
    elseif op == "exit" then
        log("harness done")
        manager.machine:exit()
        return
    else
        die("unknown command " .. tostring(op))
    end
end

log("harness done")
manager.machine:exit()

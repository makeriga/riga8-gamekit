-- fceux --loadlua fceux.lua ROM ; env RIGA8_OUT = output prefix, RIGA8_SCHED = schedule file
local out = os.getenv("RIGA8_OUT")
local f = io.open(os.getenv("RIGA8_SCHED"), "r"); local sched = f:read("*a"); f:close()
local boot = 0
while memory.readbyte(0x300) ~= 0xA5 do emu.frameadvance(); boot = boot + 1; if boot > 900 then break end end
local hits = {}
local xs = {}
for i = 0, 11 do xs[#xs + 1] = 24 + 18 * i + 4 end
for t = 1, #sched do
  joypad.set(1, { A = (sched:sub(t, t) == "1") })
  emu.frameadvance()
  if t > #sched - 2 then
    local row = {}
    for _, x in ipairs(xs) do
      local r, g, b = emu.getscreenpixel(x, 204, true)
      row[#row + 1] = (r + g + b > 60) and 1 or 0
    end
    hits[#hits + 1] = "[" .. table.concat(row, ",") .. "]"
  end
end
local hex = {}
for a = 0, 0x7FF do hex[#hex + 1] = string.format("%02x", memory.readbyte(a)) end
gui.savescreenshotas(out .. ".png")
emu.frameadvance()
local o = io.open(out .. ".json", "w")
o:write('{"emulator":"fceux","boot_frames":' .. boot .. ',"ram":"' .. table.concat(hex) .. '","sprite_hits":[' .. table.concat(hits, ",") .. ']}')
o:close()
os.exit(0)

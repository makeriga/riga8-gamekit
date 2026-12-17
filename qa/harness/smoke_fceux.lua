-- fceux --loadlua smoke_fceux.lua ROM ; env RIGA8_IN, RIGA8_OUT, RIGA8_REGION_ADR
local out = os.getenv("RIGA8_OUT")
local names = { "A", "B", "select", "start", "up", "down", "left", "right" }
local frames = 0
local ok = true
for line in io.lines(os.getenv("RIGA8_IN")) do
  local a, b = line:match("(%d+) (%d+)")
  for p, v in ipairs({ tonumber(a), tonumber(b) }) do
    local t = {}
    for i = 1, 8 do t[names[i]] = (math.floor(v / 2 ^ (8 - i)) % 2) == 1 end
    joypad.set(p, t)
  end
  emu.frameadvance()
  frames = frames + 1
end
local region = memory.readbyte(tonumber(os.getenv("RIGA8_REGION_ADR")))
gui.savescreenshotas(out .. ".png")
emu.frameadvance()
local o = io.open(out .. ".json", "w")
o:write('{"ok":true,"frames":' .. frames .. ',"region":' .. region .. '}')
o:close()
os.exit(0)

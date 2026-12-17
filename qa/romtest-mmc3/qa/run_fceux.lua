-- fceux --loadlua run_fceux.lua ROM ; env RT_OUT, RT_FRAMES. Two boots with a soft reset between.
local out, frames = os.getenv("RT_OUT"), tonumber(os.getenv("RT_FRAMES"))
local function dump(tag)
  local t = {}
  for a = 0, 0x7FF do t[#t + 1] = string.format("%02x", memory.readbyte(a)) end
  local w = {}
  for a = 0x6000, 0x7FFF do w[#w + 1] = string.format("%02x", memory.readbyte(a)) end
  local f = io.open(out .. tag .. ".txt", "w")
  f:write(table.concat(t), "\n", table.concat(w), "\n")
  f:close()
end
for i = 1, frames do emu.frameadvance() end
dump("1")
gui.savescreenshotas(out .. "1.png")
emu.frameadvance()
emu.softreset()
for i = 1, frames do emu.frameadvance() end
dump("2")
os.exit(0)

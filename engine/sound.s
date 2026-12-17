; riga8 sound v2: 4-channel music + 1 sfx driver (pulse 1, pulse 2, triangle, noise).
; Notation: tools/music.py, docs/MUSIC_GUIDE.md. API, costs, RAM: engine/README.md.
;
; Two builds (game.mk picks one): with SND_V2 the full driver; without it a lean driver for
; the v1 format only (tools/music.py writes MUSIC_V2 into music.h when a song needs v2).
; v1 data plays exactly as with the v1 C driver (same APU writes, frame by frame).
;
; Song header  v1: [spd_ntsc, spd_pal, off0..off3]           (10 bytes, offsets from the song)
;              v2: [0, 2, off0..off3, groove_off, drum_off]    (14 bytes)
;   groove: [n, ntsc speed x n, pal speed x n], speed = rows per frame * 256, one per row
;   drum:   [inst_off lo, hi, note] x 16 max
; Sfx: [apu channel] then a stream, one row per frame, offsets from the sfx start.
; Instrument (10 bytes + macros): [vol, duty, arp, pitch macro offsets (0 = none),
;   vib delay, vib depth, vib speed, release frames per step, start volume, start duty
;   ($FF = keep)]; a macro is values, then $80,loop_offset (loop) or $81 (end: the last
;   value stays). Duty 0-3, arp in semitones, pitch in period units per frame (+ = down).
; Stream bytes:
;   00-47 n len   note            80-C7 note, default length
;   50 len  rest (cut)            51 len  release (cut if the instrument has no release)
;   52 / 53 rest / release, default length
;   58-67 len  drum 0-15          68-77 drum 0-15, default length
;   E0 ctrl decay  v1 instrument (duty<<6|vol, frames per volume step)
;   E1 lo hi  instrument          E2 n  default length          E3 v  channel volume
;   E4 s  glide into the next note at s period units/frame
;   E5 f  release the next note after f frames
;   E6 lo hi  jump                E7 lo hi n t  call pattern n times, transpose t (a pattern starts with its default length)
;   E8 return                     E9 t  transpose               EA lo hi  groove (tempo)
;   EB v  track volume            EC  legato: the next note keeps the envelope
;   FD loop point                 FE jump to loop point         FF end

.importzp _region
.import popa
.ifdef MMC3
.import _bank_push, _bank_pop
.export _music_play_banked
.endif
.export _snd_init, _snd_update, _music_play, _music_stop, _sfx_play
.export _snd_fade, _snd_volume, _snd_duck, _music_busy
.export _music_row, _music_sub, _snd_note

NCH = 5
I_VD   = 4
I_VDEP = 5
I_VSPD = 6
I_REL  = 7
I_VOL0 = 8
I_DUTY0 = 9

.segment "ZEROPAGE"
sp_:    .res 2          ; stream pointer
fin:    .res 2          ; period being built
apu:    .res 1          ; APU channel 0-3
t0:     .res 1
t1:     .res 1
t2:     .res 1
t3:     .res 1
.ifdef SND_V2
ip:     .res 2          ; instrument pointer
pn:     .res 1          ; note after arpeggio
busy:   .res 1          ; tick: something still changes the period / volume next frame
.endif

.segment "BSS"
ptr_lo: .res NCH
ptr_hi: .res NCH
left:   .res NCH        ; rows left of the current event
loop_lo: .res NCH       ; v1 loop point
loop_hi: .res NCH
_snd_note: .res NCH     ; current note, $FF = silent (QA bots read it)
ctrl:   .res NCH        ; duty<<6 | v1 volume
decay:  .res NCH        ; v1 decay
dc:     .res NCH        ; v1 decay counter / v2 release counter
vol:    .res NCH        ; envelope volume 0-15
new:    .res NCH        ; write the period high byte
inst_hi: .res NCH       ; instrument of the sounding note (hi 0 = v1 ctrl/decay)
chvol:  .res NCH        ; channel volume 0-15
tvol:   .res NCH        ; track volume 0-15
eff:    .res NCH        ; resulting scale for the envelope (v2 build: << 4, its vtab row)
.ifdef SND_V2
ret_lo: .res NCH        ; pattern call
ret_hi: .res NCH
pat_lo: .res NCH
pat_hi: .res NCH
rep:    .res NCH
tr:     .res NCH        ; transpose now (base + call)
trb:    .res NCH        ; base transpose
dlen:   .res NCH        ; default length
cnote:  .res NCH        ; note for the pitch (stays while releasing)
inst_lo: .res NCH
sel_lo: .res NCH        ; selected instrument
sel_hi: .res NCH
mi_v:   .res NCH        ; macro positions (offset in the instrument, 0 = none)
mi_d:   .res NCH
mi_a:   .res NCH
mi_p:   .res NCH
on:     .res NCH        ; v2 note sounding (also while releasing)
rel:    .res NCH        ; releasing
per_lo: .res NCH        ; glide position
per_hi: .res NCH
porta:  .res NCH        ; glide speed of this note
pnext:  .res NCH
cut:    .res NCH        ; frames until release
cnext:  .res NCH
legato: .res NCH
pacc_lo: .res NCH       ; pitch envelope sum
pacc_hi: .res NCH
vib_t:  .res NCH        ; vibrato delay left
vib_ph: .res NCH        ; vibrato phase 0-63
vib_sh: .res NCH        ; octave + 1 of the note (vibrato depth scale)
lasthi: .res NCH
actv:   .res NCH        ; 0 = vol and ctrl stay (tick skips the timers and volume / duty macros)
actp:   .res NCH        ; 0 = finl/finh stay (tick skips the arpeggio, pitch, glide, vibrato)
finl:   .res NCH        ; period (noise: period index | mode) of the last tick
finh:   .res NCH
vtab:   .res 256        ; vtab[e << 4 | v] = v * (e + 1) >> 4 (snd_init builds it)
vibt:   .res 256        ; vibt[d << 4 | i] = sinq[i] * (d + 1): vibrato depth d (snd_init)
base_lo: .res NCH       ; song (or sfx) start: offsets are from here
base_hi: .res NCH
g_lo:   .res 1          ; groove table (speeds of the region)
g_hi:   .res 1
d_lo:   .res 1          ; drum table (right after g_lo/hi: play fills both)
d_hi:   .res 1
g_len:  .res 1          ; 0 = fixed speed
g_i:    .res 1
.endif
_music_row: .res 2
_music_sub: .res 1
m_speed: .res 1
m_on:   .res 1
roff:   .res 1          ; region * 72: period table offset
master: .res 1          ; music volume 0-15
duck:   .res 1          ; music volume limit while an sfx plays
m_now:  .res 1          ; volume in use
f_to:   .res 1          ; fade target
f_rate: .res 1          ; frames per fade step, 0 = no fade
f_cnt:  .res 1
.ifdef MMC3
m_bank: .res 1
.endif

; in DATA like the v1 C driver's, so games keep the same RAM layout (bots read it)
.segment "DATA"
sfx_to: .byte $FF       ; APU channel the sfx borrows, $FF = none

.segment "CODE"

; ---------------------------------------------------------------- API
_snd_init:
.ifdef SND_V2
  ldy #0                ; vtab: along row e the sum grows by e + 1 per column
@vt:
  tya
  and #$0F
  bne :+
  sta t0                ; row start: sum 0, t1 = e
  tya
  lsr
  lsr
  lsr
  lsr
  sta t1
: lda t0
  lsr
  lsr
  lsr
  lsr
  sta vtab,y
  lda t0
  sec
  adc t1
  sta t0
  iny
  bne @vt
  ldx #0                ; vibt: row d = row d - 1 + sinq
@vb:
  txa
  and #$0F
  tay
  lda sinq,y
  cpx #16
  bcc :+
  clc
  adc vibt-16,x
: sta vibt,x
  inx
  bne @vb
.endif
  ldx _region
  lda #0
  cpx #1
  bcc :+
  lda #72
  cpx #2
  bcc :+
  lda #144
: sta roff
  lda #$0F
  sta $4015
  lda #$08
  sta $4001
  sta $4005
  lda #0
  sta m_on
  sta f_rate
  lda #15
  sta master
  sta duck
  sta m_now
  lda #$FF
  sta sfx_to
.ifdef MMC3
  sta m_bank
.endif
  ldx #NCH-1
: jsr chan_reset
  lda #0
  sta ctrl,x
  sta ptr_hi,x
  dex
  bpl :-
  rts

; music_stop / end of stream state for channel X
chan_off:
  lda #0
  sta ptr_lo,x
  sta ptr_hi,x
  sta vol,x
.ifdef SND_V2
  sta on,x
.endif
  lda #$FF
  sta _snd_note,x
  rts

; channel X to the music_play / sfx_play defaults
chan_reset:
  lda #$FF
  sta _snd_note,x
  lda #0
  sta vol,x
  sta loop_hi,x
  sta left,x
  sta decay,x
  sta inst_hi,x
.ifdef SND_V2
  sta on,x
  sta rep,x
  sta tr,x
  sta trb,x
  sta sel_hi,x
  sta pnext,x
  sta cnext,x
  sta legato,x
  lda #1
  sta dlen,x
.endif
  lda #$BF
  sta ctrl,x
  lda #15
  sta chvol,x
  sta tvol,x
.ifdef SND_V2
  sta actv,x
  sta actp,x
.endif
  ; fall through
; eff[X] = chvol scaled by tvol and the music volume (sfx: chvol only); v2 build: << 4, the
; vtab row that write() scales the envelope volume with. Uses Y (lean build: t0, t1, t3).
calc_eff:
  lda chvol,x
  cpx #4
  beq @st
.ifdef SND_V2
  lda m_now
  asl
  asl
  asl
  asl
  ora tvol,x
  tay
  lda vtab,y            ; tvol * (m_now + 1) >> 4
  asl
  asl
  asl
  asl
  ora chvol,x
  tay
  lda vtab,y            ; chvol * (that + 1) >> 4
@st:
  asl
  asl
  asl
  asl
.else
  lda tvol,x
  ldy m_now
  jsr scale
  tay
  lda chvol,x
  jsr scale
@st:
.endif
  sta eff,x
  rts

.ifndef SND_V2
; A = a*(Y+1) >> 4, for a, Y in 0-15 (quarter squares). Uses t0, t1, t3.
scale:
  iny
  sty t0
  sta t1
  clc
  adc t0
  tay
  lda qs,y
  sta t3
  lda t1
  sec
  sbc t0
  bcs :+
  eor #$FF
  adc #1
: tay
  lda t3
  sec
  sbc qs,y
  lsr
  lsr
  lsr
  lsr
  rts
.endif

; void __fastcall__ music_play(const u8 *song)
_music_play:
  jsr play
.ifdef MMC3
  lda #$FF
  sta m_bank
.endif
  rts

.ifdef MMC3
; void __fastcall__ music_play_banked(u8 bank, const u8 *song)
_music_play_banked:
  sta sp_
  stx sp_+1
  jsr popa
  pha
  jsr _bank_push
  lda sp_
  ldx sp_+1
  jsr play
  jsr _bank_pop
  pla
  sta m_bank
  rts
.endif

play:
  sta sp_
  stx sp_+1
  lda #0
  sta f_rate
  lda #15
  sta master
  ldy #0
.ifdef SND_V2
  sty g_len
  lda (sp_),y
  bne @v1
  ldx #0
  ldy #10               ; v2 header: groove and drum tables
: lda (sp_),y
  clc
  adc sp_
  sta g_lo,x
  iny
  lda (sp_),y
  adc sp_+1
  sta g_hi,x
  iny
  inx
  inx
  cpx #4
  bne :-
  jsr groove_set
  jmp @chans
@v1:
.endif
  lda _region
  beq :+
  iny
: lda (sp_),y
  sta m_speed
@chans:
  jsr vol_now
  ldx #3
@ch:
  jsr chan_reset
.ifdef SND_V2
  lda sp_
  sta base_lo,x
  lda sp_+1
  sta base_hi,x
.endif
  txa
  asl
  tay
  iny
  iny
  lda (sp_),y           ; offsets at 2 + 2x
  sta t0
  iny
  ora (sp_),y
  beq @none
  lda t0
  clc
  adc sp_
  sta ptr_lo,x
  lda (sp_),y
  adc sp_+1
@none:
  sta ptr_hi,x
  dex
  bpl @ch
  lda #0
  sta _music_sub
  sta _music_row
  sta _music_row+1
  lda #1
  sta m_on
  ldx #0
: jsr step
  inx
  cpx #4
  bne :-
  rts

.ifdef SND_V2
; groove table at g_lo/hi: [n, ntsc x n, pal x n] -> g_len, g_lo/hi = speeds of the region
groove_set:
  lda g_lo
  sta t0
  lda g_hi
  sta t1
  ldy #0
  lda (t0),y
  sta g_len
  lda _region
  beq :+
  lda g_len             ; PAL and Dendy run at 50 fps
: sec                   ; +1 skips n
  adc g_lo
  sta g_lo
  sta t0
  bcc :+
  inc g_hi
: lda g_hi
  sta t1
  lda #0
  sta g_i
  tay
  lda (t0),y
  sta m_speed
  rts
.endif

_music_stop:
  lda #0
  sta m_on
  ldx #3
: jsr chan_off
  dex
  bpl :-
  rts

; u8 music_busy(void): nonzero while a music channel still has data
_music_busy:
  lda ptr_hi
  ora ptr_hi+1
  ora ptr_hi+2
  ora ptr_hi+3
  ldx #0
  rts

; void __fastcall__ snd_volume(u8 v): music volume 0-15 now (stops a fade)
_snd_volume:
  sta master
  lda #0
  sta f_rate
  rts

; void __fastcall__ snd_fade(u8 target, u8 frames): one volume step every `frames` frames
_snd_fade:
  sta f_rate
  sta f_cnt
  jsr popa
  sta f_to
  rts

; void __fastcall__ snd_duck(u8 v): music volume limit while an sfx plays (15 = off)
_snd_duck:
  sta duck
  rts

; void __fastcall__ sfx_play(const u8 *sfx)
_sfx_play:
  sta sp_
  stx sp_+1
  ldx sfx_to
  bmi :+
  ldy #0
  txa
  cmp (sp_),y
  beq :+
  lda #1
  sta new,x
: ldy #0
  lda (sp_),y
  sta sfx_to
  ldx #4
  jsr chan_reset
  lda sp_
.ifdef SND_V2
  sta base_lo+4
.endif
  clc
  adc #1
  sta ptr_lo+4
  lda sp_+1
.ifdef SND_V2
  sta base_hi+4
.endif
  adc #0
  sta ptr_hi+4
  jmp step

; music volume in use: fade, duck; recompute the channel scales when it changes
vol_now:
  lda master
  ldx sfx_to
  bmi :+
  cmp duck
  bcc :+
  lda duck
: cmp m_now
  beq @same
  sta m_now
  ldx #3
: jsr calc_eff
  dex
  bpl :-
@same:
  rts

; ---------------------------------------------------------------- frame
_snd_update:
  lda f_rate
  beq @nofade
  dec f_cnt
  bne @nofade
  sta f_cnt
  lda master
  cmp f_to
  beq @fdone
  bcc :+
  dec master
  bcs @nofade
: inc master
  bcc @nofade
@fdone:
  lda #0
  sta f_rate
@nofade:
  jsr vol_now
.ifdef MMC3
  lda m_bank
  cmp #$FF
  beq :+
  jsr _bank_push
:
.endif
  lda m_on
  beq @ticks
  lda _music_sub
  clc
  adc m_speed
  sta _music_sub
  bcc @ticks
  inc _music_row
  bne :+
  inc _music_row+1
:
.ifdef SND_V2
  ldy g_len
  beq @rows
  ldy g_i               ; next groove step
  iny
  cpy g_len
  bcc :+
  ldy #0
: sty g_i
  lda g_lo
  sta t0
  lda g_hi
  sta t1
  lda (t0),y
  sta m_speed
@rows:
.endif
  ldx #0
: jsr step
  inx
  cpx #4
  bne :-
@ticks:
  ldx #0
@tl:
  stx apu
  jsr tick              ; tick, then write (not on the sfx's channel); X kept
  inx
  cpx #4
  bne @tl
.ifdef MMC3
  lda m_bank
  cmp #$FF
  beq :+
  jsr _bank_pop
:
.endif
  ldx sfx_to
  bmi @done
  lda ptr_hi+4
  ora left+4
  bne @sfx
  lda #1
  sta new,x
  lda #$FF
  sta sfx_to
  cpx #2
  bne @done
  lda #$80
  sta $4008
@done:
  rts
@sfx:
  stx apu
  ldx #4
  jsr tick
  jmp step

; ---------------------------------------------------------------- rows
; advance channel X by one row
step:
  lda ptr_hi,x
  beq @r
  ldy left,x
  beq @go
  dec left,x
  beq @go
@r:
  rts
@go:
  sta sp_+1
  lda ptr_lo,x
  sta sp_
rd:
  ldy #0
next:
  lda (sp_),y
  iny
.ifdef SND_V2
  cmp #$E0
  bcc @lo
  cmp #$F0
  bcs s_loop
  cmp #$E7              ; pattern call and return: straight there
  bne :+
  jmp c_call
: cmp #$E8
  bne :+
  jmp c_ret
: sty t2                ; E0-EF: command table
  and #$0F
  asl
  tay
  lda cmdtab+1,y
  pha
  lda cmdtab,y
  pha
  ldy t2
  rts
@lo:
  cmp #$80
  bcc @lo2
  cmp #$C8
  bcc :+
  jmp chan_off
: and #$7F              ; 80-C7: note, default length
  sta t2
  lda dlen,x
  sta t0
  lda t2
  jmp note
@lo2:
.endif
  cmp #$48
  bcs :+
  jmp s_nlen
: cmp #$50
  beq s_rest
.ifdef SND_V2
  cmp #$58
  bcc :+
  jmp s_drum
: cmp #$54
  bcs stop
  ; rests 51-53: bit 0 release, bit 1 default length
  sta t2
  lda dlen,x
  lsr t2
  bcs @rel
  lsr t2
  bcs :+
  lda (sp_),y
  iny
: sta left,x
  jmp s_cut
@rel:
  lsr t2
  bcs :+
  lda (sp_),y
  iny
: sta left,x
  sty t2
  jsr release
  ldy t2
  jmp s_off
.else
  cmp #$E0
  beq c_v1
.endif
s_loop:
  cmp #$FD
  beq s_lpt
  cmp #$FE
  bne s_stop
  lda loop_hi,x
  beq s_stop
  sta sp_+1
  lda loop_lo,x
  sta sp_
  jmp rd
s_stop:
stop:
  jmp chan_off
s_lpt:
  tya
  clc
  adc sp_
  sta loop_lo,x
  lda sp_+1
  adc #0
  sta loop_hi,x
  jmp next
s_rest:
  lda (sp_),y
  iny
  sta left,x
s_cut:
  lda #0
  sta vol,x
.ifdef SND_V2
  sta on,x
.endif
s_off:
  lda #$FF
  sta _snd_note,x
  jmp done
s_nlen:
  sta t2
  lda (sp_),y
  iny
  sta t0
  lda t2
  jmp note
c_v1:
  lda (sp_),y
  iny
  sta ctrl,x
  lda (sp_),y
  iny
  sta decay,x
.ifdef SND_V2
  lda #0
  sta sel_hi,x
.endif
  jmp next

.ifdef SND_V2
s_drum:
  sec
  sbc #$58
  cmp #16
  bcc :+
  and #15
  sta t2
  lda dlen,x
  bcs @dl
: sta t2
  lda (sp_),y
  iny
@dl:
  sta t0
  jmp drum

cmdtab:
  .word c_v1-1, c_inst-1, c_dlen-1, c_chvol-1, c_porta-1, c_cut-1, c_jump-1, c_call-1
  .word c_ret-1, c_trans-1, c_groove-1, c_tvol-1, c_legato-1, stop-1, stop-1, stop-1

c_inst:
  jsr offset
  lda t0
  sta sel_lo,x
  lda t1
  sta sel_hi,x
  jmp next
c_dlen:
  lda (sp_),y
  iny
  sta dlen,x
  jmp next
c_chvol:
  lda (sp_),y
  iny
  sta chvol,x
vol_cont:
  sty t2
  jsr calc_eff
  ldy t2
  jmp next
c_tvol:
  lda (sp_),y
  iny
  sta tvol,x
  bpl vol_cont
c_porta:
  lda (sp_),y
  iny
  sta pnext,x
  jmp next
c_cut:
  lda (sp_),y
  iny
  sta cnext,x
  jmp next
c_legato:
  lda #1
  sta legato,x
  jmp next
c_trans:
  lda (sp_),y
  sta trb,x
  sta tr,x
  iny
  jmp next
c_jump:
  jsr offset
jump_t:
  lda t0
  sta sp_
  lda t1
  sta sp_+1
  jmp rd
c_call:
  jsr offset
  lda (sp_),y
  sta rep,x
  iny
  lda (sp_),y
  clc
  adc trb,x
  sta tr,x
  iny
  tya
  clc
  adc sp_
  sta ret_lo,x
  lda sp_+1
  adc #0
  sta ret_hi,x
  lda t0
  sta pat_lo,x
  lda t1
  sta pat_hi,x
pat_in:                 ; a pattern starts with its default length
  lda t0
  sta sp_
  lda t1
  sta sp_+1
  ldy #0
  lda (sp_),y
  sta dlen,x
  iny
  jmp next
c_ret:
  dec rep,x
  beq :+
  lda pat_lo,x
  sta t0
  lda pat_hi,x
  sta t1
  jmp pat_in
: lda trb,x
  sta tr,x
  lda ret_lo,x
  sta t0
  lda ret_hi,x
  sta t1
  jmp jump_t
c_groove:
  jsr offset
  lda t0
  sta g_lo
  lda t1
  sta g_hi
  sty t2
  jsr groove_set
  ldy t2
  jmp next

; t0/t1 = channel base + the 16-bit offset at the stream
offset:
  lda (sp_),y
  iny
  clc
  adc base_lo,x
  sta t0
  lda (sp_),y
  iny
  adc base_hi,x
  sta t1
  rts
.endif

; note A (before transpose), length t0
note:
.ifdef SND_V2
  clc
  adc tr,x
  sta cnote,x
.endif
  sta _snd_note,x
  lda t0
  sta left,x
.ifdef SND_V2
  lda legato,x
  beq @fresh
  lda #0
  sta legato,x
  lda on,x
  beq @fresh
  lda inst_hi,x         ; legato: keep the envelope, take the new pitch
  beq @fresh
  lda pnext,x
  sta porta,x
  lda #0
  sta pnext,x
  lda #1
  sta actp,x
  bne done
@fresh:
  lda sel_hi,x
  beq @v1
  sta inst_hi,x
  lda sel_lo,x
  sta inst_lo,x
  sty t2
  jsr start
  ldy t2
  jmp done
@v1:
.else
  lda #0
.endif
  sta inst_hi,x
  lda ctrl,x
  and #$0F
  sta vol,x
  lda decay,x
  sta dc,x
  lda #1
  sta new,x
done:
  tya
  clc
  adc sp_
  sta ptr_lo,x
  lda sp_+1
  adc #0
  sta ptr_hi,x
  rts

.ifdef SND_V2
; drum t2 (0-15), length t0: instrument and note from the song's drum table
drum:
  sty t1
  lda d_lo
  sta ip
  lda d_hi
  sta ip+1
  lda t2
  asl
  adc t2
  tay
  lda (ip),y
  clc
  adc base_lo,x
  sta inst_lo,x
  iny
  lda (ip),y
  adc base_hi,x
  sta inst_hi,x
  iny
  lda (ip),y
  sta _snd_note,x
  sta cnote,x
  lda t0
  sta left,x
  lda #0
  sta legato,x
  jsr start
  ldy t1
  jmp done

; start the instrument at inst_lo/hi for the note cnote (X kept)
start:
  lda inst_lo,x
  sta ip
  lda inst_hi,x
  sta ip+1
  ldy #0
  lda (ip),y
  sta mi_v,x
  iny
  lda (ip),y
  sta mi_d,x
  iny
  lda (ip),y
  sta mi_a,x
  iny
  lda (ip),y
  sta mi_p,x
  iny
  lda (ip),y            ; I_VD
  sta vib_t,x
  ldy #I_VOL0
  lda (ip),y
  sta vol,x
  iny
  lda (ip),y            ; I_DUTY0
  bmi :+
  lsr
  ror
  ror
  sta ctrl,x
: lda #0
  sta pacc_lo,x
  sta pacc_hi,x
  sta vib_ph,x
  sta rel,x
  lda cnext,x
  sta cut,x
  lda #0
  sta cnext,x
  lda pnext,x
  sta porta,x
  beq @hard
  lda #0
  sta pnext,x
  lda on,x
  bne @glide
@hard:
  lda #1
  sta new,x
  lda cnote,x
  clc
  adc roff
  tay
  lda plo,y
  sta per_lo,x
  lda phi,y
  sta per_hi,x
@glide:
  lda #1
  sta on,x
  sta actv,x
  sta actp,x
  ldy #I_VDEP           ; vib_sh = octave of cnote + 1 (only with vibrato)
  lda (ip),y
  beq @r
  lda cnote,x
  ldy #0
  sec
: iny
  sbc #12
  bcs :-
  tya
  sta vib_sh,x
@r:
  rts

; release channel X: start the instrument's release, or cut
release:
  lda inst_hi,x
  beq @cut
  sta ip+1
  lda inst_lo,x
  sta ip
  ldy #I_REL
  lda (ip),y
  beq @cut
  sta dc,x
  lda vol,x
  beq @cut
  lda #1
  sta rel,x
  sta actv,x
  rts
@cut:
  lda #0
  sta vol,x
  sta on,x
  rts

; ---------------------------------------------------------------- envelopes
; one macro step: A = value, busy counted; at the end marker the macro stops and goes to
; `skip`. With const, a loop of one value (vol=...,|12) stops at that value (pos 0): the
; value stays, as the loop would keep writing it, and the tick can go steady.
.macro MSTEP pos, skip, const
.local wrap, ok, okc, fin, val
  ldy pos,x
  lda (ip),y
  bpl val
  cmp #$80
  beq wrap
  cmp #$81
  beq fin
val:
  inc pos,x
  bne ok
fin:
  lda #0
  sta pos,x
  jmp skip
wrap:
.if const
  sty t3                ; the loop marker
.endif
  iny
  lda (ip),y
  sta pos,x
  tay
  lda (ip),y
  inc pos,x
.if const
  ldy pos,x             ; back at the marker: the loop is this one value
  cpy t3
  bne ok
  tay
  lda #0
  sta pos,x
  tya
  bcs okc               ; C = 1 from cpy
.endif
ok:
  inc busy
okc:
.endmacro
.endif

; envelopes of channel X for APU channel apu (X kept). v2: builds the period in fin and keeps
; it in finl/finh (noise: the period index | mode in finl). Two halves, each skipped while
; nothing in it would change: actv = 0 when no timer, release, volume or duty macro runs
; (vol and ctrl stay), actp = 0 when no arpeggio, pitch macro, glide or vibrato runs (finl/finh
; stay). start / release / a legato note set them again.
tick:
  lda inst_hi,x
.ifdef SND_V2
  bne tk_v2
.endif
  lda decay,x           ; v1: one volume step every `decay` frames
  beq tk_r
  lda vol,x
  beq tk_r
  dec dc,x
  bne tk_r
  dec vol,x
  lda decay,x
  sta dc,x
tk_r:
  jmp tk_out
.ifdef SND_V2
tk_v2:
  sta ip+1
  lda on,x
  beq tk_r
  lda inst_lo,x
  sta ip
  lda actv,x
  bne :+
  jmp tk_arp0
: ldy #0
  sty busy
  lda cut,x
  beq tk_vol
  inc busy
  dec cut,x
  bne tk_vol
  jsr release
  lda on,x
  beq tk_r
tk_vol:
  lda rel,x
  beq tk_env
  inc busy
  dec dc,x
  bne tk_duty
  ldy #I_REL
  lda (ip),y
  sta dc,x
  dec vol,x
  bne tk_duty
  lda #0
  sta on,x
  jmp tk_out
tk_env:
  lda mi_v,x
  beq tk_duty
  MSTEP mi_v, tk_duty, 1
  sta vol,x
tk_duty:
  lda mi_d,x
  beq tk_vdone
  MSTEP mi_d, tk_vdone, 0
  lsr
  ror
  ror
  sta ctrl,x
tk_vdone:
  lda busy
  sta actv,x
tk_arp0:
  lda actp,x
  bne :+
  jmp tk_out
: ldy #0
  sty busy
tk_arp:
  lda cnote,x
  sta pn
  lda mi_a,x
  beq tk_pit
  MSTEP mi_a, tk_pit, 0
  clc
  adc pn
  sta pn
tk_pit:
  lda mi_p,x
  beq tk_per
  MSTEP mi_p, tk_per, 0
  ldy #0
  cmp #$80
  bcc :+
  dey
: clc
  adc pacc_lo,x
  sta pacc_lo,x
  tya
  adc pacc_hi,x
  sta pacc_hi,x
tk_per:
  lda apu
  cmp #3
  bne :+
  lda cnote,x           ; noise: arpeggio moves the period index, keeps the mode bit
  and #$10
  sta t0
  lda pn
  and #$0F
  ora t0
  sta finl,x
  lda busy
  sta actp,x
  jmp tk_out
: lda porta,x
  bne tk_glide
  lda pn
  cmp #72
  bcc :+
  lda #71
  clc
: adc roff
  tay
  lda plo,y
  sta fin
  lda phi,y
  sta fin+1
  jmp tk_vib
tk_glide:
  inc busy
  lda cnote,x           ; move per toward the note's period by porta
  clc
  adc roff
  tay
  lda per_lo,x
  cmp plo,y
  lda per_hi,x
  sbc phi,y
  bcs tk_down
  lda per_lo,x          ; per < target: add
  adc porta,x
  sta per_lo,x
  bcc :+
  inc per_hi,x
: cmp plo,y
  lda per_hi,x
  sbc phi,y
  bcc tk_gset
  bcs tk_gtgt
tk_down:
  lda per_lo,x
  sbc porta,x           ; C = 1 here
  sta per_lo,x
  bcs :+
  dec per_hi,x
: cmp plo,y
  lda per_hi,x
  sbc phi,y
  bcs tk_gset
tk_gtgt:
  lda plo,y
  sta per_lo,x
  lda phi,y
  sta per_hi,x
tk_gset:
  lda per_lo,x
  sta fin
  lda per_hi,x
  sta fin+1
tk_vib:
  ldy #I_VDEP
  lda (ip),y
  beq tk_pacc
  inc busy
  asl
  asl
  asl
  asl
  sta t2                ; depth << 4: vibt row
  lda vib_t,x
  beq :+
  dec vib_t,x
  bpl tk_pacc
: ldy #I_VSPD
  lda (ip),y
  clc
  adc vib_ph,x
  and #63
  sta vib_ph,x
  and #31
  cmp #16
  bcc :+
  eor #31
: ora t2
  tay
  lda vibt,y            ; sinq * (depth + 1), 0-240
  ldy vib_sh,x
: lsr
  dey
  bne :-
  ldy vib_ph,x
  cpy #32
  bcs tk_vadd
  sta t0                ; first half: period down (pitch up)
  lda fin
  sec
  sbc t0
  sta fin
  bcs tk_pacc
  dec fin+1
  bcc tk_pacc
tk_vadd:
  clc
  adc fin
  sta fin
  bcc tk_pacc
  inc fin+1
tk_pacc:
  lda busy
  sta actp,x
  lda pacc_hi,x
  ora pacc_lo,x
  beq tk_done
  lda fin
  clc
  adc pacc_lo,x
  sta fin
  lda fin+1
  adc pacc_hi,x
  bpl :+
  lda #0
  sta fin
: cmp #8
  bcc :+
  lda #$FF
  sta fin
  lda #7
: sta fin+1
tk_done:
  lda fin
  sta finl,x
  lda fin+1
  sta finh,x
  jmp tk_out
.endif

; ---------------------------------------------------------------- APU
; output volume: envelope volume scaled by the channel's eff (v2: one vtab lookup)
.macro VSCALE
.ifdef SND_V2
  lda vol,x
  ora eff,x
  tay
  lda vtab,y
.else
.local s
  lda vol,x
  ldy eff,x
  cpy #15
  beq s
  jsr scale
s:
.endif
.endmacro

tk_out:                 ; tick goes on to write, except on the APU channel the sfx has
  cpx sfx_to
  bne write
  rts

; write data channel X to APU channel apu
write:
  VSCALE
  sta t1                ; output volume
.ifdef SND_V2
  lda inst_hi,x
  beq w_v1
  lda apu
  cmp #2
  beq wv_tri
  bcs wv_noise
  asl
  asl
  tay
  lda ctrl,x
  and #$C0
  ora #$30
  ora t1
  sta $4000,y
  lda on,x
  beq w_clr
wv_hi:
  lda finl,x
  sta $4002,y
  lda finh,x
  cmp lasthi,x
  bne :+
  lda new,x
  beq w_r
  lda finh,x
: sta lasthi,x
  sta $4003,y           ; Y = 0, 4, 8
w_clr:
  lda #0
  sta new,x
w_r:
  rts
wv_tri:
  lda on,x
  beq :+
  lda t1
  bne :++
: jmp w_toff
: lda #$FF
  sta $4008
  ldy #8
  bne wv_hi
wv_noise:
  lda #$30
  ora t1
  sta $400C
  lda on,x
  beq w_clr
  lda finl,x
  jmp w_noise
.endif

; v1 instrument: the v1 driver's writes
w_v1:
  lda apu
  cmp #2
  beq wl_tri
  bcs wl_noise
  asl
  asl
  tay
  lda ctrl,x
  and #$C0
  ora #$30
  ora t1
  sta $4000,y
  lda _snd_note,x
  cmp #$FF
  beq wl_clr
  jsr period
  lda fin
  sta $4002,y
  lda new,x
  beq wl_clr
  lda fin+1
  sta $4003,y
  bcs wl_clr
wl_tri:
  lda _snd_note,x
  cmp #$FF
  beq wl_toff
  lda ptr_hi,x
  beq wl_toff
  lda eff,x
  bne :+
wl_toff:
  jmp w_toff
: lda #$FF
  sta $4008
  lda _snd_note,x
  jsr period
  lda fin
  sta $400A
  lda new,x
  beq wl_clr
  lda fin+1
  sta $400B
  bcs wl_clr
wl_noise:
  lda #$30
  ora t1
  sta $400C
  lda _snd_note,x
  cmp #$FF
  beq wl_clr
w_noise:
  pha                   ; $400E = period | mode << 7
  and #$0F
  sta t0
  pla
  and #$10
  asl
  asl
  asl
  ora t0
  sta $400E
  lda new,x
  beq wl_clr
  lda #0
  sta $400F
wl_clr:
  lda #0
  sta new,x
  rts
w_toff:
  lda #$80
  sta $4008
  bne wl_clr

; fin = period of note A; keeps Y, sets C
period:
  sty t0
  clc
  adc roff
  tay
  lda plo,y
  sta fin
  lda phi,y
  sta fin+1
  ldy t0
  sec
  rts

.segment "RODATA"
.ifndef SND_V2
qs:   .byte 0,0,1,2,4,6,9,12,16,20,25,30,36,42,49,56,64,72,81,90,100,110,121,132,144,156,169,182,196,210,225,240
.else
sinq: .byte 1,2,4,5,6,8,9,10,11,12,13,14,14,15,15,15
.endif
; pulse periods C2..B7 per region (tools/gen_notes.py values; triangle sounds an octave lower)
plo:
  .byte 173,77,243,157,76,0,184,116,52,248,191,137,86,38,249,206,166,128,92,58,26,251,223,196   ; NTSC
  .byte 171,147,124,103,82,63,45,28,12,253,239,225,213,201,189,179,169,159,150,142,134,126,119,112
  .byte 106,100,94,89,84,79,75,70,66,63,59,56,52,49,47,44,41,39,37,35,33,31,29,27
  .byte 52,219,134,55,236,165,98,35,232,176,123,73,25,237,195,155,117,82,49,17,243,215,189,164   ; PAL
  .byte 140,118,97,77,58,41,24,8,249,235,222,209,198,186,176,166,157,148,139,132,124,117,110,104
  .byte 98,93,87,82,78,73,69,65,62,58,55,52,49,46,43,41,38,36,34,32,30,29,27,25
  .byte 158,63,229,144,64,245,173,106,43,239,182,129,78,31,242,200,160,122,86,53,21,247,219,192   ; Dendy
  .byte 167,143,120,99,79,60,43,26,10,251,237,223,211,199,188,177,167,158,149,140,132,125,118,111
  .byte 105,99,93,88,83,78,74,70,66,62,58,55,52,49,46,44,41,39,36,34,32,30,29,27
phi:
  .byte 6,6,5,5,5,5,4,4,4,3,3,3,3,3,2,2,2,2,2,2,2,1,1,1   ; NTSC
  .byte 1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 6,5,5,5,4,4,4,4,3,3,3,3,3,2,2,2,2,2,2,2,1,1,1,1   ; PAL
  .byte 1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 6,6,5,5,5,4,4,4,4,3,3,3,3,3,2,2,2,2,2,2,2,1,1,1   ; Dendy
  .byte 1,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
  .byte 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0

; riga8 MMC3 profile (PROFILE = mmc3): PRG/CHR banking, scanline IRQ splits, WRAM.
; Included by riga8.s when assembled with -D MMC3. C API in riga8.h, layout in mmc3.cfg.
;
; Mapper register use (only this file writes $8000-$FFFF):
;   R0/R1 BG 2 KB banks, R2-R5 sprite 1 KB banks: written by the NMI from chr_bank[] every frame
;   R6 = $8000 window (bank_cur), switched by main code only
;   R7 = HOME_BANK at $A000, set once in reset_stub
; Main code only ever selects R6, so the NMI/IRQ restore $8000 to 6 after touching R0-R5
; and a bank switch interrupted between its two writes still lands in R6.

PRG_BANKS = 32
HOME_BANK = PRG_BANKS - 3
IRQ_MAX   = 4                   ; keep in sync with riga8.h
IRQ_LAST_LINE = 232             ; riga8.h too
SEL_PRG   = 6                   ; $8000 value: PRG mode 0, CHR mode 0 (BG 2K at $0000), select R6

.export _banked_tramp, _banked_call, _bank_push, _bank_pop, _bank_set
.export _chr_page, _chr_bank, _set_mirroring, _irq_fired
.exportzp _bank_cur
.export _spl_n, _spl_delta, _spl_nt, _spl_y, _spl_x, _spl_lo, _spl_chr, _spl_line
.export _irq_clear, _irq_split, _irq_split_chr, _irq_split_scroll
.importzp tmp4, ptr4
.import incsp3

.segment "ZEROPAGE"
_bank_cur:  .res 1              ; bank mapped at $8000
bank_sp:    .res 1              ; bank_push depth
tramp_a:    .res 1
irq_idx:    .res 1              ; next split to apply
irq_left:   .res 1              ; splits not yet fired this frame
irq_next:   .res 1              ; latch for the split after the current one
irq_hits:   .res 1
_irq_fired: .res 1              ; splits that fired during the last frame (QA)

.segment "BSS"
bank_stack: .res 16             ; bank_push nesting (the music driver uses one level)
_chr_bank:  .res 6              ; R0..R5 shadows in 1 KB units
; split lists: pending (built by irq_split, patched by games: see riga8.h) and active (used
; by the IRQ, copied from pending by the NMI after a finished frame), same layout
pend:
_spl_n:     .res 1
_spl_delta: .res IRQ_MAX + 2  ; [0] latch from vblank, [i] = line[i] - line[i-1] - 1
_spl_nt:    .res IRQ_MAX      ; first $2006 write: nametable << 2
_spl_y:     .res IRQ_MAX
_spl_x:     .res IRQ_MAX
_spl_lo:    .res IRQ_MAX      ; second $2006 write
_spl_chr:   .res IRQ_MAX      ; BG slot 1 bank at the split, $FF = keep
SPLIT_BYTES = * - pend
_spl_line:  .res IRQ_MAX      ; builder only
act:          .res SPLIT_BYTES
act_n     = act
act_delta = act + (_spl_delta - pend)
act_nt    = act + (_spl_nt - pend)
act_y     = act + (_spl_y - pend)
act_x     = act + (_spl_x - pend)
act_lo    = act + (_spl_lo - pend)
act_chr   = act + (_spl_chr - pend)

; Power-on: only $E000-$FFFF is known to be mapped, so the stub sits next to the vectors.
.segment "RESET"
reset_stub:
  sei
  sta $E000                     ; IRQ off
  ldx #SEL_PRG
  stx $8000                     ; PRG mode 0: $C000 = second-last bank (fixed)
  ldx #0
  stx $8001                     ; $8000 = bank 0
  ldx #7
  stx $8000
  ldx #HOME_BANK
  stx $8001                     ; $A000 = home bank, never switched again
  jmp reset

.segment "CODE"

; called from reset after RAM is cleared, before NMIs are enabled
mmc3_init:
  lda #$80
  sta $A001                     ; WRAM on, writable
  lda #(MIRRORING ^ 1)          ; $A000: 0 = vertical, 1 = horizontal
  sta $A000
  lda #SEL_PRG
  sta $8000
  lda #0
  sta _bank_cur
  sta bank_sp
  rts

; after zerobss: CHR page 0
mmc3_init2:
  lda #0
  jsr _chr_page
  lda #$FF
  ldx #IRQ_MAX - 1
: sta _spl_chr,x
  dex
  bpl :-
  rts

; NMI tail (rendering on or off): CHR banks, then re-arm the split IRQ for the next frame
nmi_mmc3:
  ldx #5
: stx $8000
  lda _chr_bank,x
  sta $8001
  dex
  bpl :-
  lda #SEL_PRG
  sta $8000
  sta $E000                     ; ack + disable
  lda irq_hits
  sta _irq_fired
  lda #0
  sta irq_hits
  lda _ppu_mask
  and #$18
  beq @off                      ; no rendering = no scanline counter
  lda split_copy
  beq @arm
  ldx #SPLIT_BYTES - 1
: lda pend,x
  sta act,x
  dex
  bpl :-
  lda #0
  sta split_copy
@arm:
  lda act_n
  sta irq_left
  beq @off
  lda act_delta
  sta $C000                     ; same value to latch and $C001: real MMC3 ignores the
  sta $C001                     ; $C001 value, jsnes-style cores load it as the latch
  lda act_delta + 1
  sta irq_next
  lda #0
  sta irq_idx
  sta $E001
@off:
  rts

; split IRQ: re-arm for the next split first (must beat the next scanline), then scroll
irq:
  pha
  sta $E000                     ; ack + disable
  dec irq_left
  beq @last
  lda irq_next
  sta $C000
  sta $C001
  sta $E001
@last:
  txa
  pha
  inc irq_hits
  ldx irq_idx
  bit $2002                     ; reset the $2005/$2006 toggle
  lda act_nt,x
  sta $2006
  lda act_y,x
  sta $2005
  lda act_x,x
  sta $2005
  lda act_lo,x
  sta $2006
  lda act_chr,x
  cmp #$FF
  beq @nochr
  lda #1
  sta $8000
  lda act_chr,x
  sta $8001
  lda #SEL_PRG
  sta $8000
@nochr:
  lda act_delta + 2,x
  sta irq_next
  inx
  stx irq_idx
  pla
  tax
  pla
  rti

; A = bank -> $8000 window. Keeps X and Y.
_bank_set:
  sta _bank_cur
  lda #SEL_PRG
  sta $8000
  lda _bank_cur
  sta $8001
  rts

; cc65 wrapped-call target (#pragma wrapped-call / BANKED(n) in riga8.h):
; tmp4 = bank, ptr4 = function, A/X = fastcall argument. Returns A/X/sreg untouched.
_banked_tramp:
  sta tramp_a
  lda _bank_cur
  pha
  lda tmp4
  jsr _bank_set
  lda tramp_a
  jsr @go
  sta tramp_a
  pla
  jsr _bank_set
  lda tramp_a
  rts
@go:
  jmp (ptr4)

; void __fastcall__ banked_call(u8 bank, void (*fn)(void))
_banked_call:
  sta ptr4
  stx ptr4+1
  ldy #0
  lda (sp),y
  sta tmp4
  inc sp
  bne :+
  inc sp+1
: jmp _banked_tramp

; void __fastcall__ bank_push(u8 bank): map a data bank from home code (max 15 deep)
_bank_push:
  ldx bank_sp
  tay
  lda _bank_cur
  sta bank_stack,x
  inc bank_sp
  tya
  jmp _bank_set

; void bank_pop(void)
_bank_pop:
  dec bank_sp
  ldx bank_sp
  lda bank_stack,x
  jmp _bank_set

; void __fastcall__ chr_page(u8 page): BG $0000/$0800 and sprites $1000-$1C00 from one 8 KB page
_chr_page:
  asl a
  asl a
  asl a
  sta tramp_a
  ldx #5
: lda chr_offs,x
  ora tramp_a
  sta _chr_bank,x
  dex
  bpl :-
  rts
chr_offs: .byte 0, 2, 4, 5, 6, 7

; ---- split list builder (C API in riga8.h; ~150 cycles per call) ----

; void irq_clear(void)
_irq_clear:
  lda #0
  sta _spl_n
  rts

; void __fastcall__ irq_split(u8 line, u16 x, u16 y)   C stack: x lo, x hi, line; A/X = y
_irq_split:
  jsr spl_scroll                ; tmp1 = nametable bits, ptr1 = fine y
  ldy #2
  lda (sp),y
  beq @drop                     ; lines 1..IRQ_LAST_LINE
  cmp #IRQ_LAST_LINE + 1
  bcs @drop
  sta tramp_a
  ldx _spl_n
  cpx #IRQ_MAX
  bcs @drop
  txa
  beq @first
  lda tramp_a
  sec
  sbc _spl_line - 1,x           ; increasing and at least 8 lines apart
  bcc @drop
  cmp #8
  bcc @drop
  sbc #1                        ; (carry set) latch = line - previous - 1
  sta _spl_delta,x
  bcs @add
@first:
  lda tramp_a
  sta _spl_delta                ; latch reloaded in vblank: the first split's line
@add:
  lda tramp_a
  sta _spl_line,x
  lda #$FF
  sta _spl_chr,x
  jsr spl_put
  inc _spl_n
@drop:
  jmp incsp3

; void __fastcall__ irq_split_scroll(u8 i, u16 x, u16 y): re-point split i (< spl_n) to (x, y)
_irq_split_scroll:
  jsr spl_scroll
  ldy #2
  lda (sp),y
  cmp _spl_n
  bcs :+
  tax
  jsr spl_put
: jmp incsp3

; A/X = y -> tmp1 = $2006 nametable byte (x >= 256: 4, y >= 240: 8), ptr1 = y % 240 (8 bits)
spl_scroll:
  ldy #0
  cpx #0                        ; always sets carry
  bne @low
  cmp #240
  bcc @up
@low:
  sbc #240                      ; (carry set) low byte of y - 240, as the C version did
  ldy #8
@up:
  sta ptr1
  sty tmp1
  ldy #1
  lda (sp),y                    ; x hi
  lsr a
  bcc :+
  lda tmp1
  ora #4
  sta tmp1
: rts

; X = split index: store tmp1 / ptr1 and x (C stack) as the split's $2006/$2005 values
spl_put:
  lda tmp1
  sta _spl_nt,x
  lda ptr1
  sta _spl_y,x
  and #$F8
  asl a
  asl a
  sta ptr1+1
  ldy #0
  lda (sp),y                    ; x lo
  sta _spl_x,x
  lsr a
  lsr a
  lsr a
  ora ptr1+1
  sta _spl_lo,x
  rts

; void __fastcall__ irq_split_chr(u8 bank): the last added split also maps BG slot 1
_irq_split_chr:
  ldx _spl_n
  beq :+
  sta _spl_chr - 1,x
: rts

; void __fastcall__ set_mirroring(u8 m): MIRROR_VERTICAL 0 / MIRROR_HORIZONTAL 1
_set_mirroring:
  sta $A000
  rts

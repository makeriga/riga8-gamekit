; riga8 runtime: reset/NMI, region detection, VRAM update queue, OAM, pads, RNG.
; C API in riga8.h. Every game links this file unchanged.

.export __STARTUP__ : absolute = 1
.import _main, zerobss, copydata
.importzp sp
.import __CHR_FILE__

.include "rng.s"
.include "bag.s"
.include "input.s"

.ifndef MIRRORING
MIRRORING = 1                 ; 1 = vertical (horizontal scrolling), 0 = horizontal
.endif

.ifdef MMC3
.ifndef CHR_KB
CHR_KB = 128
.endif
.segment "HEADER"
  .byte "NES", $1A, PRG_BANKS / 2, CHR_KB / 8, $40 | $02 | MIRRORING, $00  ; mapper 4, battery WRAM
  .res 8, 0
.else
.segment "HEADER"
  .byte "NES", $1A, 2, 1, MIRRORING, $00
  .res 8, 0
.endif

OAM_BUF  = $0200
VRAM_BUF = $0100              ; bottom of the CPU stack page; stack never gets this deep

.segment "ZEROPAGE"
_frame:      .res 2
_region:     .res 1           ; 0 NTSC, 1 PAL, 2 Dendy
_fps:        .res 1           ; 60 or 50
_ppu_ctrl:   .res 1
_ppu_mask:   .res 1
_scroll_x:   .res 1
_scroll_y:   .res 1
_oam_pos:    .res 1
_vram_len:   .res 1
_pad:        .res 4
_pad_new:    .res 4
nmi_done:    .res 1
frame_ready: .res 1           ; set by ppu_wait_nmi: OAM + VRAM queue are complete
ptr1:        .res 2
tmp1:        .res 1
.ifdef MMC3
split_copy:  .res 1           ; NMI: frame complete, take the pending split list (mmc3.s)
.endif
.exportzp _frame, _region, _fps, _ppu_ctrl, _ppu_mask, _scroll_x, _scroll_y
.exportzp _oam_pos, _vram_len, _pad, _pad_new

.export _ppu_wait_nmi, _ppu_off, _ppu_on, _vram_adr, _vram_put, _vram_fill
.export _vram_write, _pal_all, _oam_clear, _oam_spr, _oam_hide_rest
.export _buf_put, _buf_write, _pad_poll, _pad_poll4, _rand8, _rand_below
.export _set_seed, _bag_next7, _split_x, _vram_read_flush

.segment "STARTUP"
reset:
  sei
  cld
  ldx #$40
  stx $4017
  ldx #$FF
  txs
  inx
  stx $2000
  stx $2001
  stx $4010
  bit $2002
: bit $2002
  bpl :-
  txa
: sta $00,x
  sta $0100,x
  sta $0300,x
  sta $0400,x
  sta $0500,x
  sta $0600,x
  sta $0700,x
  lda #$FF
  sta OAM_BUF,x
  lda #0
  inx
  bne :-
: bit $2002
  bpl :-
.ifdef MMC3
  jsr mmc3_init
.endif
  lda #$FF
  sta VRAM_BUF
  lda #<$0800
  sta sp
  lda #>$0800
  sta sp+1
  jsr zerobss
  jsr copydata
.ifdef MMC3
  jsr mmc3_init2
.endif
  lda #$88                      ; NMI on, BG table 0, sprites table 1
  sta _ppu_ctrl
  sta $2000
  jsr detect_region
  lda #$E1                      ; fixed seed; games mix in frame count at "press start"
  sta rng_seed
  lda #$AC
  sta rng_seed+1
  jsr bag_init
.ifdef MMC3
  cli                           ; mapper IRQ is only enabled while splits are set
.endif
  jmp _main

; count 11-cycle loops between NMIs: NTSC $0A.., PAL $0B.., Dendy $0C..
detect_region:
  ldx #0
  ldy #0
  lda _frame
: cmp _frame
  beq :-
  lda _frame
@count:
  inx
  bne :+
  iny
: cmp _frame
  beq @count
  tya
  sec
  sbc #$0A
  cmp #3
  bcc :+
  lda #0
: sta _region
  ldx #60
  cmp #0
  beq :+
  ldx #50
: stx _fps
  rts

nmi:
  pha
  txa
  pha
  tya
  pha
  lda _ppu_mask
  and #$18
  beq @skip                     ; rendering off: main code owns the PPU
  lda frame_ready
  beq @scroll                   ; lag frame: queue is half-built, leave it alone
  lda #0
  sta frame_ready
  sta $2003
  lda #>OAM_BUF
  sta $4014
.ifdef MMC3
  lda #1
  sta split_copy
.endif
  ldx #0
@vram:
  lda VRAM_BUF,x                ; [hi, lo, len, bytes...], hi=$FF ends
  cmp #$FF
  beq @vdone
  sta $2006
  lda VRAM_BUF+1,x
  sta $2006
  ldy VRAM_BUF+2,x
  inx
  inx
  inx
: lda VRAM_BUF,x
  sta $2007
  inx
  dey
  bne :-
  beq @vram
@vdone:
  lda #$FF
  sta VRAM_BUF
  lda #0
  sta _vram_len
@scroll:
  lda _ppu_ctrl
  sta $2000
  lda _scroll_x
  sta $2005
  lda _scroll_y
  sta $2005
@skip:
  lda _ppu_mask
  sta $2001
.ifdef MMC3
  jsr nmi_mmc3
.endif
  inc _frame
  bne :+
  inc _frame+1
: lda #1
  sta nmi_done
  pla
  tay
  pla
  tax
  pla
.ifndef MMC3
irq:
.endif
  rti

.segment "CODE"

; void ppu_wait_nmi(void): marks this frame's OAM/VRAM queue complete, waits for NMI
_ppu_wait_nmi:
  lda #1
  sta frame_ready
  lda #0
  sta nmi_done
: lda nmi_done
  beq :-
  rts

; void ppu_off(void): waits for vblank, then disables rendering
_ppu_off:
  lda _ppu_mask
  and #%11100111
  sta _ppu_mask
  jmp _ppu_wait_nmi

; void ppu_on(void): enables BG+sprites at next vblank
_ppu_on:
  lda _ppu_mask
  ora #%00011110
  sta _ppu_mask
  jmp _ppu_wait_nmi

; void __fastcall__ vram_adr(unsigned adr)  (rendering off only)
_vram_adr:
  stx $2006
  sta $2006
  rts

; void __fastcall__ vram_put(unsigned char b)
_vram_put:
  sta $2007
  rts

; void __fastcall__ vram_fill(unsigned char b, unsigned len)  -- b on C stack
_vram_fill:
  sta ptr1
  stx ptr1+1
  ldy #0
  lda (sp),y
  inc sp
  bne :+
  inc sp+1
: ldx ptr1+1
  beq @low
@page:
  ldy #0
: sta $2007
  dey
  bne :-
  dex
  bne @page
@low:
  ldy ptr1
  beq @done
: sta $2007
  dey
  bne :-
@done:
  rts

; void __fastcall__ vram_write(const unsigned char *src, unsigned char len)  -- len 0 = 256
_vram_write:
  sta tmp1
  ldy #0
  lda (sp),y
  sta ptr1
  iny
  lda (sp),y
  sta ptr1+1
  lda sp
  clc
  adc #2
  sta sp
  bcc :+
  inc sp+1
: ldy #0
: lda (ptr1),y
  sta $2007
  iny
  cpy tmp1
  bne :-
  rts

; void __fastcall__ pal_all(const unsigned char *pal32)  (rendering off only)
_pal_all:
  sta ptr1
  stx ptr1+1
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldy #0
: lda (ptr1),y
  sta $2007
  iny
  cpy #32
  bne :-
  rts

; void oam_clear(void)
_oam_clear:
  lda #$FF
  ldx #0
: sta OAM_BUF,x
  inx
  inx
  inx
  inx
  bne :-
  stx _oam_pos
  rts

; void oam_hide_rest(void): hides sprites from oam_pos to the end
_oam_hide_rest:
  ldx _oam_pos
  beq @done
  cpx #$FF                      ; all 64 used
  beq @done
  lda #$FF
: sta OAM_BUF,x
  inx
  inx
  inx
  inx
  bne :-
@done:
  rts

; void __fastcall__ oam_spr(unsigned char x, unsigned char y, unsigned char tile, unsigned char attr)
; Writes at oam_pos and advances. Silently drops sprites past 64.
_oam_spr:
  sta tmp1                      ; attr
  ldx _oam_pos
  cpx #$FF
  beq @full
  ldy #0
  lda (sp),y                    ; tile
  sta OAM_BUF+1,x
  iny
  lda (sp),y                    ; y
  sta OAM_BUF,x
  iny
  lda (sp),y                    ; x
  sta OAM_BUF+3,x
  lda tmp1
  sta OAM_BUF+2,x
  txa
  clc
  adc #4
  bne :+
  lda #$FF                      ; mark full after the 64th sprite
: sta _oam_pos
@full:
  lda sp
  clc
  adc #3
  sta sp
  bcc :+
  inc sp+1
: rts

; void __fastcall__ buf_put(unsigned adr, unsigned char b): queue one byte for next NMI
_buf_put:
  sta tmp1
  ldy #0
  lda (sp),y
  sta ptr1
  iny
  lda (sp),y
  sta ptr1+1
  lda sp
  clc
  adc #2
  sta sp
  bcc :+
  inc sp+1
: ldx _vram_len
  lda ptr1+1
  sta VRAM_BUF,x
  lda ptr1
  sta VRAM_BUF+1,x
  lda #1
  sta VRAM_BUF+2,x
  lda tmp1
  sta VRAM_BUF+3,x
  lda #$FF
  sta VRAM_BUF+4,x
  txa
  clc
  adc #4
  sta _vram_len
  rts

; void __fastcall__ buf_write(unsigned adr, const unsigned char *src, unsigned char len)
; Keep the total queued per frame under ~64 bytes so the NMI fits in vblank.
_buf_write:
  sta tmp1                      ; len
  ldy #0
  lda (sp),y
  sta ptr1
  iny
  lda (sp),y
  sta ptr1+1                    ; src
  ldx _vram_len
  iny
  lda (sp),y
  sta VRAM_BUF+1,x              ; adr lo
  iny
  lda (sp),y
  sta VRAM_BUF,x                ; adr hi
  lda tmp1
  sta VRAM_BUF+2,x
  lda sp
  clc
  adc #4
  sta sp
  bcc :+
  inc sp+1
: ldy #0
: lda (ptr1),y
  sta VRAM_BUF+3,x
  inx
  iny
  cpy tmp1
  bne :-
  inx
  inx
  inx
  lda #$FF
  sta VRAM_BUF,x
  stx _vram_len
  rts

; void vram_read_flush(void): drop anything queued (use after ppu_off)
_vram_read_flush:
  lda #$FF
  sta VRAM_BUF
  lda #0
  sta _vram_len
  rts

; unsigned char pad_poll(void): reads pads 1+2 into pad[0..1]/pad_new[0..1], returns pad[0]
_pad_poll:
  jsr read_pads
  lda pad
  sta _pad
  lda pad+1
  sta _pad+1
  lda pad_new
  sta _pad_new
  lda pad_new+1
  sta _pad_new+1
  lda _pad
  ldx #0
  rts

; unsigned char pad_poll4(void): Four Score read; returns 1 if the adapter signature matched.
; Without an adapter it falls back to pads 1+2 and returns 0.
_pad_poll4:
  lda #1
  sta $4016
  lda #0
  sta $4016
  ldx #0
@port:
  lda #0
  sta ptr1
  sta ptr1+1
  sta tmp1
  ldy #24
@bit:
  lda $4016,x
  lsr a
  rol tmp1
  rol ptr1+1
  rol ptr1
  dey
  bne @bit
  ; ptr1 = pad (x), ptr1+1 = pad (x+2), tmp1 = signature
  lda ptr1
  sta pad_raw,x
  lda ptr1+1
  sta pad_last,x
  lda tmp1
  sta VRAM_BUF+$7E,x            ; scratch: last two bytes of the VRAM page
  inx
  cpx #2
  bne @port
  lda VRAM_BUF+$7E
  cmp #$10                      ; port 1 signature 0001 0000
  bne @none
  lda VRAM_BUF+$7F
  cmp #$20                      ; port 2 signature 0010 0000
  bne @none
  ; pad_raw,pad_last are adjacent: P1 P2 P3 P4
  ldx #3
@store:
  lda _pad,x
  eor #$FF
  and pad_raw,x
  sta _pad_new,x
  lda pad_raw,x
  sta _pad,x
  dex
  bpl @store
  lda #1
  ldx #0
  rts
@none:
  jsr _pad_poll
  lda #0
  sta _pad+2
  sta _pad+3
  sta _pad_new+2
  sta _pad_new+3
  ldx #0
  rts

; unsigned char rand8(void)
_rand8:
  jsr rng_next
  ldx #0
  rts

; unsigned char __fastcall__ rand_below(unsigned char n)  -- unbiased, n in 1..128
_rand_below:
  jsr rng_below
  ldx #0
  rts

; void __fastcall__ set_seed(unsigned s)  -- 0 is replaced by $ACE1
_set_seed:
  sta rng_seed
  stx rng_seed+1
  ora rng_seed+1
  bne :+
  lda #$E1
  sta rng_seed
  lda #$AC
  sta rng_seed+1
: rts

; unsigned char bag_next7(void)
_bag_next7:
  jsr bag_next
  ldx #0
  rts

; void __fastcall__ split_x(unsigned char x)
; Needs sprite 0 placed over an opaque BG pixel. Waits for the hit, then sets X scroll.
; Gives up after ~1 frame per wait if the hit never comes (sprite 0 hidden/misplaced).
_split_x:
  sta tmp1
  ldx #0
  ldy #0
@clear:
  bit $2002
  bvc @wait
  dex
  bne @clear
  dey
  bne @clear
  rts
@wait:
  ldx #0
  ldy #12                       ; 12*256 iterations of 11 cycles ~ 1 frame
@hit:
  bit $2002
  bvs @set
  dex
  bne @hit
  dey
  bne @hit
  rts
@set:
  lda tmp1
  sta $2005
  lda #0
  sta $2005
  rts

.ifdef MMC3
.include "mmc3.s"
.endif

.segment "VECTORS"
.ifdef MMC3
  .addr nmi, reset_stub, irq
.else
  .addr nmi, reset, irq
.endif

; riga8 engine: controller reading + turbo detection
; Bits after read: A=$80 B=$40 Select=$20 Start=$10 Up=$08 Down=$04 Left=$02 Right=$01

BTN_A = $80

; A press-rate at or above this many edges per window counts as a turbo controller.
; Humans top out around 12-15 taps/s; a 30 Hz turbo gives 30.
TURBO_THRESHOLD = 20
TURBO_WINDOW    = 60          ; frames; use 50 on PAL/Dendy timing
TURBO_WINDOWS   = 8           ; how many windows the QA cart records

.segment "ZEROPAGE"
pad:        .res 2            ; held
pad_new:    .res 2            ; pressed this frame
pad_raw:    .res 2
pad_last:   .res 2
turbo_frame: .res 1
turbo_edges: .res 1
turbo_win:   .res 1
turbo_flags: .res 1
turbo_last:  .res 1           ; edges in the last finished window

.segment "BSS"
win_edges:  .res TURBO_WINDOWS

.segment "CODE"

; Reads both pads, re-reading until two reads agree (DPCM DMA can corrupt a read).
read_pads:
  jsr read_raw
@again:
  lda pad_raw
  sta pad_last
  lda pad_raw+1
  sta pad_last+1
  jsr read_raw
  lda pad_raw
  cmp pad_last
  bne @again
  lda pad_raw+1
  cmp pad_last+1
  bne @again
  ldx #1
: lda pad,x
  eor #$FF
  and pad_raw,x
  sta pad_new,x
  lda pad_raw,x
  sta pad,x
  dex
  bpl :-
  rts

read_raw:
  lda #1
  sta $4016
  sta pad_raw+1       ; ring counter: the 1 reaches carry after 8 bits
  lsr a
  sta $4016
@loop:
  lda $4016
  and #$03            ; bit 1 = Famicom expansion pad
  cmp #1
  rol pad_raw
  lda $4017
  and #$03
  cmp #1
  rol pad_raw+1
  bcc @loop
  rts

; Call once per frame after read_pads. Counts P1 A edges per window.
turbo_tick:
  lda pad_new
  and #BTN_A
  beq :+
  inc turbo_edges
: inc turbo_frame
  lda turbo_frame
  cmp #TURBO_WINDOW
  bne @done
  lda turbo_edges
  sta turbo_last
  ldx turbo_win
  cpx #TURBO_WINDOWS
  bcs @reset
  sta win_edges,x
  cmp #TURBO_THRESHOLD
  bcc :+
  lda bitmask,x
  ora turbo_flags
  sta turbo_flags
: inc turbo_win
@reset:
  lda #0
  sta turbo_frame
  sta turbo_edges
@done:
  rts

bitmask: .byte $01, $02, $04, $08, $10, $20, $40, $80

; riga8 engine: 7-bag randomizer (Fisher-Yates over rng_below)
; A new bag never starts with the item the previous bag ended with, so the same
; item never comes twice in a row.

BAG_SIZE = 7

.segment "ZEROPAGE"
bag_pos:   .res 1
bag_i:     .res 1
bag_last:  .res 1

.segment "BSS"
bag_buf:   .res BAG_SIZE

.segment "CODE"

bag_init:
  lda #BAG_SIZE
  sta bag_pos
  lda #$FF
  sta bag_last
  rts

; out: A = next item 0..BAG_SIZE-1. clobbers X, Y.
bag_next:
  lda bag_pos
  cmp #BAG_SIZE
  bcc :+
  jsr bag_fill
  lda #0
  sta bag_pos
: ldx bag_pos
  inc bag_pos
  lda bag_buf,x
  sta bag_last
  rts

bag_fill:
  ldx #BAG_SIZE-1
: txa
  sta bag_buf,x
  dex
  bpl :-
  ldx #BAG_SIZE-1
@shuffle:
  stx bag_i
  txa
  clc
  adc #1
  jsr rng_below       ; j in [0, i]
  tay
  ldx bag_i
  lda bag_buf,x
  pha
  lda bag_buf,y
  sta bag_buf,x
  pla
  sta bag_buf,y
  dex
  bne @shuffle
  lda bag_buf                   ; avoid a repeat across the bag boundary
  cmp bag_last
  bne :+
  ldx bag_buf+BAG_SIZE-1
  sta bag_buf+BAG_SIZE-1
  stx bag_buf
: rts

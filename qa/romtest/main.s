; riga8 QA cart: runs the shared engine self-tests, shows results and the game menu,
; and exposes everything in RAM so qa/harness can compare emulators.
;
; RAM results (see qa/harness/check.py):
;   $0300 ready ($A5)        $0301 region 0=NTSC 1=PAL 2=Dendy 3=?
;   $0302/3 region loop count hi/lo
;   $0304/5 RNG period lo/hi (expect $FFFF)
;   $0306 valid 7-bags (expect 10)   $0307 score tests bitmask (expect 7)
;   $0308/9 frames since ready lo/hi
;   $0400-$04FF 256 rng_next bytes from seed $ACE1
;   $0500-$0545 70 bag_next pieces from seed $ACE1
;   $0580-$058D 7x16-bit histogram of 7000 rng_below(7)
;   $0600-$0605 score after the overflow test (expect 999999)
;   $0700... engine BSS (win_edges = per-window P1 A edge counts)

.segment "HEADER"
  .byte "NES", $1A, 1, 1, $00, $00
  .res 8, 0

.segment "ZEROPAGE"
nmis:      .res 1
frame:     .res 2
oddframe:  .res 1
ptr:       .res 2
tmp:       .res 2
render_on: .res 1

.include "../../engine/rng.s"
.include "../../engine/bag.s"
.include "../../engine/score.s"
.include "../../engine/input.s"

R_READY    = $0300
R_REGION   = $0301
R_REGCNT   = $0302
R_PERIOD   = $0304
R_BAGS     = $0306
R_SCORE    = $0307
R_FRAMES   = $0308
R_RNG      = $0400
R_BAGSEQ   = $0500
R_HIST     = $0580
R_SCORECPY = $0600

OAM        = $0200
FLICKER_N  = 12

.segment "CODE"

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
  sta $0200,x
  lda #0
  inx
  bne :-
: bit $2002
  bpl :-

  jsr load_palette
  jsr clear_nametable
  lda #$80
  sta $2000                 ; NMI on, rendering off
  jsr detect_region
  jsr test_rng
  jsr test_bag
  jsr test_hist
  jsr test_score
  lda #0
  sta $2000                 ; NMI off while we draw
  jsr draw_screen
  lda #$A5
  sta R_READY
  lda #0
  sta frame
  sta frame+1
  bit $2002
: bit $2002
  bpl :-
  lda #$88                  ; NMI on, sprites from pattern table 1
  sta $2000
  lda #$1E
  sta $2001
  inc render_on

main_loop:
  lda nmis
: cmp nmis
  beq :-
  jsr read_pads
  jsr turbo_tick
  jsr build_flicker_oam
  inc frame
  bne :+
  inc frame+1
: lda frame
  sta R_FRAMES
  lda frame+1
  sta R_FRAMES+1
  jmp main_loop

nmi:
  pha
  txa
  pha
  tya
  pha
  inc nmis
  lda render_on
  beq @out
  lda #0
  sta $2003
  lda #>OAM
  sta $4014
  ; live turbo readout: row 26, digits at col 14, flag at col 25
  lda #$23
  sta $2006
  lda #$4E
  sta $2006
  lda turbo_last
  jsr put_dec2
  lda #$23
  sta $2006
  lda #$59
  sta $2006
  lda turbo_last
  cmp #TURBO_THRESHOLD
  lda #'N'
  bcc :+
  lda #'Y'
: sta $2007
  lda #0
  sta $2005
  sta $2005
  lda #$88
  sta $2000
@out:
  pla
  tay
  pla
  tax
  pla
irq:
  rti

; A = 0..99 -> two decimal tiles at the current PPU address
put_dec2:
  ldx #'0'
: cmp #10
  bcc :+
  sbc #10
  inx
  bne :-
: stx $2007
  ora #'0'
  sta $2007
  rts

; ---- region: count 11-cycle loops between two NMIs ----
; NTSC ~2707 ($0A..), PAL ~3022 ($0B..), Dendy ~3224 ($0C..)
detect_region:
  ldx #0
  ldy #0
  lda nmis
: cmp nmis
  beq :-
  lda nmis
@count:
  inx
  bne :+
  iny
: cmp nmis
  beq @count
  sty R_REGCNT
  stx R_REGCNT+1
  tya
  sec
  sbc #$0A
  cmp #3
  bcc :+
  lda #3
: sta R_REGION
  rts

; ---- RNG: 256-byte stream + full period ----
test_rng:
  jsr seed_ace1
  ldx #0
: jsr rng_next
  sta R_RNG,x
  inx
  bne :-
  jsr seed_ace1
  lda #0
  sta tmp
  sta tmp+1
@period:
  jsr rng_next
  inc tmp
  bne :+
  inc tmp+1
  beq @done                 ; wrapped: no repeat within 65536 steps
: lda rng_seed
  cmp #$E1
  bne @period
  lda rng_seed+1
  cmp #$AC
  bne @period
@done:
  lda tmp
  sta R_PERIOD
  lda tmp+1
  sta R_PERIOD+1
  rts

seed_ace1:
  lda #$E1
  sta rng_seed
  lda #$AC
  sta rng_seed+1
  rts

; ---- 7-bag: 10 bags, count bags that are permutations ----
test_bag:
  jsr seed_ace1
  jsr bag_init
  ldx #0
: stx tmp
  jsr bag_next
  ldx tmp
  sta R_BAGSEQ,x
  inx
  cpx #70
  bne :-
  lda #0
  sta R_BAGS
  ldy #0                    ; y = bag start
@bag:
  lda #0
  sta tmp                   ; seen bitmask
  ldx #7
@item:
  lda R_BAGSEQ,y
  cmp #7
  bcs @next_item
  sty tmp+1
  tay
  lda bitmask,y
  ldy tmp+1
  ora tmp
  sta tmp
@next_item:
  iny
  dex
  bne @item
  lda tmp
  cmp #$7F
  bne :+
  inc R_BAGS
: cpy #70
  bne @bag
  rts

; ---- histogram of 7000 rng_below(7) ----
test_hist:
  jsr seed_ace1
  lda #<7000
  sta ptr
  lda #>7000
  sta ptr+1
@loop:
  lda #7
  jsr rng_below
  asl a
  tax
  inc R_HIST,x
  bne :+
  inc R_HIST+1,x
: lda ptr
  bne :+
  dec ptr+1
: dec ptr
  lda ptr
  ora ptr+1
  bne @loop
  rts

; ---- score: carry chain, plain add, overflow clamp ----
test_score:
  lda #0
  sta R_SCORE
  ; 000999 + 000001 = 001000
  ldx #0
  ldy #0
  jsr score_load
  ldx #18
  jsr score_check
  ; 012345 + 054321 = 066666
  ldx #6
  ldy #6
  jsr score_load
  ldx #24
  jsr score_check
  ; 999990 + 000050 = 999999 (clamp, not 000040)
  ldx #12
  ldy #12
  jsr score_load
  ldx #30
  jsr score_check
  ldx #5
: lda score,x
  sta R_SCORECPY,x
  dex
  bpl :-
  rts

; x = offset of start score in score_cases, y = same offset (addend follows at +36)
score_load:
  ldy #0
: lda score_cases,x
  sta score,y
  lda score_cases+36,x
  sta add_digits,y
  inx
  iny
  cpy #6
  bne :-
  jmp score_add

; x = offset of expected result; shifts R_SCORE left and sets bit 0 on match
score_check:
  ldy #0
  asl R_SCORE
: lda score_cases,x
  cmp score,y
  bne @bad
  inx
  iny
  cpy #6
  bne :-
  inc R_SCORE
@bad:
  rts

; ---- sprites: 12 on one line, order reversed every other frame ----
build_flicker_oam:
  lda oddframe
  eor #1
  sta oddframe
  ldx #0                    ; OAM offset
  ldy #0                    ; sprite index
@loop:
  lda oddframe
  beq :+
  tya
  eor #$FF
  clc
  adc #FLICKER_N            ; index = 11 - y
  jmp :++
: tya
: sta tmp
  lda #200
  sta OAM,x
  lda #$01
  sta OAM+1,x
  lda tmp
  and #3
  sta OAM+2,x
  lda tmp                   ; x = 24 + i*18
  asl a
  sta tmp+1
  asl a
  asl a
  asl a
  clc
  adc tmp+1
  adc #24
  sta OAM+3,x
  inx
  inx
  inx
  inx
  iny
  cpy #FLICKER_N
  bne @loop
  rts

; ---- screen ----
load_palette:
  lda #$3F
  sta $2006
  lda #$00
  sta $2006
  ldx #0
: lda palette,x
  sta $2007
  inx
  cpx #32
  bne :-
  rts

clear_nametable:
  lda #$20
  sta $2006
  lda #$00
  sta $2006
  ldx #0
  ldy #4
  lda #0
: sta $2007
  inx
  bne :-
  dey
  bne :-
  rts

; ptr -> zero-terminated string, A/X = PPU address hi/lo
print_at:
  sta $2006
  stx $2006
  ldy #0
: lda (ptr),y
  beq :+
  sta $2007
  iny
  bne :-
: rts

.macro PRINT row, col, label
  lda #<label
  sta ptr
  lda #>label
  sta ptr+1
  lda #>($2000 + row*32 + col)
  ldx #<($2000 + row*32 + col)
  jsr print_at
.endmacro

draw_screen:
  PRINT 2, 4, s_title
  PRINT 4, 2, s_region
  lda R_REGION
  asl a
  asl a
  asl a
  clc
  adc #<s_regions
  sta ptr
  lda #0
  adc #>s_regions
  sta ptr+1
  lda #$20
  ldx #$8A
  jsr print_at

  PRINT 5, 2, s_rng
  lda R_PERIOD
  and R_PERIOD+1
  cmp #$FF
  jsr verdict_at_cursor
  PRINT 6, 2, s_bag
  lda R_BAGS
  cmp #10
  jsr verdict_eq
  PRINT 7, 2, s_score
  lda R_SCORE
  cmp #7
  jsr verdict_eq

  ; game menu
  ldx #0
@title:
  stx tmp
  lda title_lo,x
  sta ptr
  lda title_hi,x
  sta ptr+1
  txa                       ; row 10 + x -> PPU $2142 + x*32
  lsr a
  lsr a
  lsr a
  clc
  adc #$21
  sta tmp+1
  txa
  asl a
  asl a
  asl a
  asl a
  asl a
  clc
  adc #$42
  tax
  lda tmp+1
  adc #0
  jsr print_at
  ldx tmp
  inx
  cpx #10
  bne @title

  PRINT 26, 2, s_turbo
  rts

; Z flag set -> PASS else FAIL, printed right after the current text
verdict_at_cursor:
verdict_eq:
  beq :+
  lda #<s_fail
  ldx #>s_fail
  jmp :++
: lda #<s_pass
  ldx #>s_pass
: sta ptr
  stx ptr+1
  ldy #0
: lda (ptr),y
  beq :+
  sta $2007
  iny
  bne :-
: rts

.segment "RODATA"
palette:
  .byte $0F,$00,$10,$30, $0F,$06,$16,$30, $0F,$0A,$2A,$30, $0F,$02,$12,$30
  .byte $0F,$16,$16,$16, $0F,$2A,$2A,$2A, $0F,$12,$12,$12, $0F,$28,$28,$28

s_title:   .byte "RIGA8 QA KASETNE  2026", 0
s_region:  .byte "REGION: ", 0
s_regions: .byte "NTSC   ", 0, "PAL    ", 0, "DENDY  ", 0, "???    ", 0
s_rng:     .byte "RNG PERIOD 65535  ", 0
s_bag:     .byte "7-BAG X10         ", 0
s_score:   .byte "SCORE CLAMP       ", 0
s_turbo:   .byte "A TAPS/SEC: 00  TURBO: N", 0
s_pass:    .byte "PASS", 0
s_fail:    .byte "FAIL", 0

; score test cases: 6 starts/expects then 6 addends (+36)
score_cases:
  .byte 0,0,0,9,9,9          ; 0  start A
  .byte 0,1,2,3,4,5          ; 6  start B
  .byte 9,9,9,9,9,0          ; 12 start C
  .byte 0,0,1,0,0,0          ; 18 expect A
  .byte 0,6,6,6,6,6          ; 24 expect B
  .byte 9,9,9,9,9,9          ; 30 expect C
  .byte 0,0,0,0,0,1          ; 36 add A
  .byte 0,5,4,3,2,1          ; 42 add B
  .byte 0,0,0,0,5,0          ; 48 add C

.include "build/titles.inc"

.segment "VECTORS"
  .addr nmi, reset, irq

.segment "CHARS"
  .incbin "build/font.chr"

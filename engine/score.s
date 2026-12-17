; riga8 engine: 6-digit score, one decimal digit per byte, most significant first.
; The 2A03 has no decimal mode, so SED/ADC BCD tricks from other 6502s silently
; produce binary garbage. Adding past 999999 clamps instead of wrapping to 0.

SCORE_DIGITS = 6

.segment "BSS"
score:      .res SCORE_DIGITS
add_digits: .res SCORE_DIGITS

.segment "CODE"

; score += add_digits, clamped at 999999. clobbers A, X.
score_add:
  ldx #SCORE_DIGITS-1
  clc
@loop:
  lda score,x
  adc add_digits,x
  cmp #10
  bcc :+
  sbc #10             ; carry stays set -> carries into next digit
: sta score,x
  dex
  bpl @loop
  bcc @done
  lda #9
  ldx #SCORE_DIGITS-1
: sta score,x
  dex
  bpl :-
@done:
  rts

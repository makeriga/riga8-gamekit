; riga8 engine: random numbers
; 16-bit Galois LFSR, polynomial $10039, shifted 8 times per call.
; Period 65535; never seed with 0 (stuck state).
; qa/sims/riga8rng.py is the bit-exact Python model the fairness sims use.

.segment "ZEROPAGE"
rng_seed:  .res 2
rng_n:     .res 1
rng_mask:  .res 1

.segment "CODE"

; out: A = next random byte. clobbers Y.
rng_next:
  ldy #8
  lda rng_seed
@loop:
  asl a
  rol rng_seed+1
  bcc :+
  eor #$39
: dey
  bne @loop
  sta rng_seed
  rts

; Unbiased random number below n (rejection sampling, never "mod n").
; in: A = n (1..128). out: A in [0, n). clobbers Y.
rng_below:
  sta rng_n
  sec
  sbc #1
  sta rng_mask        ; smear n-1 into an all-ones mask
  lsr a
  ora rng_mask
  sta rng_mask
  lsr a
  lsr a
  ora rng_mask
  sta rng_mask
  lsr a
  lsr a
  lsr a
  lsr a
  ora rng_mask
  sta rng_mask
@retry:
  jsr rng_next
  and rng_mask
  cmp rng_n
  bcs @retry
  rts

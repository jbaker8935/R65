; WLA-only takeover spike: after /- spike, text plane at $070000 holds "OK".
; Assemble with -I stdlib/k2/asm.
.65816
.INCLUDE "k2_memmap.inc"
.BANK 0 SLOT 0
.ORG 0
.INCLUDE "k2_crt.s"

MT_CTRL     = $F01300
MT_CURSOR   = $F01301
BRDR_CTRL   = $F01004
MT_TEXT     = $F01304
MT_COLOR    = $F01308
MSTR_CTRL_0 = $F01000
MSTR_CTRL_1 = $F01001
TEXT_ADDR   = $070000

main:
    sep #$20
    .ACCU 8
    rep #$10
    .INDEX 16

    lda #$00
    sta.l MT_CTRL
    sta.l MT_CURSOR
    sta.l BRDR_CTRL

    lda #$00
    sta.l MT_TEXT+0
    sta.l MT_TEXT+1
    lda #$07
    sta.l MT_TEXT+2

    lda #$00
    sta.l MT_COLOR+0
    lda #$50
    sta.l MT_COLOR+1
    lda #$07
    sta.l MT_COLOR+2

    lda.l MSTR_CTRL_1
    and #$FE
    ora #$C0
    sta.l MSTR_CTRL_1
    lda #$01
    sta.l MSTR_CTRL_0
    sta.l MT_CTRL

    lda #'O'
    sta.l TEXT_ADDR
    lda #$00
    sta.l TEXT_ADDR+1
    lda #'K'
    sta.l TEXT_ADDR+2
    lda #$00
    sta.l TEXT_ADDR+3

    lda #$A5
    sta.l $020000
_spin:
    wai
    bra _spin

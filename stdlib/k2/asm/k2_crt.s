; K2 takeover stub. Included at the start of bank 0 so it occupies $2000.
; PGZ entry is k2_crt_start. #[entry] is jsr'd as `main` (near, same bank).
; Order of init_flat is load-bearing; see docs/k2-target.md and k2lib k2drv.asm.
;
; Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
; Flat-memory sequence adapted from k2lib (MIT, Bill Massat / Core2Test).

MMU_MEM_CTRL     = $0000
MMU_IO_CTRL      = $0001
MMU_EDIT_SLOT_HI = $0003
MMU_EDIT_SLOT7   = $000F
SLOT7_SHADOW     = $010000

INT_PENDING0     = $F01660
INT_MASK0        = $F0166C
LINT_CTRL        = $F01018
SOF_BIT          = $01

RESET_UNLOCK_LO  = $F016A2
RESET_UNLOCK_HI  = $F016A3
RESET_CTRL       = $F016A0

k2_crt_start:
    sei
    cld
    clc
    xce
    rep #$30
    .ACCU 16
    .INDEX 16
    lda #$0000
    tcd
    lda #$0000
    pha
    plb
    plb
    ldx #$1FFF
    txs

    ; ----- flat memory (k2lib init_flat) -----
    sep #$20
    .ACCU 8
    sei
    lda MMU_MEM_CTRL
    ora #$08
    sta MMU_MEM_CTRL

    ldx #$0000
_copy_out:
    lda.l $00E000,x
    sta.l SLOT7_SHADOW,x
    inx
    cpx #$2000
    bne _copy_out

    lda MMU_MEM_CTRL
    ora #$80
    sta MMU_MEM_CTRL
    lda MMU_EDIT_SLOT_HI
    and #$3F
    sta MMU_EDIT_SLOT_HI
    lda #$07
    sta MMU_EDIT_SLOT7

    ldx #$0000
_copy_back:
    lda.l SLOT7_SHADOW,x
    sta.l $00E000,x
    inx
    cpx #$2000
    bne _copy_back

    lda MMU_MEM_CTRL
    and #$7F
    sta MMU_MEM_CTRL
    lda MMU_IO_CTRL
    ora #$30
    sta MMU_IO_CTRL

    ldx #$0003
    lda #$FF
_mask:
    sta.l INT_MASK0,x
    sta.l INT_PENDING0,x
    dex
    bpl _mask

    rep #$20
    .ACCU 16
    lda #k2_stray
    sta.l $00FFE4
    sta.l $00FFE6
    sta.l $00FFE8
    sta.l $00FFEA
    lda #k2_irq
    sta.l $00FFEE
    sep #$20
    .ACCU 8

    lda #$00
    sta.l LINT_CTRL

    ; Clear library BSS $C000-$DFFF
    ldx #$0000
    lda #$00
_clear_bss:
    sta.l $00C000,x
    inx
    cpx #$2000
    bne _clear_bss

    lda #$FF ^ SOF_BIT
    sta.l INT_MASK0

    stz.w k2_frames
    stz.w k2_frames+1

    sep #$20
    .ACCU 8
    rep #$10
    .INDEX 16
    cli
    jsr main

    ; Software reset if main returns
    lda #$DE
    sta.l RESET_UNLOCK_LO
    lda #$AD
    sta.l RESET_UNLOCK_HI
    lda #$80
    sta.l RESET_CTRL
    lda #$00
    sta.l RESET_CTRL
_hang:
    bra _hang

k2_irq:
    rep #$30
    .ACCU 16
    .INDEX 16
    pha
    phx
    phy
    phb
    phd
    lda #$0000
    tcd
    phk
    plb
    sep #$20
    .ACCU 8
    lda.l INT_PENDING0
    and #SOF_BIT
    sta.l INT_PENDING0
    beq _irq_out
    inc.w k2_frames
    bne _irq_hook
    inc.w k2_frames+1
_irq_hook:
    lda.w k2_irq_hook
    ora.w k2_irq_hook+1
    beq _irq_out
    sep #$20
    .ACCU 8
    jsr k2_irq_go
    rep #$20
    .ACCU 16
_irq_out:
    rep #$30
    .ACCU 16
    pld
    plb
    ply
    plx
    pla
    rti

k2_stray:
    rti

k2_irq_go:
    jmp (k2_irq_hook)

; X = near address of an m8/x16 routine. Called from SOF after the frame bump.
k2_set_irq:
    php
    rep #$10
    .INDEX 16
    stx.w k2_irq_hook
    plp
    rtl

k2_irq_hook:
    .dw 0
k2_frames:
    .dw 0

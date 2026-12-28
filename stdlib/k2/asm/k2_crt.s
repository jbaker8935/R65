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
INT_PENDING1     = $F01661
INT_MASK0        = $F0166C
INT_MASK1        = $F0166D
LINT_CTRL        = $F01018
SOF_BIT          = $01
VIA0_BIT         = $20          ; group 1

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

    ; R65 does not emit BSS init for #[ram]. Auto ram is bank $08.
    ; Do this before reloc so staged high code still copies over a hole.
    lda #$00
    sta.l $080000
    rep #$20
    .ACCU 16
    lda #$FFFE
    ldx #$0000
    ldy #$0001
    mvn $08, $08
    phk
    plb

    ; The PGZ loader only reaches the first 512 KB. pack_pgz stages higher
    ; code banks low and lists them in k2_reloc: dest(3), src(3), count(2);
    ; a zero count ends the list. DBR is 0 here.
    rep #$30
    .ACCU 16
    .INDEX 16
    ldx #$0000
_reloc_next:
    lda.w k2_reloc+6,x
    beq _reloc_done
    phx
    sep #$20
    .ACCU 8
    lda.w k2_reloc+2,x
    sta.w _reloc_mvn+1
    lda.w k2_reloc+5,x
    sta.w _reloc_mvn+2
    rep #$20
    .ACCU 16
    lda.w k2_reloc+6,x
    dec a
    pha
    ldy.w k2_reloc,x
    lda.w k2_reloc+3,x
    tax
    pla
_reloc_mvn:
    mvn $00, $00
    phk
    plb
    plx
    txa
    clc
    adc #$0008
    tax
    bra _reloc_next
_reloc_done:
    sep #$20
    .ACCU 8

    lda #$FE                    ; $FF ^ SOF_BIT
    sta.l INT_MASK0
    lda #$DF                    ; $FF ^ VIA0_BIT
    sta.l INT_MASK1

    stz.w k2_frames
    stz.w k2_frames+1

    sep #$20
    .ACCU 8
    rep #$10
    .INDEX 16
    cli
    jsr main

    ; #[entry] does not RTS (compiler halt loop). Programs call k2_quit.
k2_quit:
    ; Restore the kernel in $E000, k2lib software reset, then $FFFC
    ; if the poke does not take. Native vectors currently occupy $FFE4-$FFEE.
    sei
    rep #$20
    .ACCU 16
    lda #$0000
    tcd
    sep #$20
    .ACCU 8
    rep #$10
    .INDEX 16
    phk
    plb
    lda #$FF
    sta.l INT_MASK0
    sta.l INT_MASK1
    sta.l INT_PENDING0
    sta.l INT_PENDING1
    lda #$40
    sta.l $F01C0E               ; VIA IER: disable T1
    sta.l $F01C0D               ; VIA IFR: ack T1
    lda MMU_IO_CTRL
    ora #$30                    ; MOVE_IO + MOVE_FLASH
    sta MMU_IO_CTRL

    ; Slot 7 is SRAM $00E000 after takeover. Map it to flash, snapshot 8 KB,
    ; map SRAM again, write the kernel back (including $FFFC).
    lda MMU_MEM_CTRL
    ora #$80
    sta MMU_MEM_CTRL
    lda MMU_EDIT_SLOT_HI
    and #$3F
    sta MMU_EDIT_SLOT_HI
    lda #$7F
    sta MMU_EDIT_SLOT7
    ldx #$0000
_quit_flash:
    lda.l $00E000,x
    sta.l SLOT7_SHADOW,x
    inx
    cpx #$2000
    bne _quit_flash
    lda #$07
    sta MMU_EDIT_SLOT7
    ldx #$0000
_quit_sram:
    lda.l SLOT7_SHADOW,x
    sta.l $00E000,x
    inx
    cpx #$2000
    bne _quit_sram
    lda MMU_MEM_CTRL
    and #$7F
    sta MMU_MEM_CTRL

    lda #$00
    sta.l $F01300               ; MT_CTRL / memtext off
    sta.l $F01001               ; MSTR1
    lda #$01
    sta.l $F01000               ; MSTR0 = TEXT
    lda #$DE
    sta.l $F016A2
    lda #$AD
    sta.l $F016A3
    lda #$80
    sta.l $F016A0
    lda #$00
    sta.l $F016A0

    rep #$20
    .ACCU 16
    lda #$0000
    tcd
    sep #$30
    .ACCU 8
    .INDEX 8
    ldx #$FF
    txs
    lda #$00
    pha
    plb
    sec
    xce
    jmp ($FFFC)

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
    sta.l INT_PENDING0
    sta.w k2_irq_pending
    lda.l INT_PENDING1
    sta.l INT_PENDING1
    and #VIA0_BIT
    beq _irq_sof
    lda.w k2_via_hook
    ora.w k2_via_hook+1
    beq _irq_sof
    jsr k2_via_go
_irq_sof:
    lda.w k2_irq_pending
    and #SOF_BIT
    beq _irq_out
    inc.w k2_frames
    bne _irq_hook
    inc.w k2_frames+1
_irq_hook:
    lda.w k2_irq_hook
    ora.w k2_irq_hook+1
    beq _irq_out
    jsr k2_irq_go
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

k2_via_go:
    .ACCU 8
    lda.l $F01C04               ; T1C_L: ack VIA Timer 1
    jmp (k2_via_hook)

; X = near address of an m8/x16 routine. Called from SOF after the frame bump.
k2_set_irq:
    php
    rep #$10
    .INDEX 16
    stx.w k2_irq_hook
    plp
    rtl

; X = near address of an m8/x16 routine. Called when the VIA IRQ line is set.
k2_set_via_irq:
    php
    rep #$10
    .INDEX 16
    stx.w k2_via_hook
    plp
    rtl

; Signature followed by room for eight entries and a terminator. pack_pgz
; finds the signature and fills the entries.
    .db "K2RELOC1"
k2_reloc:
    .dsb 72, 0

k2_irq_hook:
    .dw 0
k2_via_hook:
    .dw 0
k2_irq_pending:
    .db 0
k2_frames:
    .dw 0

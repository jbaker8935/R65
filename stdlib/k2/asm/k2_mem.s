; Flat-memory copy/fill for K2. JSL/RTL, m8/x16 in and out, D=0 DBR=0.
;
; k2_mem_arg: dest (3), src or fill (3), count (2). Count is the length.
; Never touch direct page $00-$0F: those are the MMU registers, and writing
; them drops flat mode. The fill pointer lives in library DP $E0.
; Neither MVN side may cross a 64 KB bank; k2_far_copy in mem.r65 splits.
;
; Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.

.RAMSECTION "k2_mem_bss" BANK $00 SLOT 2 FORCE ORGA $DFD8
k2_mem_arg  dsb 8
.ENDS

k2_mvn:
    php
    phd
    phb
    phx
    phy
    rep #$30
    .ACCU 16
    .INDEX 16
    lda #$0000
    tcd
    sep #$20
    .ACCU 8
    lda.w k2_mem_arg+2
    sta.w _k2_mvn_op+1
    lda.w k2_mem_arg+5
    sta.w _k2_mvn_op+2
    rep #$30
    .ACCU 16
    .INDEX 16
    ldy.w k2_mem_arg
    ldx.w k2_mem_arg+3
    lda.w k2_mem_arg+6
    beq _k2_mvn_done
    dec a
_k2_mvn_op:
    mvn $00, $00
    phk
    plb
_k2_mvn_done:
    sep #$20
    .ACCU 8
    ply
    plx
    plb
    pld
    plp
    rtl

k2_far_fill8:
    php
    phd
    phb
    phx
    phy
    rep #$30
    .ACCU 16
    .INDEX 16
    lda #$0000
    tcd
    pha
    plb
    plb
    lda $E0
    pha
    lda $E2
    pha
    sep #$20
    .ACCU 8
    lda $E4
    pha
    lda.w k2_mem_arg
    sta $E0
    lda.w k2_mem_arg+1
    sta $E1
    lda.w k2_mem_arg+2
    sta $E2
    lda.w k2_mem_arg+3
    sta.w k2_mem_arg+4
    rep #$30
    .ACCU 16
    .INDEX 16
    ldy.w k2_mem_arg+6
    beq _k2_fill_restore
    lda.w k2_mem_arg+6
    lsr a
    bcc _k2_fill_even
    dey
    sep #$20
    .ACCU 8
    lda.w k2_mem_arg+3
    sta [$E0],y
    cpy #0
    beq _k2_fill_restore
_k2_fill_even:
    rep #$20
    .ACCU 16
    lda.w k2_mem_arg+3
_k2_fill_loop:
    dey
    dey
    sta [$E0],y
    bne _k2_fill_loop
_k2_fill_restore:
    sep #$20
    .ACCU 8
    pla
    sta $E4
    rep #$20
    .ACCU 16
    pla
    sta $E2
    pla
    sta $E0
    sep #$20
    .ACCU 8
    ply
    plx
    plb
    pld
    plp
    rtl

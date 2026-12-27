; K2 SD/FAT32 wrappers around the 64tass k2file.bin image.
;
; We ship the proven $C000 image rather than a 4k-line 64tass→WLA syntax
; rewrite. r65/tests/k2/test_fat_identity.py is the WLA-origin identity gate:
; it re-assembles k2lib/src/k2file.asm with 64tass and requires a byte match.
;
; The FAT module is oscar64/64tass 8-bit A/X/Y at $C000. These wrappers
; SEP #$30 before JSR $C000+ and restore m8/x16 (REP #$10 / SEP #$20).
; JSL/RTL, preserve D/DBR/X/Y, set D=0 and DBR=0 themselves.
;
; PARAM is $00E0 (k2lib). Do not declare it #[zeropage(0xE0)] — K2 zp is
; $10-$DF. Arguments go through k2_param at $DFE8, copied to $E0 around each
; call, except open (STX $E0 while X is 16-bit).
;
; SPI: SD_SLOT=0 is $F01D00. k2lib's sdcard.asm comment says slot 0 is the
; empty external connector, but k2lib uses slot 0 and MAME maps the harddisk
; there. Do not change SD_SLOT.
;
; Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
; FAT drivers: k2lib / Core2Test (MIT, Bill Massat).

; WLA labels are case-insensitive: do not EQU K2_FAT / K2_PARAM — those
; names are R65 statics (K2_FAT) and the RAMSECTION (k2_param).

.RAMSECTION "k2_file_bss" BANK $00 SLOT 2 FORCE ORGA $DFE8
k2_param    dsb 8
k2_call_off dsb 2
.ENDS

k2file_blob:
    .INCBIN "k2file.bin"
k2file_blob_end:

; Copy 8 bytes k2_param -> $E0. D=0, m8, x16.
_k2_param_in:
    .ACCU 8
    .INDEX 16
    ldx #$0007
_pin:
    lda.w k2_param,x
    sta $E0,x
    dex
    bpl _pin
    rts

; Copy $E0 -> k2_param. D=0, m8, x16.
_k2_param_out:
    .ACCU 8
    .INDEX 16
    ldx #$0007
_pout:
    lda $E0,x
    sta.w k2_param,x
    dex
    bpl _pout
    rts

; D=0, DBR=0, m8, x16 in. X = jump offset. JSR $C000+X with 8-bit A/X/Y.
_k2_fat_jsr:
    .ACCU 8
    .INDEX 16
    stx.w k2_call_off
    lda.w k2_call_off
    clc
    adc #$00
    sta.w _k2_jsr+1
    lda.w k2_call_off+1
    adc #$C0
    sta.w _k2_jsr+2
    sep #$30
    .ACCU 8
    .INDEX 8
_k2_jsr:
    jsr $C000
    rep #$10
    .INDEX 16
    sep #$20
    .ACCU 8
    rts

; Shared enter: save P/D/DBR/X/Y, D=0, DBR=0, m8, x16.
; Caller must php/phd/phb/phx/phy first... inlined below.

k2_fat_init:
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
    sep #$20
    .ACCU 8
    ldx #$0000
_copy:
    lda.l k2file_blob,x
    sta.l $00C000,x
    inx
    cpx #k2file_blob_end-k2file_blob
    bne _copy
    ldx #$0000
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

; X = near name pointer. STX $E0 while x16, then JSR $C003.
k2_file_open:
    php
    phd
    phb
    phx
    phy
    rep #$30
    .ACCU 16
    .INDEX 16
    pha
    lda #$0000
    tcd
    pha
    plb
    plb
    pla
    stx $E0
    sep #$20
    .ACCU 8
    ldx #$0003
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

; k2_param already holds dest (3) + length (3). JSR $C006.
k2_file_read:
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
    sep #$20
    .ACCU 8
    jsr _k2_param_in
    ldx #$0006
    jsr _k2_fat_jsr
    jsr _k2_param_out
    ply
    plx
    plb
    pld
    plp
    rtl

k2_file_close:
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
    sep #$20
    .ACCU 8
    ldx #$0009
    jsr _k2_fat_jsr
    jsr _k2_param_out
    ply
    plx
    plb
    pld
    plp
    rtl

k2_file_info:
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
    sep #$20
    .ACCU 8
    ldx #$000C
    jsr _k2_fat_jsr
    jsr _k2_param_out
    ply
    plx
    plb
    pld
    plp
    rtl

k2_card_begin:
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
    sep #$20
    .ACCU 8
    ldx #$000F
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

; k2_param+0..3 = LBA. JSR $C012. Result in k2_param+0.
k2_sector_read:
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
    sep #$20
    .ACCU 8
    jsr _k2_param_in
    ldx #$0012
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

k2_sector_write:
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
    sep #$20
    .ACCU 8
    jsr _k2_param_in
    ldx #$0015
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

; k2_param: dest far (3) + room (3). JSR $C018.
k2_folder_list:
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
    sep #$20
    .ACCU 8
    jsr _k2_param_in
    ldx #$0018
    jsr _k2_fat_jsr
    jsr _k2_param_out
    lda.w k2_param
    ply
    plx
    plb
    pld
    plp
    rtl

; X = bank-0 address. Return byte in A. DBR=0.
k2_load_byte:
    php
    phd
    phb
    phy
    sep #$20
    .ACCU 8
    .INDEX 16
    pea $0000
    plb
    plb
    pea $0000
    pld
    lda $0000,x
    ply
    plb
    pld
    plp
    rtl

; A = value, X = bank-0 address.
k2_store_byte:
    php
    phd
    phb
    phy
    sep #$20
    .ACCU 8
    .INDEX 16
    pha
    pea $0000
    plb
    plb
    pea $0000
    pld
    pla
    sta $0000,x
    ply
    plb
    pld
    plp
    rtl

; Copy k2_param+5..6 bytes from far k2_param+0..2 to bank-0 dest k2_param+3..4.
k2_copy_to_bank0:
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
    sep #$20
    .ACCU 8
    jsr _k2_param_in
    ldy #$0000
_c2b:
    cpy $E5
    beq _c2b_done
    lda [$E0],y
    pha
    rep #$20
    .ACCU 16
    tya
    clc
    adc $E3
    tax
    sep #$20
    .ACCU 8
    pla
    sta $0000,x
    iny
    bra _c2b
_c2b_done:
    ply
    plx
    plb
    pld
    plp
    rtl

; Fill k2_param+2..3 bytes at bank-0 dest k2_param+0..1 with A.
k2_fill_bank0:
    php
    phd
    phb
    phx
    phy
    sep #$20
    .ACCU 8
    .INDEX 16
    pha
    pea $0000
    plb
    plb
    pea $0000
    pld
    jsr _k2_param_in
    pla
    ldx $E0
    ldy $E2
    beq _fill_done
_fill:
    sta $0000,x
    inx
    dey
    bne _fill
_fill_done:
    ply
    plx
    plb
    pld
    plp
    rtl

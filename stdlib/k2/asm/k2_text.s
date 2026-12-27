; K2 80x60 memory text. Native 16-bit indexing. JSL/RTL, m8/x16 in/out.
; Preserves D, DBR, X, Y. Sets D=0 and DBR=0 itself.
;
; Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
; Init order and palette from k2lib k2drv.asm (MIT, Bill Massat / Core2Test).

MT_CTRL     = $F01300
MT_CURSOR   = $F01301
BRDR_CTRL   = $F01004
MT_TEXT     = $F01304
MT_COLOR    = $F01308
MSTR_CTRL_0 = $F01000
MSTR_CTRL_1 = $F01001
FG_LUT0     = $F08000
BG_LUT0     = $F08800
FONT_ADDR   = $F0A000
; Vicky fetches only the first 512 KB. Both planes share bank $07 so scroll
; can MVN. k2lib used $100000; that is CPU-visible in MAME but outside Vicky.
TEXT_ADDR   = $070000
COLOR_ADDR  = $075000
TEXT_BANK   = $07
COLS        = 80
ROWS        = 60
ROW_BYTES   = COLS * 2
SCR_BYTES   = ROW_BYTES * ROWS

.RAMSECTION "k2_text_bss" BANK $00 SLOT 2 FORCE ORGA $DFE0
k2_pos_x    dsb 2
k2_pos_y    dsb 2
k2_cell     dsb 2
k2_attr     dsb 2
.ENDS

k2_text_init:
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

    lda #$00
    sta.l MT_CTRL
    sta.l MT_CURSOR
    sta.l BRDR_CTRL
    lda #9
    sta.w k2_attr
    lda #3
    sta.w k2_attr+1

    ldx #$0000
_font:
    lda.l k2_font,x
    sta.l FONT_ADDR,x
    inx
    cpx #$0800
    bne _font

    ldx #$0000
_pal:
    lda.l k2_palette,x
    sta.l FG_LUT0,x
    sta.l BG_LUT0,x
    inx
    cpx #k2_palette_end-k2_palette
    bne _pal
    lda #$00
_black:
    sta.l FG_LUT0,x
    sta.l BG_LUT0,x
    inx
    cpx #$0400
    bne _black

    jsr _k2_clear_inner

    lda #$00
    sta.l MT_TEXT+0
    sta.l MT_TEXT+1
    lda #TEXT_BANK
    sta.l MT_TEXT+2
    lda #$00
    sta.l MT_COLOR+0
    lda #$50
    sta.l MT_COLOR+1
    lda #TEXT_BANK
    sta.l MT_COLOR+2

    lda.l MSTR_CTRL_1
    and #$FE
    ora #$C0
    sta.l MSTR_CTRL_1
    lda #$01
    sta.l MSTR_CTRL_0
    sta.l MT_CTRL

    ply
    plx
    plb
    pld
    plp
    rtl

; A = character
k2_putc:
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
    sep #$20
    .ACCU 8
    jsr _k2_emit
    ply
    plx
    plb
    pld
    plp
    rtl

; A = x, X = y (low byte)
k2_goto:
    php
    phd
    phb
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
    cmp #COLS
    bcc +
    lda #COLS-1
+   sta.w k2_pos_x
    stz.w k2_pos_x+1
    txa
    cmp #ROWS
    bcc +
    lda #ROWS-1
+   sta.w k2_pos_y
    stz.w k2_pos_y+1
    plb
    pld
    plp
    rtl

; A = fg, X = bg (low)
k2_color:
    php
    sep #$20
    .ACCU 8
    sta.w k2_attr+1
    txa
    sta.w k2_attr
    plp
    rtl

k2_clear:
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
    jsr _k2_clear_inner
    ply
    plx
    plb
    pld
    plp
    rtl

k2_wait_frame:
    php
    sep #$20
    .ACCU 8
    lda.w k2_frames
_wf:
    cmp.w k2_frames
    beq _wf
    plp
    rtl

_k2_clear_inner:
    php
    sep #$20
    .ACCU 8
    stz.w k2_pos_x
    stz.w k2_pos_x+1
    stz.w k2_pos_y
    stz.w k2_pos_y+1
    rep #$30
    .ACCU 16
    .INDEX 16
    ldx #SCR_BYTES-2
_cl:
    lda #$0020
    sta.l TEXT_ADDR,x
    lda.w k2_attr
    sta.l COLOR_ADDR,x
    dex
    dex
    bpl _cl
    plp
    rts

; A = character (m8). Uses/clobbers A,X internally; caller saved them.
_k2_emit:
    .ACCU 8
    .INDEX 16
    cmp #10
    beq _newline
    cmp #13
    beq _newline
    cmp #9
    beq _tab
    sta.w k2_cell
    stz.w k2_cell+1
    rep #$30
    .ACCU 16
    .INDEX 16
    lda.w k2_pos_y
    asl a
    asl a
    adc.w k2_pos_y
    asl a
    asl a
    asl a
    asl a
    adc.w k2_pos_x
    asl a
    tax
    lda.w k2_cell
    sta.l TEXT_ADDR,x
    lda.w k2_attr
    sta.l COLOR_ADDR,x
    sep #$20
    .ACCU 8
    inc.w k2_pos_x
    lda.w k2_pos_x
    cmp #COLS
    bcs _newline
    rts
_tab:
    lda #' '
    jsr _k2_emit
    lda.w k2_pos_x
    and #3
    bne _tab
    rts
_newline:
    stz.w k2_pos_x
    lda.w k2_pos_y
    cmp #ROWS-1
    bcs _scroll
    inc.w k2_pos_y
    rts
_scroll:
    phb
    rep #$30
    .ACCU 16
    .INDEX 16
    lda #SCR_BYTES-ROW_BYTES-1
    ldx #$00A0
    ldy #$0000
    .db $54, TEXT_BANK, TEXT_BANK
    lda #SCR_BYTES-ROW_BYTES-1
    ldx #$50A0
    ldy #$5000
    .db $54, TEXT_BANK, TEXT_BANK
    plb
    ldx #ROW_BYTES-2
_blank:
    lda #$0020
    sta.l TEXT_ADDR+SCR_BYTES-ROW_BYTES,x
    lda.w k2_attr
    sta.l COLOR_ADDR+SCR_BYTES-ROW_BYTES,x
    dex
    dex
    bpl _blank
    sep #$20
    .ACCU 8
    rts

k2_palette:
    .db $00,$00,$00,0
    .db $ff,$ff,$00,0
    .db $00,$80,$ff,0
    .db $ff,$ff,$ff,0
    .db $00,$00,$ff,0
    .db $00,$ff,$00,0
    .db $00,$ff,$ff,0
    .db $ff,$00,$00,0
    .db $80,$80,$80,0
    .db $30,$18,$08,0
k2_palette_end:

k2_font:
    .INCBIN "font8x8.fnt"

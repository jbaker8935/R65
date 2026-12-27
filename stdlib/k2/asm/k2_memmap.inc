; K2 PGZ memory map. Every object linked into a K2 app must declare this.
; Slot 0 is the only ROM slot: $2000-$BFFF. Slot 1 is bank-0 low RAM.
; Slot 2 is library BSS. Slot 3 is a 64 KB window for far RAM banks.
.MEMORYMAP
    DEFAULTSLOT 0
    SLOTSIZE $A000
    SLOT 0 $2000
    SLOT 1 $0000 SIZE $2000
    SLOT 2 $C000 SIZE $2000
    SLOT 3 $0000 SIZE $10000
.ENDME

.ROMBANKMAP
    BANKSTOTAL 1
    BANKSIZE $A000
    BANKS 1
.ENDRO

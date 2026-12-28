# Wildbits K2 Target — Implementation Guide

R65 compiles native 65816 programs for the Wildbits K2 (F256 / Core2x) that
load as `.pgz` from the K2 prompt, take over the machine, and run in MAME
`f256k2x` with a linkable library for screen text, keyboard, mouse, and
SD FAT32.

This document is the source of truth for the work. Hardware facts come from
[reference/core2x.pdf](../reference/core2x.pdf),
[reference/f256jr_ref.pdf](../reference/f256jr_ref.pdf), and the sibling
[k2lib](/home/john/code/k2lib) (tested on a real K2, 2026-12-23).

*Status: P0–P9 implemented (screen, optical keyboard, mouse, FAT32 read/write,
template, IEEE FPU in MAME, SOF hook, extra PGZ banks, PS/2 keyboard FIFO).*

## Baseline (P0)

- MAME work is on branch `r65-k2-core2x` in `/home/john/code/mame`. The tree
  already had uncommitted driver and SDL edits; they were not committed.
- `computability/k2/scripts/mame_run.sh` is the known-good f256k2x runner
  (dummy SDL, `-video soft`, fresh nvram, `/- name`). Recorded when it last
  passed: see the P0 note below this heading after the first run.

---

## Done when

A demo written in R65 builds to `.pgz`, is started from the K2 prompt in MAME
with `/- demo`, and:

- lists the SD card's root folder on screen
- echoes typed keys
- shows a mouse pointer and prints click positions
- saves a text file that the host can read back from the card image

An automated test drives all four headless. The same `.pgz` is then checked on
a real K2.

---

## Decisions

1. **One takeover, in the PGZ stub.** Native mode and flat 24-bit memory.
   MicroKernel is not used while the program runs. When `main` returns, the
   stub's `k2_quit` restores the kernel at `$E000`, turns memtext off, sets
   `MSTR1=0` / `MSTR0=1`, writes the software-reset unlock (`$F016A2=$DE`,
   `$F016A3=$AD`) then `$80`/`0` to `$F016A0`, and `JMP ($FFFC)` in
   emulation if the poke does not take. `#[entry]` does not return; call
   `k2_quit`. The stub's own entry is idempotent.
2. **R65 keeps m8/x16.** Automatic `REP`/`SEP` for `u16`. No compiler mode
   changes. Calypsi's F256 BSP is m16/x16; that mismatch is deliberate.
3. **The library links as separate WLA-DX objects.** Assembly is ported from
   k2lib to WLA-DX; its C logic is rewritten in R65.
4. **k2lib is a hardware reference, not a design to copy.** It was built for
   oscar64 (8-bit A/X/Y, returns to emulation at boot, 16-bit pointers, jump
   tables at fixed addresses). New and adapted code uses 16-bit index
   registers, far pointers, `JSL`/`RTL`, and R65's ABI.
5. **MAME is changed to match real hardware**, so the library is written once.
   Changes are limited to `m_core2x` (`f256k2x`). Leave VIA1 alone: the kernel
   types through it.
6. **Code banks are 40 KB PGZ chunks at `$n2000`.** Bank 0 is required.
   Extra `#[bank(n)]` / `#[bank(auto)]` windows are ordinary far code, not
   MMU overlays. Auto `#[ram]` starts at `$080000`.
   The MicroKernel PGZ loader reaches only the first 512 KB, so `pgz.py` stages
   banks at `$080000` and above below `$070000` (eight at most) and the startup
   code copies them up from the `K2RELOC1` table.

---

## Corrections to earlier drafts

- `$00 |= $08` and `$01 |= $30` alone do **not** make `$E000–$FFFF` writable.
  Flash must be copied, slot 7 remapped through the MMU LUT, and copied back.
  The order in k2lib `init_flat` is load-bearing.
- The flat map is 2 MB SRAM at `$000000–$1FFFFF`; flash is `$F80000`,
  cartridge `$F40000`. There are no SRAM pages at `$20/40/60_0000`.
- After takeover, I/O is at `$F00000 + (page << 13) + (addr & $1FFF)`:
  integer math `$F01E00`, FPU `$F01E80`, interrupt pending `$F01660`,
  mask `$F0166C`.
- The K2 built-in (optical) keyboard is `$DDC0/$DDC1` (`$F01DC0`). `$D642`
  is PS/2 keyboard data.
- Load address is `$2000` (proven by k2lib), not `$0300`.
- **Classic (block) text lives in I/O pages**, not SRAM. Character memory is
  I/O page 2, colour page 3, fonts page 1 (or 5 for memory-text fonts). After
  `MOVE_IO` those windows are at `$F00000 + (page << 13)` and **may use that
  high address**. Font and LUT uploads (`$F0A000`, `$F08000`) are this path.
- **Memory-text planes are SRAM.** `$F01304`/`$F01308` are Low/Mid/Hi (24-bit
  register file, even start). Vicky's SRAM port is only the first 512 KB
  (`$000000–$07FFFF`, 19 bits — Hi byte `$00`–`$07`). A pointer of `$100000`
  (Hi=`$10`) is outside that window: the CPU can still write it, MAME may
  still display it if videoram is larger, real Vicky will not. Planes go at
  `$070000`/`$075000`. Bitmaps likewise. `$080000+` is CPU-only.

---

## Pipeline

```mermaid
flowchart LR
  app[app.r65] --> r65c["r65c --target k2"]
  libr["stdlib/k2/*.r65"] --> r65c
  libs["stdlib/k2/asm/*.s"] --> wla[wla-65816]
  r65c --> wla
  wla --> link[wlalink]
  link --> pgz[pgz.py]
  pgz --> img[k2img.py]
  img --> mame["MAME f256k2x: /- app"]
```

WLA-DX has no PGZ writer. `r65/tools/pgz.py` wraps the linked image.

---

## Memory contract (after takeover)

| Range | Use |
|-------|-----|
| `$0000–$000F` | MMU registers. Never allocated. |
| `$0010–$00DF` | R65 zeropage (`#[zeropage]`). |
| `$00E0–$00FF` | Library direct page: `$E0–$E7` arguments, `$E8–$FC` FAT. |
| `$0200–$0FFF` | R65 lowram (`#[lowram]`). |
| `$1000–$1FFF` | Stack. `S = $1FFF`. Default `#[stack(0x1000, 0x1FFF)]`. |
| `$2000–$BFFF` | Code and ROM data in bank 0. Extra `#[bank(n)]` windows load at `$n2000`. |
| `$C000–$DFFF` | Library variables (`.RAMSECTION`). Cleared by the stub. Outside R65's allocator. |
| `$E000–$FFFF` | RAM copy of flash, holding native vectors. |
| `$010000–$011FFF` | Scratch during takeover only. |
| `$020000–$07FFFF` | Vicky-visible SRAM (graphics, tile maps, memtext). Explicit `#[ram(addr)]`. |
| `$080000–$1FFFFF` | CPU-only SRAM. Auto `#[ram]`. |
| `$070000` | Classic 80×60 text plane (stdlib screen). |
| `$075000` | Classic colour plane. |

---

## CRT sequence

The stub is `stdlib/k2/asm/k2_crt.s`. PGZ entry is `k2_crt_start` at `$2000`.
R65's `#[entry]` is exported as `main` and does **not** emit `SEI/CLC/XCE`.

1. `sei; cld; clc; xce; rep #$30`. `D = 0`. `DBR = 0`. `S = $1FFF`.
2. Flat memory, **exactly** this order (k2lib `init_flat`):
   - `$0000 |= $08` (SRAM_EN)
   - copy 8 KB `$E000` → `$010000`
   - `$0000 |= $80` (EDIT_EN)
   - `$0003 &= $3F`
   - `$000F = $07` (slot 7 → SRAM `$00E000`)
   - copy `$010000` → `$E000`
   - `$0000 &= $7F` (EDIT_EN off)
   - `$0001 |= $30` (MOVE_IO + MOVE_FLASH)
3. Write `$FF` to the four masks `$F0166C–$F0166F`, then to the four pending
   registers `$F01660–$F01663`. Clear line-interrupt control `$F01018`.
4. Native vectors: COP `$FFE4`, BRK `$FFE6`, ABORT `$FFE8`, NMI `$FFEA` →
   `rti`. IRQ `$FFEE` → handler (saves A/X/Y/DBR/D 16-bit, acks SOF, increments
   the frame counter, `rti`).
   VIA0 (the Timer 1 used by `timer.r65`) is in interrupt group 1, bit 5
   (`$F01661` / `$F0166D`), not in group 0.
5. Clear `$C000–$DFFF`. Clear auto `#[ram]` bank `$08` (`MVN`, before reloc).
   Unmask start-of-frame (`INT_MASK0 = $FF ^ $01`) and VIA0
   (`INT_MASK1 = $FF ^ $20`).
6. `sep #$20; rep #$10; cli; jsr main`. `#[entry]` does not RTS (it
   halt-loops). Call `k2_quit`: mask IRQs, `D=0`, stop VIA T1, copy flash
   back into `$E000` (slot 7), memtext off, classic text master, software
   reset (`$DE/$AD` then `$80`/`0` at `$F016A2/3` / `$F016A0`), then
   emulation `JMP ($FFFC)` if the poke does not take.

---

## Library ABI

Every assembly routine:

- Called with `JSL`, returns with `RTL`.
- Entered and left in m8/x16. May use m16 inside.
- Preserves `D` and `DBR`, and sets both to 0 itself (R65 may change them
  around far-pointer access).
- Preserves X and Y, or the `extern fn` lists them in `#[clobbers(...)]`.
  That list is the whole contract for externs.
- Arguments in A/X/Y. Larger sets go through `$E0–$E7`, declared
  `#[zeropage(0xE0)]`.

Layout:

```
stdlib/k2/screen.r65
stdlib/k2/input.r65
stdlib/k2/file.r65
stdlib/k2/asm/k2_memmap.inc
stdlib/k2/asm/k2_crt.s
stdlib/k2/asm/k2_text.s
stdlib/k2/asm/k2_file.s   (after the byte-identical port)
```

---

## Compiler target

`--target {snes,k2}` in `r65c`. `k2` also sets cfg `k2`. SNES output stays
byte-identical.

`r65/compiler/target.py` holds a `TargetDesc`:

- zeropage `$10–$DF` (k2) vs `$00–$FF` (snes)
- lowram auto `$0200–$0FFF` (k2) vs `$0100–$1FFF` (snes)
- RAM `$020000–$1FFFFF` (k2, auto from `$080000`) vs `$7E2000–$7FFFFF` (snes)
- stack default `$1000–$1FFF` (k2) vs `$0100–$01FF` (snes)
- MVN bank = address high byte
- memory map from `k2_memmap.inc`
- no `.SNESHEADER`, no SNES vectors, no `_emit_entry_setup`

Errors on k2: `#[snesrom]`, `#[interrupt]` (until later), explicit zeropage
below `$10`. `#[bank(n)]` and `#[bank(auto)]` are extra 40 KB PGZ windows at
`$n2000`. Auto `#[ram]` starts at `$080000` (CPU-only SRAM); explicit
`#[ram(addr)]` may land anywhere in `$020000–$1FFFFF`, including Vicky-visible
graphics RAM.

`--link-obj PATH` is repeatable and is appended to the generated `.link` file.

Integer math for k2 lives at `$F01E00` (16×16→32 mul, 16/16 div) behind
`#[cfg(k2)]` in `math.r65` / `U32.r65` / `I32.r65`. `irq_ack!` is cfg-split.

---

## Screen init order

From k2lib `init_text` (proven on hardware):

1. `init_flat` (already done by the CRT)
2. `$F01300 = 0`, `$F01301 = 0`, `$F01004 = 0`
3. Font (2 KB) to `$F0A000`
4. Palettes to `$F08000` (FG) and `$F08800` (BG)
5. Clear text and colour planes
6. `$F01304` (3 bytes) = `$070000`, `$F01308` = `$075000`
7. `$F01001 = (old & $FE) | $C0`
8. `$F01000 = 1`
9. `$F01300 = 1`

80×60, 2 bytes/cell. Scroll with `MVN`. Colour cell: low = background,
high = foreground.

---

## MAME notes

Driver: `/home/john/code/mame`, branch `r65-k2-core2x`, machine `f256k2x`.
Binary: `/home/john/code/mame/f256k`. ROMs: `/home/john/code/mame/roms/f256k2x`.

The fork already has uncommitted SDL mouse work. Do not commit those without
asking. New core2x work belongs on this branch.

Gaps that block I/O tests (fix in `m_core2x` only):

- Built-in keyboard `$DDC0/$DDC1` is not emulated. Feed it from `ROW0–ROW7`
  so `keypost` reaches it. Follow k2lib `run_emu.py`: each change queues 8
  pairs `(row << 4 | ninth_bit, bits)`; bits set means pressed; `$DDC1` bit 0
  set means empty.
- PS/2 data `$D642/$D643` must return the previous byte and latch the next.
  MAME currently returns immediately, so k2lib's reader drops the first byte.
- `$D640` clear bits `$10` and `$20` must act independently (`$30` currently
  clears nothing).
- FPU `$DE80–$DE8F` is absent (integer math `$DE00–$DE1F` is present).
- PS/2 keyboard FIFO is never filled from the host (later).

Harness rules, from sibling `computability/k2/scripts/mame_run.sh`:

- `-video soft -window` with `SDL_VIDEODRIVER=dummy`. `-video none` drops
  keypost.
- Fresh `-nvram_directory` and `-cfg_directory` per run, plus `-nonvram_save`.
  Stale flash stops boot.
- Boot: wait 6 s, post Enter, wait 2 s, post `/- name`.
- Screen text is read from `$070000` once memory text is on. Before takeover
  the kernel's 80-column text is in I/O page 2 at `$C000`.

---

## SD / FAT32 port

Two steps, so translation errors and design changes never mix:

1. Translate `chip.asm`, `sdcard.asm`, `fat32.asm`, `write.asm`, and the
   module part of `k2file.asm` to WLA-DX **at the original origin `$C000`**.
   Assemble the 64tass original with `-D sd.SD_WAIT=1` and require the two
   binaries to be byte-identical. 64tass `.autsiz` tracks widths implicitly;
   in WLA-DX state `.ACCU` / `.INDEX` or size suffixes.
2. Adapt: code moves into `$2000–$BFFF`, variables into the `$C000`
   `.RAMSECTION`, direct page stays `$E8–$FC`, entry points follow the
   library ABI (`JSL`/`RTL`, m8/x16).

SPI: slot 0 `$F01D00`/`$F01D01` (external card). `SD_WAIT = 1` is required
on released cores. Names ≤ 52 characters. One file open at a time. A file
appears only when `finish_file` writes its directory entry.

Keep the MIT notices (k2lib, Core2Test drivers) in ported files.

---

## Tools

| Tool | Role |
|------|------|
| `r65/tools/pgz.py` | `'Z'` + `u24 $2000` + `u24 len` + image + `u24 entry` + `u24 0` |
| `r65/tools/k2img.py` | 64 MB image, MBR, FAT32 at sector 2048 (`parted` + `mkfs.vfat --offset` + Python writer/reader). No mtools. |
| `r65/tools/k2run.py` | Build image, launch MAME, drive `k2_harness.lua`. `--play` is interactive. |
| `r65/tools/k2_harness.lua` | Boot, `/- name`, wait for screen text, ioport keys/mouse, snapshot, exit. |

MAME: `/home/john/code/mame/f256k f256k2x -rompath /home/john/code/mame/roms`.

---

## Tests

`r65/tests/k2/` — pytest, skipped when MAME or WLA is missing.

Compiler tests for k2 assert the asm has no `.SNESHEADER`, `$7E`, or `$4211`.
Existing SNES tests must stay byte-identical.

---

## Template

`r65x init --platform k2` copies `r65/templates/k2/`. Makefile targets:
`all` (`.pgz`), `test` (pytest + MAME harness), `run` (`k2run.py --play`).

`r65.toml` `[bin] cfg = ["k2"]`.

---

## Later (P9, implemented)

- FPU at `$DE80–$DE8F` (`$F01E80`) in MAME; `stdlib/k2/fpu.r65` is IEEE
  binary32 add/sub/mul/div. Woz-format `F32.r65` stays software so SNES
  constants are unchanged.
- Timers at `$F01650`; SOF user hook `k2_set_irq` (CRT owns the vector;
  `#[interrupt]` stays invalid).
- Extra `#[bank(n)]` windows load as more PGZ chunks at `$n2000`.
- PS/2 keyboard FIFO is filled from ROW edges on core2x (set 2). Kernel
  typing is still VIA1.

---

## Risks

- MAME passes and hardware fails: follow k2lib's order exactly; test on
  hardware as soon as the P1 spike works.
- pexec limits on where a PGZ may load: keep one segment at `$2000`.
- Bank 0 code space is 40 KB. Measure at the FAT32 port.
- R65 compiler bugs in large ported code: add a regression test with each fix.

---

## Reference sources

- Takeover, screen, font: [k2drv.asm](/home/john/code/k2lib/src/k2drv.asm),
  `src/font8x8.fnt`
- SD/FAT: [k2file.asm](/home/john/code/k2lib/src/k2file.asm),
  `src/fat/{chip,sdcard,fat32,write}.asm`, `src/fat/{k2_file,k2_write}.c`
- Input: [k2_input.c](/home/john/code/k2lib/src/input/k2_input.c),
  `k2_mouse.c`, [k2.h](/home/john/code/k2lib/include/k2.h)
- Hardware model matching a real K2: [run_emu.py](/home/john/code/k2lib/tests/run_emu.py)
- MAME driver: [f256.cpp](/home/john/code/mame/src/mame/foenixretro/f256.cpp)
- MAME runner: [mame_run.sh](/home/john/code/computability/k2/scripts/mame_run.sh)

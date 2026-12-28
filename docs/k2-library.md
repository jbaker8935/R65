# K2 library

Native 65816 API after the PGZ CRT has taken over (flat 24-bit map, m8/x16).
Every assembly routine is `JSL`/`RTL`, enters and leaves m8/x16, sets `D=0`
and `DBR=0`, and preserves X/Y unless `#[clobbers]` says otherwise.

Include what you use:

```
include!("stdlib/k2/screen.r65")
include!("stdlib/k2/input.r65")
include!("stdlib/k2/file.r65")
include!("stdlib/k2/mem.r65")
include!("stdlib/k2/video.r65")
include!("stdlib/k2/sprite.r65")
include!("stdlib/k2/tile.r65")
include!("stdlib/k2/memtext.r65")
include!("stdlib/k2/irq.r65")
include!("stdlib/k2/timer.r65")
include!("stdlib/k2/midi.r65")
```

`#[entry]` is exported as `main` and is a near `JSR` from the CRT. Stack
`#[stack(0x1000, 0x1FFF)]`.

## Screen (`screen.r65`)

80×60 memory text at `$070000` / colour `$075000` (Vicky sees only the first
512 KB). `k2_text_init`, `k2_putc`, `k2_puts(far *u8)`, `k2_goto`, `k2_color`,
`k2_clear`, `k2_wait_frame`, `k2_print_u8` / `u16` / `hex8`. `k2_frames` is
the 60 Hz counter.

## Input (`input.r65`)

Call `k2_input_init` once and `k2_input_update` every frame.

A key can arrive from both the optical matrix and the PS/2 FIFO (MAME `f256k2x`
does this). The library reports it once, even if the program stalled past the
key's release.

- Built-in (optical) keyboard `$F01DC0/$F01DC1`, same ROW matrix as VIA1.
- PS/2 SuperIO `$F01640`: mouse on channel 1 in MAME; keyboard FIFO is filled
  from the host on core2x (P9). Reads of `$D642/$D643` are one byte late.
- `k2_key_get` / `k2_key_down` / `k2_joy_state`
- `k2_mouse_show`, `k2_mouse_found`, `k2_mouse_x`/`y` (0–319 / 0–239),
  `k2_mouse_down` / `clicked`, `k2_mouse_move`

Default MAME typing for the **kernel** is still VIA1. Optical is the native
app path.

## Files (`file.r65`)

FAT32 through the k2lib `$C000` module (64tass blob, `SEP #$30` wrappers).
One file at a time. A write appears only at `k2_finish` / `k2_save_file`.

`k2_sd_init`, `k2_open`, `k2_read`, `k2_close`, `k2_file_size`, `k2_file_error`,
`k2_load_file`, `k2_load_file_at`, `k2_skip`, `k2_change_dir`, `k2_load_dir`,
`k2_save_file`, `k2_create`, `k2_write`, `k2_finish`, `k2_delete`.

Error numbers match k2lib (`K2_FILE_NOT_FOUND = 5`, card errors `$10+stage`).

## IRQ and FPU

- `k2/irq.r65`: `k2_set_irq(near addr)` — SOF hook. `k2_set_via_irq` for the
  VIA line (music). `k2_quit` restores the kernel and software-resets.
  `#[interrupt]` is still rejected; the CRT owns the vector.
- `k2/timer.r65`: VIA T1 at 250 Hz, latch 25173 at 6.29375 MHz
  (`k2_via_t1_start` / `k2_via_t1_stop`).
- `k2/fpu.r65`: IEEE binary32 at `$F01E80`. Woz-format `F32` stays software.
- `k2/mem.r65`: `k2_copy` / `k2_fill` (MVN, splits at 64 KB).
- `k2/video.r65`: Vicky master, CLUT upload, raster wait, sprite-bank bit.
- `k2/sprite.r65`: sprites 0–127 (`k2_sprite_put`, bank 1 via IO_CTRL bit 6).
- `k2/tile.r65`: maps 0–2, sets 0–7 (16 px or 8 px).
- `k2/memtext.r65`: 80×30 8×16 cells at `$060000` / `$062600`.
- `k2/midi.r65`: SAM2695 FIFO `$F01DA1`.

## Memory contract

See [k2-target.md](k2-target.md). Library BSS `$C000–$DFFF` (text at `$DFE0`,
FAT image `$C000`, PARAM `$E0`). Do not allocate `#[zeropage]` at `$E0–$FF`.

## ABI

Far by default. Extra `#[bank(n)]` / `#[bank(auto)]` is another 40 KB window
loaded at `$n2000` as another PGZ chunk. Auto `#[ram]` starts at `$080000`.

## Real K2 checklist

1. P1 spike (`OK` on the text plane)
2. P3 hello (`Hello, K2!`)
3. P5 echo (type, shift, arrows)
4. P6/P7 files (read `HELLO.TXT`, write `OUT.TXT`, host `k2img.py read`)

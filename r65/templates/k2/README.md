# {{PROJECT_NAME}}

A Wildbits K2 (F256 Core2x) project. `make` builds a `.pgz` you load from the
K2 prompt with `/- {{PROJECT_NAME_UPPER}}`.

## Project Structure

```
{{PROJECT_NAME}}/
├── src/main.r65     # takeover CRT, text, keyboard, mouse, SD
├── build/           # .asm, .bin, .pgz
├── tests/           # pytest + MAME harness
├── Makefile
├── r65.toml
└── r65.lock
```

The ABI is `{{ABI}}`, chosen at `r65x init`.

## Build

You need `r65c`, WLA-DX (`wla-65816`, `wlalink`), and MAME `f256k` for `make run`
/ `make test`. Set `MAME` if the binary is not `~/code/mame/f256k`.

```bash
make            # build/{{PROJECT_NAME_UPPER}}.pgz
make run        # MAME f256k2x, interactive
make test       # pytest
```

Copy the `.pgz` to a FAT32 SD card and type `/- {{PROJECT_NAME_UPPER}}` on a real K2.

## Real K2

1. Spike / hello still take over: if the screen stays kernel-blue, the flat
   memory order in the CRT failed (MAME is more lenient).
2. Built-in keys come from `$DDC0` (optical). A PS/2 keyboard is a separate
   socket; MAME's default typing path is VIA1 and is unused after takeover.
3. Save `OUT.TXT` and read it back from the card on the host.

#!/usr/bin/env python3
# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Wrap a WLA-DX program binary as a Foenix PGZ loaded at $2000."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Iterable, Sequence, Tuple

LOAD = 0x2000
BANK_SIZE = 0xA000

# The MicroKernel PGZ loader maps RAM through the MMU, which reaches only the
# first 512 KB. Higher code banks are loaded into a free window below and
# copied up by k2_crt.s from the table that follows RELOC_MAGIC.
LOADER_LIMIT = 0x80000
STAGE_FIRST = 0x20000
STAGE_END = 0x70000  # text planes start here
RELOC_MAGIC = b"K2RELOC1"
RELOC_SLOTS = 8

Extra = Tuple[int, bytes]


def u24(n: int) -> bytes:
    return n.to_bytes(3, "little")


def _trim_bank(chunk: bytes, *, keep: bool) -> bytes:
    """Drop trailing 0x00 so a sparse 40 KB WLA window is not stored whole.

    A zero-length PGZ chunk is the image terminator, so an all-zero bank 0
    still emits one byte. Other empty banks are omitted by the caller.
    """
    trimmed = chunk.rstrip(b"\x00")
    if trimmed:
        return trimmed
    if keep:
        return b"\x00"
    return b""


def pack_pgz(image: bytes, entry: int = LOAD, load: int = LOAD,
             extras: Sequence[Extra] | None = None) -> bytes:
    """Wrap a wlalink ``-b`` image as PGZ.

    A single bank (≤40 KB) loads at ``load`` (default ``$2000``). Extra WLA
    banks are concatenated in the image and become extra chunks at
    ``$n0000+$2000``. *extras* are additional (address, payload) chunks, used
    for graphics and other data that must land at a fixed SRAM address.
    """
    extras = [(addr, payload) for addr, payload in extras or () if payload]
    chunks: list[Extra] = []
    if len(image) <= BANK_SIZE and load + len(image) <= 0xC000:
        if image:
            chunks.append((load, image))
    else:
        for bank, off in enumerate(range(0, len(image), BANK_SIZE)):
            chunk = image[off:off + BANK_SIZE]
            addr = load if bank == 0 else (bank << 16) | LOAD
            # WLA inserts 40 KB of 0x00 for unused bank numbers (we skip
            # CPU bank 2 so code is not loaded on top of graphics at
            # $022000). Keep the bank index so #[bank(3)] still lands at
            # $032000.
            if bank == 0 or any(chunk):
                payload = _trim_bank(chunk, keep=bank == 0)
                if payload:
                    chunks.append((addr, payload))
        chunks = _stage_high_chunks(chunks, extras)

    out = bytearray(b"Z")
    for addr, payload in chunks + extras:
        out += u24(addr) + u24(len(payload)) + payload
    out += u24(entry) + u24(0)
    return bytes(out)


def _stage_high_chunks(chunks: list[Extra], extras: list[Extra]) -> list[Extra]:
    """Move chunks the loader cannot reach into low RAM and list them in the
    startup code's relocation table."""
    high = [(a, c) for a, c in chunks if a >= LOADER_LIMIT]
    if not high:
        return chunks
    first_addr, first = chunks[0]
    table = first.find(RELOC_MAGIC)
    if table < 0:
        raise ValueError(
            f"code at ${high[0][0]:06X} is beyond the PGZ loader and the "
            "image has no K2 relocation table")
    if len(high) > RELOC_SLOTS:
        raise ValueError(f"more than {RELOC_SLOTS} code banks above $080000")

    taken = [(a, a + len(c)) for a, c in chunks + extras]
    staged: list[Extra] = []
    entries = bytearray()
    for dest, payload in high:
        src = STAGE_FIRST
        while True:
            end = src + len(payload)
            clash = [hi for lo, hi in taken if lo < end and src < hi]
            # An MVN source must not cross a 64 KB bank.
            if not clash and src >> 16 == (end - 1) >> 16:
                break
            src = (max(clash) + 0xFFF) & ~0xFFF if clash else (end >> 16) << 16
            if src + len(payload) > STAGE_END:
                raise ValueError(f"no room below $070000 to stage ${dest:06X}")
        taken.append((src, src + len(payload)))
        staged.append((src, payload))
        entries += u24(dest) + u24(src) + len(payload).to_bytes(2, "little")

    at = table + len(RELOC_MAGIC)
    first = first[:at] + bytes(entries) + first[at + len(entries):]
    low = [(a, c) for a, c in chunks[1:] if a < LOADER_LIMIT]
    return [(first_addr, first)] + low + staged


def _parse_extra(spec: str) -> Extra:
    if ":" not in spec:
        raise argparse.ArgumentTypeError(
            f"extra segment must be ADDR:PATH, got {spec!r}")
    addr_s, path_s = spec.split(":", 1)
    addr = int(addr_s, 0)
    data = Path(path_s).read_bytes()
    return addr, data


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path, help="raw image (wlalink -b)")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--entry", default=hex(LOAD), help="PGZ entry (default $2000)")
    p.add_argument("--load", default=hex(LOAD), help="load address (default $2000)")
    p.add_argument("--extra", action="append", default=[], type=_parse_extra,
                   help="extra chunk ADDR:PATH (repeatable), e.g. 0x20000:gfx.bin")
    args = p.parse_args(argv)
    image = args.binary.read_bytes()
    entry = int(args.entry, 0)
    load = int(args.load, 0)
    args.output.write_bytes(pack_pgz(
        image, entry=entry, load=load, extras=args.extra))
    return 0


if __name__ == "__main__":
    sys.exit(main())

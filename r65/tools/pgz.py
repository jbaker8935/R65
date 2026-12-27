#!/usr/bin/env python3
# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Wrap a WLA-DX program binary as a Foenix PGZ loaded at $2000."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

LOAD = 0x2000
BANK_SIZE = 0xA000


def u24(n: int) -> bytes:
    return n.to_bytes(3, "little")


def pack_pgz(image: bytes, entry: int = LOAD, load: int = LOAD) -> bytes:
    """Wrap a wlalink ``-b`` image as PGZ.

    A single bank (≤40 KB) loads at ``load`` (default ``$2000``). Extra WLA
    banks are concatenated in the image and become extra chunks at
    ``$n0000+$2000``.
    """
    if len(image) <= BANK_SIZE and load + len(image) <= 0xC000:
        return b"Z" + u24(load) + u24(len(image)) + image + u24(entry) + u24(0)
    out = bytearray(b"Z")
    off = 0
    bank = 0
    while off < len(image):
        chunk = image[off:off + BANK_SIZE]
        addr = (bank << 16) | LOAD
        if bank == 0:
            addr = load
        out += u24(addr) + u24(len(chunk)) + chunk
        off += BANK_SIZE
        bank += 1
    out += u24(entry) + u24(0)
    return bytes(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path, help="raw image (wlalink -b)")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--entry", default=hex(LOAD), help="PGZ entry (default $2000)")
    p.add_argument("--load", default=hex(LOAD), help="load address (default $2000)")
    args = p.parse_args(argv)
    image = args.binary.read_bytes()
    entry = int(args.entry, 0)
    load = int(args.load, 0)
    args.output.write_bytes(pack_pgz(image, entry=entry, load=load))
    return 0


if __name__ == "__main__":
    sys.exit(main())

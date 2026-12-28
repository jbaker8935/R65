# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""PGZ extra SRAM chunks at fixed addresses."""
from r65.tools.pgz import pack_pgz, BANK_SIZE


def _chunks(pgz: bytes) -> list[tuple[int, bytes]]:
    out, i = [], 1
    while True:
        addr = int.from_bytes(pgz[i:i + 3], "little")
        n = int.from_bytes(pgz[i + 3:i + 6], "little")
        i += 6
        if n == 0:
            return out
        out.append((addr, pgz[i:i + n]))
        i += n


def test_pack_pgz_extra_chunk():
    image = b"\x78\x18\xfb" + bytes(100)
    gfx = b"\xAA" * 16
    pgz = pack_pgz(image, extras=[(0x20000, gfx)])
    assert pgz[0:1] == b"Z"
    load = int.from_bytes(pgz[1:4], "little")
    assert load == 0x2000
    n = int.from_bytes(pgz[4:7], "little")
    assert n == len(image)
    off = 7 + n
    extra_addr = int.from_bytes(pgz[off:off + 3], "little")
    extra_len = int.from_bytes(pgz[off + 3:off + 6], "little")
    assert extra_addr == 0x20000
    assert extra_len == 16
    assert pgz[off + 6:off + 6 + 16] == gfx


def test_pack_pgz_multi_bank_then_extra():
    image = bytes(BANK_SIZE) + b"\x01" * 8
    extra = b"XYZ"
    pgz = pack_pgz(image, extras=[(0x56000, extra)])
    chunks = _chunks(pgz)
    assert chunks[0][0] == 0x2000
    assert chunks[1] == (0x012000, b"\x01" * 8)
    assert chunks[2] == (0x56000, extra)


def test_pack_pgz_trims_trailing_zeros():
    image = b"\x78\x18" + bytes(BANK_SIZE - 2) + b"\x01" + bytes(BANK_SIZE - 1)
    chunks = _chunks(pack_pgz(image))
    assert chunks[0] == (0x2000, b"\x78\x18")
    assert chunks[1] == (0x012000, b"\x01")


def test_pack_pgz_skips_empty_bank_2():
    # banks 0,1 used, 2 empty, 3 has 4 bytes — skip the $022000 hole
    image = b"\x78" * BANK_SIZE + b"\x01" * BANK_SIZE + bytes(BANK_SIZE) + b"\x02\x03"
    pgz = pack_pgz(image)
    off = 1
    addrs = []
    while off + 6 <= len(pgz):
        addr = int.from_bytes(pgz[off:off + 3], "little")
        n = int.from_bytes(pgz[off + 3:off + 6], "little")
        if n == 0:
            break
        addrs.append(addr)
        off += 6 + n
    assert addrs == [0x2000, 0x012000, 0x032000]

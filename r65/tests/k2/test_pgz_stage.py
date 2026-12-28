"""Code banks above the PGZ loader's 512 KB reach are staged low."""

import pytest

from r65.tools.pgz import BANK_SIZE, RELOC_MAGIC, pack_pgz


def _segments(pgz: bytes) -> dict[int, bytes]:
    out, i = {}, 1
    while True:
        addr = int.from_bytes(pgz[i:i + 3], "little")
        n = int.from_bytes(pgz[i + 3:i + 6], "little")
        i += 6
        if n == 0:
            return out
        out[addr] = pgz[i:i + n]
        i += n


def _image(high_bank: int, table: bool = True) -> bytes:
    bank0 = bytearray(BANK_SIZE)
    if table:
        bank0[16:16 + len(RELOC_MAGIC)] = RELOC_MAGIC
    return bytes(bank0) + bytes(BANK_SIZE * (high_bank - 1)) + b"\x5a" * 100


def test_high_bank_is_staged_below_the_loader_limit():
    segs = _segments(pack_pgz(_image(10), extras=[(0x20000, b"g" * 0x4680)]))
    assert 0x0A2000 not in segs
    assert all(a + len(d) <= 0x70000 for a, d in segs.items())
    at = 16 + len(RELOC_MAGIC)
    entry = segs[0x2000][at:at + 8]
    dest = int.from_bytes(entry[:3], "little")
    src = int.from_bytes(entry[3:6], "little")
    count = int.from_bytes(entry[6:], "little")
    assert (dest, count) == (0x0A2000, 100)
    assert segs[src] == b"\x5a" * 100
    assert src >= 0x24680


def test_high_bank_without_a_relocation_table_is_an_error():
    with pytest.raises(ValueError, match="relocation table"):
        pack_pgz(_image(10, table=False))

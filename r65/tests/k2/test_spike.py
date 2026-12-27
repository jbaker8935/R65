# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P1 gate: WLA-only takeover stub writes OK at $070000 after `/- spike`."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import (
    ROOT, assemble_link, pack_pgz, skip_no_mame, skip_no_wla, MAME,
)

SPIKE = Path(__file__).with_name("spike.s")


@skip_no_wla
def test_spike_assembles(tmp_path):
    binary, _sym = assemble_link(SPIKE, tmp_path, name="spike")
    assert binary.stat().st_size > 64
    assert binary.stat().st_size < 0xA000
    pgz = pack_pgz(binary, tmp_path / "spike.pgz")
    data = pgz.read_bytes()
    assert data[:1] == b"Z"
    load = int.from_bytes(data[1:4], "little")
    assert load == 0x2000


@skip_no_mame
def test_spike_writes_ok_on_text_plane(tmp_path):
    binary, sym = assemble_link(SPIKE, tmp_path, name="spike")
    pgz = pack_pgz(binary, tmp_path / "spike.pgz")
    from r65.tools.k2run import main as k2run
    rc = k2run([
        "--pgz", str(pgz),
        "--name", "spike",
        "--mame", str(MAME),
        "--out", str(tmp_path / "run"),
        "--wait-text", "OK",
        "--snapshot", "spike",
        "--sym", str(sym),
        "--timeout", "90",
    ])
    assert rc == 0, (tmp_path / "run" / "mame" / "probe.log").read_text(
        encoding="utf-8", errors="replace")

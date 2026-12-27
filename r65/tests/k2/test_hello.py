# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P2/P3 gate: an R65 program prints Hello, K2! on the text plane."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import (
    compile_k2, pack_pgz, skip_no_mame, skip_no_wla, MAME, ROOT,
)

HELLO = Path(__file__).with_name("hello.r65")


@skip_no_wla
def test_hello_compiles_without_snes_header(tmp_path):
    binary, _sym = compile_k2(HELLO, tmp_path, name="hello")
    asm = (tmp_path / "hello.asm").read_text(encoding="utf-8")
    assert ".SNESHEADER" not in asm
    assert "$7E" not in asm
    assert "$4211" not in asm
    assert "k2_crt.s" in asm
    data = binary.read_bytes()
    assert data[:1] == bytes([0x78])  # SEI at $2000
    assert b"Hello, K2!" in data


@skip_no_mame
def test_hello_prints_on_text_plane(tmp_path):
    binary, sym = compile_k2(HELLO, tmp_path, name="hello")
    pgz = pack_pgz(binary, tmp_path / "hello.pgz")
    from r65.tools.k2run import main as k2run
    rc = k2run([
        "--pgz", str(pgz),
        "--name", "hello",
        "--mame", str(MAME),
        "--out", str(tmp_path / "run"),
        "--wait-text", "Hello, K2!",
        "--snapshot", "hello",
        "--sym", str(sym),
        "--timeout", "90",
    ])
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"

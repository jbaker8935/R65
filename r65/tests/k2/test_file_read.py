# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P6: native K2 program reads HELLO.TXT and a multi-cluster file from SD."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import (
    compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla, ROOT,
)

FILEREAD = Path(__file__).with_name("fileread.r65")


@skip_no_wla
def test_fileread_compiles(tmp_path):
    binary, _sym = compile_k2(FILEREAD, tmp_path, name="fileread")
    asm = (tmp_path / "fileread.asm").read_text(encoding="utf-8")
    assert ".SNESHEADER" not in asm
    assert "k2_file.s" in asm
    assert "k2file.bin" in (ROOT / "stdlib" / "k2" / "asm" / "k2_file.s").read_text()
    size = binary.stat().st_size
    assert size > 7005
    assert size < 0xA000, f"fileread.bin {size} overruns $2000-$BFFF"


@skip_no_mame
def test_fileread_prints_contents(tmp_path):
    binary, sym = compile_k2(FILEREAD, tmp_path, name="fileread")
    pgz = pack_pgz(binary, tmp_path / "fileread.pgz")
    hello = tmp_path / "hello.txt"
    hello.write_bytes(b"HELLO-K2")
    big = tmp_path / "big.bin"
    big.write_bytes(bytes(i & 0xFF for i in range(2000)))
    rc = run_k2(
        pgz, "fileread",
        [
            {"op": "wait_text", "text": "OK", "timeout": 40},
            {"op": "wait_text", "text": "HELLO-K2", "timeout": 20},
            {"op": "wait_text", "text": "MISS", "timeout": 10},
            {"op": "wait_text", "text": "CLUS", "timeout": 20},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        extra_files=[(hello, "HELLO.TXT"), (big, "BIG.BIN")],
        timeout=90,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"

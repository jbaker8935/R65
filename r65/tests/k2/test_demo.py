# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Done-when gate: list SD, echo keys, mouse click, save a file the host reads."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla

DEMO = Path(__file__).with_name("demo.r65")


@skip_no_wla
def test_demo_fits_bank0(tmp_path):
    binary, _sym = compile_k2(DEMO, tmp_path, name="demo")
    assert binary.stat().st_size < 0xA000, binary.stat().st_size


@skip_no_mame
def test_demo_lists_echoes_clicks_and_saves(tmp_path):
    binary, sym = compile_k2(DEMO, tmp_path, name="demo")
    pgz = pack_pgz(binary, tmp_path / "demo.pgz")
    extra = tmp_path / "hello.txt"
    extra.write_bytes(b"HELLO-K2")
    rc = run_k2(
        pgz, "demo",
        [
            {"op": "wait_text", "text": "DIR", "timeout": 40},
            {"op": "wait_text", "text": "READY", "timeout": 10},
            {"op": "key", "name": "A", "hold": 0.5, "after": 0.4},
            {"op": "wait_text", "text": "a", "timeout": 10},
            {"op": "wait", "secs": 1},
            {"op": "mouse_button", "name": "Left Button", "hold": 0.5, "after": 0.4},
            {"op": "wait_text", "text": "SAVED", "timeout": 20},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        extra_files=[(extra, "HELLO.TXT")],
        timeout=120,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"
    from r65.tools.k2img import read_file
    data = read_file(tmp_path / "run" / "card.img", "OUT.TXT")
    assert data.startswith(b"k2-demo")

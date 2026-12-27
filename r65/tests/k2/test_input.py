# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P4/P5: optical keyboard (shift, arrows) and PS/2 mouse in MAME."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla

ECHO = Path(__file__).with_name("echo.r65")


@skip_no_wla
def test_echo_compiles(tmp_path):
    binary, _sym = compile_k2(ECHO, tmp_path, name="echo")
    asm = (tmp_path / "echo.asm").read_text(encoding="utf-8")
    assert ".SNESHEADER" not in asm
    assert "input.r65" in (ECHO.read_text())
    assert binary.stat().st_size < 0xA000


@skip_no_mame
def test_echo_keys_shift_arrows_mouse(tmp_path):
    binary, sym = compile_k2(ECHO, tmp_path, name="echo")
    pgz = pack_pgz(binary, tmp_path / "echo.pgz")
    rc = run_k2(
        pgz, "echo",
        [
            {"op": "wait_text", "text": "READY", "timeout": 25},
            {"op": "key", "name": "A", "hold": 0.5, "after": 0.4},
            {"op": "wait_text", "text": "a", "timeout": 10},
            {"op": "key", "name": "L SHIFT", "down": True},
            {"op": "key", "name": "A", "hold": 0.5, "after": 0.3},
            {"op": "key", "name": "L SHIFT", "down": False},
            {"op": "wait_text", "text": "A", "timeout": 10},
            {"op": "key", "name": "LEFT", "hold": 0.5, "after": 0.3},
            {"op": "wait_text", "text": "LEFT", "timeout": 10},
            {"op": "wait", "secs": 1},
            {"op": "wait_text", "text": "MOUSE", "timeout": 10},
            {"op": "mouse_button", "name": "Left Button", "hold": 0.4, "after": 0.3},
            {"op": "wait_text", "text": "CLICK", "timeout": 10},
            {"op": "snapshot", "name": "echo"},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        timeout=90,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"

# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P9: FPU, SOF hook, extra PGZ bank."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla

FPU = Path(__file__).with_name("fpu.r65")
IRQ = Path(__file__).with_name("irqhook.r65")
BANK = Path(__file__).with_name("bank1.r65")


def _wait_ok(source: Path, tmp_path, name: str, timeout: int = 40) -> None:
    binary, sym = compile_k2(source, tmp_path, name=name)
    pgz = pack_pgz(binary, tmp_path / f"{name}.pgz")
    rc = run_k2(
        pgz, name,
        [
            {"op": "wait_text", "text": "OK", "timeout": timeout},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        timeout=90,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"


@skip_no_wla
def test_fpu_compiles(tmp_path):
    binary, _sym = compile_k2(FPU, tmp_path, name="fpu")
    assert binary.stat().st_size < 0xA000


@skip_no_mame
def test_fpu_one_plus_one(tmp_path):
    _wait_ok(FPU, tmp_path, "fpu")


@skip_no_wla
def test_irqhook_compiles(tmp_path):
    compile_k2(IRQ, tmp_path, name="irqhook")


@skip_no_mame
def test_sof_hook_runs(tmp_path):
    _wait_ok(IRQ, tmp_path, "irqhook")


@skip_no_wla
def test_bank1_image_has_two_chunks(tmp_path):
    binary, _sym = compile_k2(BANK, tmp_path, name="bank1")
    from r65.tools.pgz import pack_pgz as pack, BANK_SIZE
    image = binary.read_bytes()
    assert len(image) > BANK_SIZE
    pgz = pack(image)
    # Two data chunks: bank 0 at $2000, bank 1 at $012000
    assert pgz[0:1] == b"Z"
    assert int.from_bytes(pgz[1:4], "little") == 0x2000
    n0 = int.from_bytes(pgz[4:7], "little")
    second = 1 + 3 + 3 + n0
    assert int.from_bytes(pgz[second:second + 3], "little") == 0x012000


@skip_no_mame
def test_bank1_far_call(tmp_path):
    _wait_ok(BANK, tmp_path, "bank1")

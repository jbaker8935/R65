# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""K2 flat-memory spikes: extra banks, $080000 RAM, PGZ extras, VIA, sprites."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla
from r65.tools.pgz import pack_pgz as pack_bytes

HERE = Path(__file__).parent


def _ok(source: Path, tmp_path: Path, name: str, *, extras=None, extra_files=None) -> None:
    binary, sym = compile_k2(source, tmp_path, name=name)
    pgz = tmp_path / f"{name}.pgz"
    if extras:
        pgz.write_bytes(pack_bytes(binary.read_bytes(), extras=extras))
    else:
        pack_pgz(binary, pgz)
    rc = run_k2(
        pgz, name,
        [
            {"op": "wait_text", "text": "OK", "timeout": 25},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        extra_files=extra_files,
        timeout=90,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"


@skip_no_wla
def test_far_ram_compiles(tmp_path):
    binary, _ = compile_k2(HERE / "far_ram.r65", tmp_path, name="far_ram")
    asm = (tmp_path / "far_ram.asm").read_text(encoding="utf-8")
    assert "ram.08" in asm


@skip_no_wla
def test_bank_const_has_two_chunks(tmp_path):
    binary, _ = compile_k2(HERE / "bank_const.r65", tmp_path, name="bank_const")
    from r65.tools.pgz import BANK_SIZE
    image = binary.read_bytes()
    assert len(image) > BANK_SIZE
    pgz = pack_bytes(image)
    i = 1
    addr = int.from_bytes(pgz[i:i + 3], "little")
    n = int.from_bytes(pgz[i + 3:i + 6], "little")
    assert addr == 0x2000
    i += 6 + n
    assert int.from_bytes(pgz[i:i + 3], "little") == 0x012000


@skip_no_wla
def test_pgz_extra_image_contains_chunk(tmp_path):
    binary, _ = compile_k2(HERE / "pgz_extra.r65", tmp_path, name="pgz_extra")
    blob = b"\xAA\xBB\xCC\xDD"
    pgz = pack_bytes(binary.read_bytes(), extras=[(0x20000, blob)])
    assert pgz[0:1] == b"Z"
    assert blob in pgz


@skip_no_wla
def test_via_irq_compiles(tmp_path):
    compile_k2(HERE / "via_irq.r65", tmp_path, name="via_irq")


@skip_no_wla
def test_ram_zero_compiles(tmp_path):
    compile_k2(HERE / "ram_zero.r65", tmp_path, name="ram_zero")


@skip_no_wla
def test_quit_ok_compiles(tmp_path):
    compile_k2(HERE / "quit_ok.r65", tmp_path, name="quit_ok")


@skip_no_wla
def test_spr_bank1_compiles(tmp_path):
    compile_k2(HERE / "spr_bank1.r65", tmp_path, name="spr_bank1")


@skip_no_mame
def test_far_ram_roundtrip(tmp_path):
    _ok(HERE / "far_ram.r65", tmp_path, "farram")


@skip_no_mame
def test_bank_const_far_call(tmp_path):
    _ok(HERE / "bank_const.r65", tmp_path, "bankfar")


@skip_no_mame
def test_pgz_extra_lands(tmp_path):
    _ok(HERE / "pgz_extra.r65", tmp_path, "pgzextra",
        extras=[(0x20000, b"\xAA\xBB\xCC\xDD")])


@skip_no_mame
def test_via_timer_irq(tmp_path):
    _ok(HERE / "via_irq.r65", tmp_path, "viairq")


@skip_no_mame
def test_ram_bank8_zero_on_boot(tmp_path):
    # Cannot poison $080000 from Lua before takeover: kernel-mode core2x_w
    # uses the low 16 bits, so a fill at $080000 overwrites $0000-$2FFF.
    _ok(HERE / "ram_zero.r65", tmp_path, "ramzero")


@skip_no_mame
def test_quit_software_reset(tmp_path):
    binary, sym = compile_k2(HERE / "quit_ok.r65", tmp_path, name="quit_ok")
    pgz = pack_pgz(binary, tmp_path / "quit_ok.pgz")
    rc = run_k2(
        pgz, "quitok",
        [
            {"op": "wait_text", "text": "BYE", "timeout": 25},
            {"op": "wait", "secs": 3},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        timeout=90,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"


@skip_no_mame
def test_sprite_bank1_registers(tmp_path):
    _ok(HERE / "spr_bank1.r65", tmp_path, "sprbank1")

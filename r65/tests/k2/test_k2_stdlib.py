# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""MAME gates for stdlib/k2 memtext, mem, tile, midi, file seek."""
from __future__ import annotations

from pathlib import Path

from r65.tests.k2.conftest import compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla

HERE = Path(__file__).parent


def _ok(source: Path, tmp_path: Path, name: str, *, extra_files=None) -> None:
    binary, sym = compile_k2(source, tmp_path, name=name)
    pgz = pack_pgz(binary, tmp_path / f"{name}.pgz")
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
def test_mt_ok_compiles(tmp_path):
    compile_k2(HERE / "mt_ok.r65", tmp_path, name="mt_ok")


@skip_no_wla
def test_mem_ok_compiles(tmp_path):
    compile_k2(HERE / "mem_ok.r65", tmp_path, name="mem_ok")


@skip_no_wla
def test_tile_ok_compiles(tmp_path):
    compile_k2(HERE / "tile_ok.r65", tmp_path, name="tile_ok")


@skip_no_wla
def test_midi_ok_compiles(tmp_path):
    compile_k2(HERE / "midi_ok.r65", tmp_path, name="midi_ok")


@skip_no_wla
def test_file_seek_compiles(tmp_path):
    compile_k2(HERE / "file_seek.r65", tmp_path, name="file_seek")


@skip_no_mame
def test_memtext_write(tmp_path):
    _ok(HERE / "mt_ok.r65", tmp_path, "mtok")


@skip_no_mame
def test_far_copy_fill(tmp_path):
    _ok(HERE / "mem_ok.r65", tmp_path, "memok")


@skip_no_mame
def test_tile_registers(tmp_path):
    _ok(HERE / "tile_ok.r65", tmp_path, "tileok")


@skip_no_mame
def test_midi_fifo_write(tmp_path):
    _ok(HERE / "midi_ok.r65", tmp_path, "midiok")


@skip_no_mame
def test_file_load_at_offset(tmp_path):
    dat = tmp_path / "SEEK.DAT"
    dat.write_bytes(b"ABCD" + b"EFGH" + b"XXXX")
    _ok(HERE / "file_seek.r65", tmp_path, "fileseek",
        extra_files=[(dat, "SEEK.DAT")])

# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P2: --target k2 emits no SNES header/vectors and uses the K2 memory map."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
HELLO = Path(__file__).with_name("hello.r65")
R65C = shutil.which("r65c") or sys.executable


def _r65c_cmd() -> list[str]:
    if shutil.which("r65c"):
        return ["r65c"]
    return [sys.executable, "-m", "r65.compiler.main"]


def _compile(tmp_path: Path, source: Path, target: str = "k2") -> str:
    out = tmp_path / "main.asm"
    r = subprocess.run(
        _r65c_cmd() + [str(source),
         "--target", target, "-o", str(out),
         "-I", str(ROOT), "-I", str(ROOT / "stdlib"), "--no-manifest"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    return out.read_text(encoding="utf-8")


def test_k2_asm_has_no_snes_header(tmp_path):
    asm = _compile(tmp_path, HELLO)
    assert ".SNESHEADER" not in asm
    assert "$7E" not in asm
    assert "$4211" not in asm
    assert "k2_crt.s" in asm or "k2_crt_start" in asm
    assert "SLOTSIZE $A000" in asm or "SLOT 0 $2000" in asm


def test_k2_allows_bank_auto(tmp_path):
    src = tmp_path / "ba.r65"
    src.write_text(
        '#[lowram]\nstatic mut FLAG: u8;\n'
        '#[bank(auto)]\nfn other() { FLAG = 1; }\n'
        '#[bank(0)]\n#[entry]\nfn main() { other(); }\n',
        encoding="utf-8",
    )
    asm = _compile(tmp_path, src)
    assert "BANKSTOTAL 5" in asm or ".BANK 4" in asm


def test_k2_auto_ram_starts_at_80000(tmp_path):
    src = tmp_path / "ram.r65"
    src.write_text(
        '#[ram]\nstatic mut BUF: [u8; 4];\n'
        '#[ram(0x020000)]\nstatic mut GFX: [u8; 4];\n'
        '#[entry]\nfn main() { BUF[0] = 1; GFX[0] = 2; }\n',
        encoding="utf-8",
    )
    asm = _compile(tmp_path, src)
    assert "ram.08" in asm or "$080000" in asm or "ORGA $0000" in asm
    assert "ram.02" in asm or "$020000" in asm
    assert 'RAMSECTION "ram.08"' in asm and "SLOT 11" in asm
    assert 'RAMSECTION "ram.02"' in asm and "SLOT 5" in asm


def test_k2_allows_bank_1(tmp_path):
    src = tmp_path / "b1.r65"
    src.write_text(
        '#[lowram]\nstatic mut FLAG: u8;\n'
        '#[bank(1)]\nfn other() { FLAG = 1; }\n'
        '#[bank(0)]\n#[entry]\nfn main() { other(); }\n',
        encoding="utf-8",
    )
    asm = _compile(tmp_path, src)
    assert "BANKSTOTAL 2" in asm


def test_k2_far_immediate_add_is_16bit(tmp_path):
    src = tmp_path / "faradd.r65"
    src.write_text(
        '#[lowram]\nstatic mut P: far *u8;\n'
        '#[entry]\nfn main() {\n'
        '    let n: u16 = 8;\n'
        '    P = (0xF01900 as far *u8) + n;\n'
        '}\n',
        encoding="utf-8",
    )
    asm = _compile(tmp_path, src)
    assert "LDA #$F01900" not in asm
    assert "LDA #$1900" in asm


def test_k2_rejects_interrupt(tmp_path):
    src = tmp_path / "irq.r65"
    src.write_text(
        '#[interrupt(irq)]\nfn h() {}\n#[entry]\nfn main() {}\n',
        encoding="utf-8",
    )
    r = subprocess.run(
        _r65c_cmd() + [str(src),
         "--target", "k2", "-o", str(tmp_path / "x.asm"), "--no-manifest"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
    )
    assert r.returncode != 0
    assert "interrupt" in (r.stderr + r.stdout).lower()


def test_k2_rejects_snesrom(tmp_path):
    src = tmp_path / "bad.r65"
    src.write_text('#[snesrom(name="NO")]\n#[entry]\nfn main() {}\n', encoding="utf-8")
    r = subprocess.run(
        _r65c_cmd() + [str(src),
         "--target", "k2", "-o", str(tmp_path / "x.asm"), "--no-manifest"],
        cwd=str(ROOT), capture_output=True, text=True, timeout=30,
    )
    assert r.returncode != 0
    assert "snesrom" in (r.stderr + r.stdout).lower()

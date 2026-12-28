# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Shared fixtures for K2 MAME tests. Skip when WLA-DX or MAME is missing."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
ASM_DIR = ROOT / "stdlib" / "k2" / "asm"
MAME = Path(os.environ.get("MAME", str(Path.home() / "code" / "mame" / "f256k")))
WLA = shutil.which("wla-65816")
WLALINK = shutil.which("wlalink")


def wla_available() -> bool:
    return bool(WLA and WLALINK)


def mame_available() -> bool:
    return MAME.is_file()


skip_no_wla = pytest.mark.skipif(not wla_available(), reason="wla-65816/wlalink not available")
skip_no_mame = pytest.mark.skipif(
    not (wla_available() and mame_available()),
    reason="WLA-DX or MAME f256k not available",
)


def assemble_link(src: Path, build: Path, *, name: str = "prog") -> tuple[Path, Path]:
    """Assemble one .s (with CRT) to a raw binary at $2000 plus a .sym."""
    build.mkdir(parents=True, exist_ok=True)
    obj = build / f"{name}.o"
    link = build / f"{name}.link"
    binary = build / f"{name}.bin"
    sym = build / f"{name}.sym"
    subprocess.run(
        [WLA, "-I", str(ASM_DIR), "-o", str(obj), str(src)],
        check=True, cwd=str(build),
    )
    link.write_text(f"[objects]\n{obj}\n", encoding="utf-8")
    subprocess.run(
        [WLALINK, "-b", "-S", str(link), str(binary)],
        check=True, cwd=str(build),
    )
    produced_sym = build / f"{name}.sym"
    if not produced_sym.is_file():
        # wlalink writes <output>.sym next to the binary
        produced_sym = binary.with_suffix(".sym")
    return binary, produced_sym if produced_sym.is_file() else sym


def pack_pgz(binary: Path, pgz: Path) -> Path:
    from r65.tools.pgz import pack_pgz
    pgz.write_bytes(pack_pgz(binary.read_bytes()))
    return pgz


_R65C_BIN = shutil.which("r65c")
R65C = [_R65C_BIN] if _R65C_BIN else [sys.executable, "-m", "r65.compiler.main"]


def compile_k2(source: Path, build: Path, *, name: str = "prog") -> tuple[Path, Path]:
    """Compile an R65 program for --target k2 to a $2000 binary plus .sym."""
    build.mkdir(parents=True, exist_ok=True)
    asm = build / f"{name}.asm"
    obj = build / f"{name}.o"
    link = build / f"{name}.link"
    binary = build / f"{name}.bin"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    subprocess.run(
        R65C + [str(source), "--target", "k2", "-o", str(asm),
                "-I", str(ROOT), "-I", str(ROOT / "stdlib"), "--no-manifest"],
        check=True, cwd=str(build), env=env,
    )
    subprocess.run(
        [WLA, "-I", str(ASM_DIR), "-o", str(obj), str(asm)],
        check=True, cwd=str(build),
    )
    link.write_text(f"[objects]\n{obj}\n", encoding="utf-8")
    subprocess.run(
        [WLALINK, "-b", "-S", str(link), str(binary)],
        check=True, cwd=str(build),
    )
    return binary, binary.with_suffix(".sym")


def run_k2(pgz, name, commands, out, *, mame=MAME, sym=None, timeout=90,
           extra_files=None, pre_commands=None) -> int:
    """Build a card image, run MAME with the Lua harness, return 0 on pass.

    extra_files: list of (Path, name_on_card) copied into the FAT root.
    card.img is written to ``out / "card.img"`` so a later host read sees
    MAME's writes.
    """
    from r65.tools.k2img import create_image
    from r65.tools.k2run import HARNESS, _passed, run_mame, write_job

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    mame_out = out / "mame"
    img = out / "card.img"
    files = [(Path(pgz), f"{name}.pgz")]
    if extra_files:
        files.extend(extra_files)
    create_image(img, files)
    job = out / "job.lua"
    write_job(job, out=mame_out, app=name, sym=sym, commands=commands,
              pre_commands=pre_commands)
    try:
        rc = run_mame(
            mame=mame, img=img, out=mame_out, play=False,
            harness=HARNESS, job=job, timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return 1
    log = mame_out / "probe.log"
    if log.is_file():
        sys.stderr.write(log.read_text(encoding="utf-8", errors="replace"))
    if not _passed(mame_out):
        return 1 if rc == 0 else rc
    return 0


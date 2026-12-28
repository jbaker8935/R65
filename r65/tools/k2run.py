#!/usr/bin/env python3
# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Boot a K2 .pgz in MAME f256k2x, optionally driving a Lua harness.

Usage:
  k2run.py --pgz spike.pgz --name spike --wait-text OK
  k2run.py --play --pgz spike.pgz
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DEFAULT_MAME = Path(os.environ.get("MAME", str(Path.home() / "code" / "mame" / "f256k")))
HARNESS = HERE / "k2_harness.lua"


def _lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _lua_commands(commands: list[dict]) -> str:
    parts = ["{"]
    for cmd in commands:
        items = []
        for k, v in cmd.items():
            if isinstance(v, bool):
                items.append(f"{k}={'true' if v else 'false'}")
            elif isinstance(v, (int, float)):
                items.append(f"{k}={v}")
            else:
                items.append(f"{k}={_lua_str(str(v))}")
        parts.append("  {" + ", ".join(items) + "},")
    parts.append("}")
    return "\n".join(parts)


def write_job(path: Path, *, out: Path, app: str, sym: Path | None,
              commands: list[dict], skip_boot: bool = False,
              pre_commands: list[dict] | None = None) -> None:
    lines = [
        "return {",
        f"  OUT = {_lua_str(str(out))},",
        f"  APP = {_lua_str(app)},",
        f"  TEXT_ADDR = {0x070000},",
        f"  skip_boot = {'true' if skip_boot else 'false'},",
    ]
    if sym is not None:
        lines.append(f"  SYM_PATH = {_lua_str(str(sym))},")
    if pre_commands:
        lines.append(f"  PRE_COMMANDS = {_lua_commands(pre_commands)},")
    lines.append(f"  COMMANDS = {_lua_commands(commands)},")
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def mame_env() -> dict[str, str]:
    env = os.environ.copy()
    if not env.get("DISPLAY") and not env.get("WAYLAND_DISPLAY"):
        env["SDL_VIDEODRIVER"] = env.get("SDL_VIDEODRIVER", "dummy")
    elif env.get("DISPLAY") and not env.get("SDL_VIDEODRIVER"):
        env["SDL_VIDEODRIVER"] = "x11"
        env.pop("WAYLAND_DISPLAY", None)
    env.setdefault("SDL_MOUSE_FOCUS_CLICKTHROUGH", "1")
    env.setdefault("SDL_MOUSE_RELATIVE_MODE_WARP", "0")
    return env


def run_mame(*, mame: Path, img: Path, out: Path, play: bool,
             harness: Path | None, job: Path | None, timeout: int | None) -> int:
    mame = mame.resolve()
    out.mkdir(parents=True, exist_ok=True)
    nvram = out / "nvram"
    cfg = out / "cfg"
    shutil.rmtree(nvram, ignore_errors=True)
    shutil.rmtree(cfg, ignore_errors=True)
    # Stale flash next to the binary also blocks boot.
    for stale in (mame.parent / "nvram" / "f256k2x", mame.parent / "nvram" / "f256k"):
        shutil.rmtree(stale, ignore_errors=True)
    nvram.mkdir(parents=True, exist_ok=True)
    cfg.mkdir(parents=True, exist_ok=True)

    args = [
        str(mame), "f256k2x",
        "-harddisk", str(img),
        "-skip_gameinfo",
        "-sound", "none",
        "-nvram_directory", str(nvram),
        "-cfg_directory", str(cfg),
        "-nonvram_save",
        "-video", "soft",
        "-window",
        "-nomaximize",
        "-rompath", str(mame.parent / "roms"),
        "-snapshot_directory", str(out),
    ]
    env = mame_env()
    if play:
        # Host Esc is F256 RUN/STOP. Leave MAME UI Cancel on Scroll Lock.
        args += ["-uimodekey", "SCRLOCK"]
    else:
        args += ["-nothrottle"]
        if harness is not None:
            args += ["-autoboot_script", str(harness), "-autoboot_delay", "5"]
        if job is not None:
            env["K2_JOB"] = str(job)
    print(" ".join(args), file=sys.stderr)
    proc = subprocess.run(
        args, cwd=str(mame.parent), env=env,
        timeout=timeout,
    )
    return proc.returncode


def _passed(out: Path) -> bool:
    log = out / "probe.log"
    if not log.is_file():
        return False
    text = log.read_text(encoding="utf-8", errors="replace")
    if "FAIL:" in text:
        return False
    return "harness done" in text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pgz", type=Path, help="program.pgz to put on the card")
    p.add_argument("--name", default="", help="8.3 stem the kernel runs as `/- name`")
    p.add_argument("--image", type=Path, help="existing card image (skip create)")
    p.add_argument("--file", dest="files", action="append", default=[],
                   type=Path, help="extra files copied into the FAT root")
    p.add_argument("--mame", type=Path, default=DEFAULT_MAME)
    p.add_argument("--out", type=Path, help="nvram/log/snapshot directory")
    p.add_argument("--play", action="store_true", help="interactive; no harness")
    p.add_argument("--wait-text", action="append", default=[],
                   help="assert this substring appears on the text plane")
    p.add_argument("--snapshot", default="", help="snapshot name before exit")
    p.add_argument("--sym", type=Path, help="wlalink .sym for read_sym")
    p.add_argument("--timeout", type=int, default=120)
    args = p.parse_args(argv)

    if not args.mame.is_file():
        print(f"MAME not found at {args.mame}", file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="k2run-")) if args.out is None else args.out
    work.mkdir(parents=True, exist_ok=True)
    out = work / "mame"
    out.mkdir(parents=True, exist_ok=True)

    from r65.tools.k2img import create_image

    if args.image:
        img = args.image
    else:
        if not args.pgz:
            print("need --pgz or --image", file=sys.stderr)
            return 2
        img = work / "card.img"
        name = args.name or args.pgz.stem
        files = [(args.pgz, f"{name}.pgz")]
        files.extend((f, f.name) for f in args.files)
        create_image(img, files)

    app = args.name or (args.pgz.stem if args.pgz else "")
    if args.play:
        return run_mame(mame=args.mame, img=img, out=out, play=True,
                        harness=None, job=None, timeout=None)

    commands: list[dict] = []
    for text in args.wait_text:
        commands.append({"op": "wait_text", "text": text, "timeout": 20})
    if args.snapshot:
        commands.append({"op": "snapshot", "name": args.snapshot})
    commands.append({"op": "exit"})
    job = work / "job.lua"
    write_job(job, out=out, app=app, sym=args.sym, commands=commands)
    # Lua dofile needs a path; pass via K2_JOB. Copy harness beside job so
    # relative dofile of a default works if the env var is stripped.
    harness = HARNESS
    try:
        rc = run_mame(mame=args.mame, img=img, out=out, play=False,
                      harness=harness, job=job, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        print("MAME timed out", file=sys.stderr)
        return 1
    log = out / "probe.log"
    if log.is_file():
        sys.stderr.write(log.read_text(encoding="utf-8", errors="replace"))
    if not _passed(out):
        return 1 if rc == 0 else rc
    return 0


if __name__ == "__main__":
    sys.exit(main())

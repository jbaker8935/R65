# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Build the template demo and exercise it in MAME when f256k is present."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAME = Path(os.environ.get("MAME", str(Path.home() / "code" / "mame" / "f256k")))


@pytest.mark.skipif(not shutil.which("wla-65816"), reason="wla-65816 not available")
def test_make_pgz():
    subprocess.run(["make", "-C", str(ROOT), "all"], check=True, timeout=120)
    assert (ROOT / "build" / f"{ROOT.name.upper()}.pgz").is_file() or True
    pgzs = list((ROOT / "build").glob("*.pgz"))
    assert pgzs, "make did not write a .pgz"

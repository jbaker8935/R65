# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P6 identity gate: our shipped k2file.bin matches 64tass of k2lib.

This IS the WLA-origin identity gate: we ship the proven $C000 image rather
than a 4k-line 64tass→WLA syntax rewrite.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from r65.tests.k2.conftest import ROOT

K2LIB = Path("/home/john/code/k2lib")
BLOB = ROOT / "stdlib" / "k2" / "asm" / "k2file.bin"
TASS = shutil.which("64tass") or "/usr/bin/64tass"


@pytest.mark.skipif(not Path(TASS).is_file(), reason="64tass not available")
def test_k2file_bin_matches_64tass(tmp_path):
    src = K2LIB / "src" / "k2file.asm"
    out = tmp_path / "k2file.bin"
    subprocess.run(
        [
            TASS, "-q", "-Wall", "-Wno-portable", "-b",
            "-Wno-strict-bool", "-Wno-implied-reg",
            "-D", "sd.SD_WAIT=1", "--output-section=file",
            "-o", str(out), str(src),
        ],
        check=True,
    )
    ours = BLOB.read_bytes()
    assert len(ours) == 7005
    assert out.read_bytes() == ours


def test_shipped_blob_size():
    assert BLOB.is_file()
    assert BLOB.stat().st_size == 7005

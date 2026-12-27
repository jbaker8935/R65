# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""P7: native K2 program writes HELLO.TXT; host reads it back from the image."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from r65.tests.k2.conftest import (
    compile_k2, pack_pgz, run_k2, skip_no_mame, skip_no_wla,
)

FILEWRITE = Path(__file__).with_name("filewrite.r65")
PART = 2048


@skip_no_wla
def test_filewrite_compiles(tmp_path):
    binary, _sym = compile_k2(FILEWRITE, tmp_path, name="fwrite")
    size = binary.stat().st_size
    assert size < 0xA000, f"filewrite.bin {size} overruns $2000-$BFFF"


@skip_no_mame
def test_filewrite_persists_on_image(tmp_path):
    binary, sym = compile_k2(FILEWRITE, tmp_path, name="fwrite")
    pgz = pack_pgz(binary, tmp_path / "fwrite.pgz")
    rc = run_k2(
        pgz, "fwrite",
        [
            {"op": "wait_text", "text": "OK", "timeout": 50},
            {"op": "exit"},
        ],
        tmp_path / "run",
        sym=sym,
        timeout=120,
    )
    log = tmp_path / "run" / "mame" / "probe.log"
    assert rc == 0, log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "no log"
    img = tmp_path / "run" / "card.img"
    assert img.is_file()
    from r65.tools.k2img import read_file
    data = read_file(img, "HELLO.TXT")
    assert data == b"saved-hello"
    fsck = shutil.which("fsck.fat")
    if fsck:
        part = tmp_path / "fatpart.img"
        subprocess.run(
            ["dd", f"if={img}", f"of={part}", "bs=512", f"skip={PART}",
             "status=none"],
            check=True,
        )
        subprocess.run([fsck, "-n", str(part)], check=True)

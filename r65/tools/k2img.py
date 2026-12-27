#!/usr/bin/env python3
# Copyright (c) 2026 Neutron Emulation, LLC. MIT licensed.
"""Build and read a 64 MB MBR+FAT32 SD image for the K2 (no mtools, no sudo).

Layout matches computability/k2/scripts/mame_run.sh: DOS partition at
sector 2048, formatted with `mkfs.vfat --offset`.
"""
from __future__ import annotations

import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path


IMG_MB = 64
PART = 2048


def _short_name(name: str) -> bytes:
    stem, _, ext = Path(name).name.upper().partition(".")
    stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in stem)[:8]
    ext = "".join(c if c.isalnum() else "_" for c in ext)[:3]
    return (stem.ljust(8) + ext.ljust(3)).encode("ascii")


def create_image(path: Path, files: list[tuple[Path, str]], size_mb: int = IMG_MB) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["dd", "if=/dev/zero", f"of={path}", "bs=1M", f"count={size_mb}",
                    "status=none"], check=True)
    subprocess.run(["parted", str(path), "--script", "mklabel", "msdos"], check=True)
    subprocess.run(["parted", str(path), "--script", "mkpart", "primary", "fat32",
                    "1MiB", "100%"], check=True)
    subprocess.run(["mkfs.vfat", "-F", "32", f"--offset={PART}", "-n", "F256",
                    "--invariant", str(path)], check=True)
    _write_files(path, files)


def _write_files(img_path: Path, files: list[tuple[Path, str]]) -> None:
    with img_path.open("r+b") as f:
        f.seek(PART * 512)
        bs = bytearray(f.read(512))
        if bs[510:512] != b"\x55\xaa":
            raise SystemExit("FAT boot sector missing at sector 2048")
        bps = struct.unpack_from("<H", bs, 11)[0]
        spc = bs[13]
        reserved = struct.unpack_from("<H", bs, 14)[0]
        nfats = bs[16]
        spf = struct.unpack_from("<I", bs, 36)[0]
        root = struct.unpack_from("<I", bs, 44)[0]
        backup = struct.unpack_from("<H", bs, 50)[0]
        struct.pack_into("<I", bs, 28, PART)
        f.seek(PART * 512)
        f.write(bs)
        if backup:
            f.seek((PART + backup) * 512)
            bak = bytearray(f.read(512))
            if len(bak) == 512:
                struct.pack_into("<I", bak, 28, PART)
                f.seek((PART + backup) * 512)
                f.write(bak)
        fat_lba = PART + reserved
        data_lba = fat_lba + nfats * spf
        cluster_bytes = bps * spc

        def clus_off(c: int) -> int:
            return (data_lba + (c - 2) * spc) * bps

        def fat_set(c: int, val: int) -> None:
            for fat in range(nfats):
                f.seek((fat_lba + fat * spf) * bps + c * 4)
                f.write(struct.pack("<I", val & 0x0FFFFFFF))

        present = [(src, name) for src, name in files if src.is_file()]
        dir_clusters = max(1, -(-(1 + len(present)) * 32 // cluster_bytes))
        for i in range(dir_clusters):
            fat_set(root + i, 0x0FFFFFFF if i + 1 == dir_clusters else root + i + 1)
        start = root + dir_clusters
        ents = []
        for src, name in present:
            data = src.read_bytes()
            clusters = max(1, (len(data) + cluster_bytes - 1) // cluster_bytes)
            for i in range(clusters):
                chunk = data[i * cluster_bytes:(i + 1) * cluster_bytes]
                f.seek(clus_off(start + i))
                f.write(chunk)
                if len(chunk) < cluster_bytes:
                    f.write(b"\x00" * (cluster_bytes - len(chunk)))
                c = start + i
                fat_set(c, 0x0FFFFFFF if i + 1 == clusters else c + 1)
            ent = bytearray(32)
            ent[0:11] = _short_name(name)
            ent[11] = 0x20
            struct.pack_into("<H", ent, 20, (start >> 16) & 0xFFFF)
            struct.pack_into("<H", ent, 26, start & 0xFFFF)
            struct.pack_into("<I", ent, 28, len(data))
            ents.append(ent)
            start += clusters

        f.seek(clus_off(root))
        first = f.read(32)
        slot = 32 if first[11] == 0x08 else 0
        for i, ent in enumerate(ents):
            off = slot + i * 32
            f.seek(clus_off(root + off // cluster_bytes) + off % cluster_bytes)
            f.write(ent)

        # Keep FSInfo in sync so a later writer (and fsck.fat) sees a true
        # free count. mkfs.vfat's numbers do not include files we just added.
        info = struct.unpack_from("<H", bs, 48)[0]
        totsec = struct.unpack_from("<I", bs, 32)[0]
        nclus = (totsec - (data_lba - PART)) // spc
        used = start - 2
        if 0 < info < 0xFFFF:
            f.seek((PART + info) * bps)
            fs = bytearray(f.read(bps))
            if fs[0:4] == b"RRaA" and fs[484:488] == b"rrAa":
                struct.pack_into("<I", fs, 488, nclus - used)
                struct.pack_into("<I", fs, 492, start)
                f.seek((PART + info) * bps)
                f.write(fs)


def list_root(img_path: Path) -> list[tuple[str, int]]:
    """Read 8.3 names and sizes from the root directory."""
    with img_path.open("rb") as f:
        f.seek(PART * 512)
        bs = f.read(512)
        bps = struct.unpack_from("<H", bs, 11)[0]
        spc = bs[13]
        reserved = struct.unpack_from("<H", bs, 14)[0]
        nfats = bs[16]
        spf = struct.unpack_from("<I", bs, 36)[0]
        root = struct.unpack_from("<I", bs, 44)[0]
        fat_lba = PART + reserved
        data_lba = fat_lba + nfats * spf

        def clus_off(c: int) -> int:
            return (data_lba + (c - 2) * spc) * bps

        f.seek(clus_off(root))
        raw = f.read(bps * spc)
        out = []
        for i in range(0, len(raw), 32):
            ent = raw[i:i + 32]
            if ent[0] in (0x00, 0xE5) or ent[11] in (0x08, 0x0F):
                continue
            name = ent[0:8].decode("ascii", "replace").rstrip()
            ext = ent[8:11].decode("ascii", "replace").rstrip()
            fname = f"{name}.{ext}" if ext else name
            size = struct.unpack_from("<I", ent, 28)[0]
            out.append((fname, size))
        return out


def read_file(img_path: Path, name83: str) -> bytes:
    """Read a root-directory file by 8.3 name (e.g. HELLO.TXT)."""
    want = _short_name(name83)
    with img_path.open("rb") as f:
        f.seek(PART * 512)
        bs = f.read(512)
        bps = struct.unpack_from("<H", bs, 11)[0]
        spc = bs[13]
        reserved = struct.unpack_from("<H", bs, 14)[0]
        nfats = bs[16]
        spf = struct.unpack_from("<I", bs, 36)[0]
        root = struct.unpack_from("<I", bs, 44)[0]
        fat_lba = PART + reserved
        data_lba = fat_lba + nfats * spf

        def clus_off(c: int) -> int:
            return (data_lba + (c - 2) * spc) * bps

        def fat_get(c: int) -> int:
            f.seek((fat_lba) * bps + c * 4)
            return struct.unpack("<I", f.read(4))[0] & 0x0FFFFFFF

        f.seek(clus_off(root))
        raw = f.read(bps * spc)
        for i in range(0, len(raw), 32):
            ent = raw[i:i + 32]
            if ent[0:11] != want:
                continue
            size = struct.unpack_from("<I", ent, 28)[0]
            clus = struct.unpack_from("<H", ent, 26)[0] | (
                struct.unpack_from("<H", ent, 20)[0] << 16)
            chunks = []
            while 2 <= clus < 0x0FFFFFF8 and sum(map(len, chunks)) < size:
                f.seek(clus_off(clus))
                chunks.append(f.read(bps * spc))
                clus = fat_get(clus)
            return b"".join(chunks)[:size]
    raise FileNotFoundError(name83)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create", help="create a FAT32 image and copy files into the root")
    c.add_argument("-o", "--output", type=Path, required=True)
    c.add_argument("files", nargs="*", type=Path)
    c.add_argument("--as", dest="names", action="append", default=[],
                   help="8.3 name for the matching positional file (repeatable)")

    l = sub.add_parser("list", help="list root directory entries")
    l.add_argument("image", type=Path)

    r = sub.add_parser("read", help="read a root file to stdout")
    r.add_argument("image", type=Path)
    r.add_argument("name")

    args = p.parse_args(argv)
    if args.cmd == "create":
        pairs = []
        for i, src in enumerate(args.files):
            name = args.names[i] if i < len(args.names) else src.name
            pairs.append((src, name))
        create_image(args.output, pairs)
        return 0
    if args.cmd == "list":
        for name, size in list_root(args.image):
            print(f"{name:12} {size}")
        return 0
    data = read_file(args.image, args.name)
    sys.stdout.buffer.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())

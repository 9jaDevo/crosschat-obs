# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Builds the Linux download: dist/CrossChat-<version>-linux.tar.gz and its .sha256 file.

  python scripts/package_linux.py

Standard library only, so it runs on the release job (which installs nothing) on any system. The archive keeps Unix
file modes (scripts/install.sh runnable), and every entry has the same owner and time, so the same sources make the
same archive, byte for byte.
"""
import io
import struct
import tarfile
import zlib

from package_common import DOCUMENTS, entries, finish, stamp, start, version

FILES = ("config.example.json", "scripts/install.sh", "scripts/uninstall.sh") + DOCUMENTS
BLOCK = 0xffff              # the most a block of a .gz that is not packed can hold


def entry(name, size, mode, when, kind=tarfile.REGTYPE):
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.type, info.mtime = size, mode, kind, when
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    return info


def gzipped(data, when):
    """data as a .gz (RFC 1952) that packs nothing: every zlib packs the same bytes in its own way, and the same
    sources must make the same download on every computer."""
    out = [b"\x1f\x8b\x08\x00", struct.pack("<L", when), b"\x00\xff"]
    for at in range(0, len(data), BLOCK):
        block = data[at:at + BLOCK]
        out += [struct.pack("<BHH", at + BLOCK >= len(data), len(block), len(block) ^ 0xffff), block]
    return b"".join(out + [struct.pack("<LL", zlib.crc32(data), len(data) & 0xffffffff)])


def main():
    name = "CrossChat-%s-linux" % version()
    target, when = start(name + ".tar.gz"), stamp()
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        files = list(entries(FILES, (".sh",)))
        folders = sorted({"/".join(inside.split("/")[:i]) for inside, _, _ in files for i in range(1, inside.count("/") + 1)})
        tar.addfile(entry(name, 0, 0o755, when, tarfile.DIRTYPE))
        for folder in folders:
            tar.addfile(entry(name + "/" + folder, 0, 0o755, when, tarfile.DIRTYPE))
        for inside, data, script in files:
            tar.addfile(entry(name + "/" + inside, len(data), 0o755 if script else 0o644, when), io.BytesIO(data))
    with open(target, "wb") as out:
        out.write(gzipped(raw.getvalue(), when))
    finish(target)


if __name__ == "__main__":
    main()

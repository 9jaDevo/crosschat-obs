# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Builds the macOS download: dist/CrossChat-<version>-mac.zip and its .sha256 file.

  python scripts/package_mac.py

Standard library only, so it runs on the release job (which installs nothing) on any system. The zip keeps Unix file
modes, so Install.command and Uninstall.command are still runnable once Finder has unpacked it.
"""
from package_common import DOCUMENTS, version, write_zip

FILES = ("Install.command", "Uninstall.command", "config.example.json", "scripts/install.sh", "scripts/uninstall.sh") + DOCUMENTS


if __name__ == "__main__":
    name = "CrossChat-%s-mac" % version()
    write_zip(name, FILES, name + "/", (".command", ".sh"))

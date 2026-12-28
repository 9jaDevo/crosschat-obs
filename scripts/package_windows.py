# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Builds the Windows zip: dist/CrossChat-<version>-windows.zip and its .sha256 file. (The setup program is
installer/build.ps1's.)

  python scripts/package_windows.py

Standard library only, so it runs on the release job (which installs nothing) on any system.
"""
from package_common import DOCUMENTS, version, write_zip

FILES = ("Install.cmd", "Uninstall.cmd", "config.example.json", "scripts/install.ps1", "scripts/uninstall.ps1") + DOCUMENTS


if __name__ == "__main__":
    write_zip("CrossChat-%s-windows" % version(), FILES)

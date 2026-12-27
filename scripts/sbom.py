# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Writes the list of parts in a CrossChat release (a software bill of materials, SBOM) as CycloneDX 1.6 JSON:
dist/CrossChat-<version>.cdx.json, with its .sha256 file.

  python scripts/sbom.py

It names what comes with CrossChat or is installed by it: the Python in the setup program, the packages in
hub/requirements.lock with their checksums, and the two pieces of other people's work in the pages. Standard library
only, and the same sources make the same file.
"""
import json
import os
import re

from package_common import REPOSITORY, ROOT, finish, start, version

LICENSES = {"certifi": "MPL-2.0", "charset-normalizer": "MIT", "idna": "BSD-3-Clause", "requests": "Apache-2.0", "urllib3": "MIT",
            "websockets": "BSD-3-Clause"}


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def packages():
    """(name, version, the condition it is for, its SHA-256 hashes) for each package in hub/requirements.lock."""
    text = read("hub", "requirements.lock").replace("\\\n", " ")
    for line in text.splitlines():
        found = re.match(r"([A-Za-z0-9_.-]+)==([^\s;]+)\s*(?:;\s*([^-]*?))?\s+--hash", line)
        if found:
            yield found[1].lower(), found[2], (found[3] or "").strip(), re.findall(r"--hash=sha256:([0-9a-f]{64})", line)


def parts():
    build = read("installer", "build.ps1")
    python = re.search(r"\$PythonVersion = '([\d.]+)'", build)[1]
    yield {"type": "platform", "name": "python", "version": python, "description": "In the Windows setup program: python.org's embeddable package",
           "licenses": [{"license": {"id": "PSF-2.0"}}], "bom-ref": "python@" + python, "purl": "pkg:generic/python@" + python}
    for name, number, condition, hashes in packages():
        part = {"type": "library", "name": name, "version": number, "licenses": [{"license": {"id": LICENSES[name]}}],
                "bom-ref": "%s@%s" % (name, number), "purl": "pkg:pypi/%s@%s" % (name, number),
                "properties": [{"name": "crosschat:accepted-sha256", "value": digest} for digest in hashes]}
        if condition:
            part["description"] = "Where " + condition
        yield part
    notices = read("THIRD_PARTY_NOTICES.md")
    icons = re.search(r"\[Simple Icons\]\(https://simpleicons\.org\) ([\d.]+)", notices)[1]
    qr = re.search(r"\[qrcode-generator\]\([^)]*\) ([\d.]+)", notices)[1]
    yield {"type": "library", "name": "simple-icons", "version": icons, "description": "Platform logos in hub/web/icons.js",
           "licenses": [{"license": {"id": "CC0-1.0"}}], "bom-ref": "simple-icons@" + icons, "purl": "pkg:npm/simple-icons@" + icons}
    yield {"type": "library", "name": "qrcode-generator", "version": qr, "description": "hub/web/vendor/qrcode.js",
           "licenses": [{"license": {"id": "MIT"}}], "bom-ref": "qrcode-generator@" + qr, "purl": "pkg:npm/qrcode-generator@" + qr}


def bill():
    number = version()
    found = list(parts())
    me = "crosschat@" + number
    return {"bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
            "metadata": {"component": {"type": "application", "name": "CrossChat", "version": number, "bom-ref": me,
                                       "licenses": [{"license": {"id": "MIT"}}], "purl": "pkg:github/RandyNorthrup/crosschat-obs@v" + number,
                                       "externalReferences": [{"type": "vcs", "url": REPOSITORY}]}},
            "components": found, "dependencies": [{"ref": me, "dependsOn": [part["bom-ref"] for part in found]}]}


if __name__ == "__main__":
    target = start("CrossChat-%s.cdx.json" % version())
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        json.dump(bill(), f, indent=2)
        f.write("\n")
    finish(target)

# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""The downloads: links in their documents work without the repository, the same sources make the same files, and the
list of parts and the notices name what is really in them."""
import gzip
import importlib
import json
import os
import re
import subprocess
import sys
import tarfile
import time
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import package_common as common  # noqa: E402
import package_linux  # noqa: E402
import package_mac  # noqa: E402
import package_windows  # noqa: E402
import sbom  # noqa: E402

SHIPPED = {"README.md", "docs/THEMES.md", "config.example.json"}


@pytest.fixture
def dist(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "start", lambda file: str(tmp_path / file))
    monkeypatch.setattr(package_linux, "start", lambda file: str(tmp_path / file))
    return tmp_path


@pytest.mark.parametrize("inside, text, expected", [
    ("README.md", "[t](docs/THEMES.md#fonts)", "[t](docs/THEMES.md#fonts)"),
    ("README.md", "[t](docs/TESTED.md#x)", "[t](https://github.com/RandyNorthrup/crosschat-obs/blob/main/docs/TESTED.md#x)"),
    ("README.md", '<img src="assets/a.png" width="9">', '<img src="https://github.com/RandyNorthrup/crosschat-obs/raw/main/assets/a.png" width="9">'),
    ("docs/THEMES.md", "![a](../assets/a.webp)", "![a](https://github.com/RandyNorthrup/crosschat-obs/raw/main/assets/a.webp)"),
    ("docs/THEMES.md", "[c](../config.example.json)", "[c](../config.example.json)"),
    ("README.md", "[a](#install) [b](https://example.com/x.png) [m](mailto:a@b.c)", "[a](#install) [b](https://example.com/x.png) [m](mailto:a@b.c)"),
    ("README.md", "`GET /x` (a note) [n](CONTRIBUTING.md)", "`GET /x` (a note) [n](https://github.com/RandyNorthrup/crosschat-obs/blob/main/CONTRIBUTING.md)"),
])
def test_links_to_what_is_not_in_the_download_go_to_github(inside, text, expected):
    assert common.stand_alone(text, inside, SHIPPED) == expected


@pytest.mark.parametrize("package", [package_windows, package_mac, package_linux])
def test_no_document_in_a_download_has_a_link_to_a_missing_file(package):
    files = {inside: data for inside, data, _ in common.entries(package.FILES)}
    missing = []
    for inside, data in files.items():
        if inside.endswith(".md"):
            text = re.sub(r"```.*?```", "", data.decode("utf-8"), flags=re.S)
            for target in re.findall(r"\]\(([^)\s]+)", text) + re.findall(r'\b(?:src|href)="([^"]+)"', text):
                if not re.match(r"https?:|mailto:|#", target):
                    path = os.path.normpath(os.path.join(os.path.dirname(inside), target.partition("#")[0])).replace(os.sep, "/")
                    if path not in files:
                        missing.append((inside, target))
    assert missing == []


def test_the_zips_are_the_same_each_time_and_scripts_stay_runnable(dist):
    made = [common.write_zip("a", package_windows.FILES), common.write_zip("b", package_windows.FILES)]
    a, b = (open(path, "rb").read() for path in made)
    assert a == b
    mac = common.write_zip("mac", package_mac.FILES, "CrossChat/", (".command", ".sh"))
    with zipfile.ZipFile(mac) as z:
        names = z.namelist()
        assert z.getinfo("CrossChat/Install.command").external_attr >> 16 == 0o100755
        assert z.getinfo("CrossChat/README.md").external_attr >> 16 == 0o100644
        assert b"\r\n" not in z.read("CrossChat/scripts/install.sh")
        # What depends on the computer that made it stays out: how its zlib packs, and which system it runs.
        assert {(entry.compress_type, entry.create_system) for entry in z.infolist()} == {(zipfile.ZIP_STORED, 3)}
    assert "CrossChat/hub/hub.py" in names and not [n for n in names if "__pycache__" in n]
    digest = (dist / "a.zip.sha256").read_text("ascii").split()
    assert digest[1] == "a.zip" and len(digest[0]) == 64


def test_what_a_system_or_an_editor_leaves_behind_stays_out(tmp_path):
    for name in ("hub/hub.py", "hub/__pycache__/hub.pyc", "hub/.DS_Store", "hub/web/Thumbs.db", "hub/web/app.js"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("", encoding="utf-8")
    assert [inside for inside, _ in common.sources(str(tmp_path / "hub"))] == ["hub.py", "web/app.js"]        # without git
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("*.log\n__pycache__\n.DS_Store\nThumbs.db\n", encoding="utf-8")
    (tmp_path / "hub" / "crosschat.log").write_text("", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True, capture_output=True)
    assert [inside for inside, _ in common.sources(str(tmp_path / "hub"))] == ["hub.py", "web/app.js"]
    (tmp_path / "hub" / "notes.txt").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit, match="notes.txt"):                      # not in the commit, so not in its download either
        common.sources(str(tmp_path / "hub"))
    assert [inside for inside, _ in common.sources(os.path.join(ROOT, "obs"))] == ["crosschat.lua"]


def test_sources_unpacked_inside_another_clone_are_all_packed(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text("web/\n", encoding="utf-8")          # that project's rules, not ours
    (tmp_path / "crosschat" / "hub" / "web").mkdir(parents=True)
    for name in ("hub.py", "web/app.js"):
        (tmp_path / "crosschat" / "hub" / name).write_text("", encoding="utf-8")
    assert [inside for inside, _ in common.sources(str(tmp_path / "crosschat" / "hub"))] == ["hub.py", "web/app.js"]


def test_every_release_has_a_time_of_its_own(dist, monkeypatch):
    # With one time for all, an upgrade takes a changed file of the same size for the old one.
    for release, seconds in (("one", 1767225600), ("two", 1767225660)):
        monkeypatch.setenv("SOURCE_DATE_EPOCH", str(seconds))
        with zipfile.ZipFile(common.write_zip(release, package_windows.FILES)) as z:
            assert {entry.date_time for entry in z.infolist()} == {time.gmtime(seconds)[:6]}
    monkeypatch.delenv("SOURCE_DATE_EPOCH")
    assert common.stamp() > 1767225600


def test_the_linux_archive_is_the_same_each_time(dist):
    package_linux.main()
    [path] = dist.glob("*.tar.gz")
    first = path.read_bytes()
    package_linux.main()
    assert path.read_bytes() == first
    assert len(gzip.decompress(first)) < len(first)                        # whole (it checks the sum), and not packed
    with tarfile.open(path) as tar:
        for member in tar.getmembers():
            assert (member.uid, member.gid, member.mtime) == (0, 0, common.stamp())
            assert member.mode == (0o755 if member.isdir() or member.name.endswith(".sh") else 0o644)


def test_the_documents_of_the_setup_program_are_prepared_in_place(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "python" / "Lib" / "site-packages").mkdir(parents=True)
    (tmp_path / "README.md").write_bytes(b"[t](docs/THEMES.md) [c](CONTRIBUTING.md)\r\n")
    (tmp_path / "docs" / "THEMES.md").write_bytes(b"[r](../README.md)")
    theirs = tmp_path / "python" / "Lib" / "site-packages" / "NOTES.md"
    theirs.write_bytes(b"[x](other.md)")
    common.main(str(tmp_path))
    assert (tmp_path / "README.md").read_bytes() == b"[t](docs/THEMES.md) [c](https://github.com/RandyNorthrup/crosschat-obs/blob/main/CONTRIBUTING.md)\r\n"
    assert (tmp_path / "docs" / "THEMES.md").read_bytes() == b"[r](../README.md)" and theirs.read_bytes() == b"[x](other.md)"


def locked():
    with open(os.path.join(ROOT, "hub", "requirements.lock"), encoding="utf-8") as f:
        return {(name.lower(), number) for name, number in re.findall(r"^([A-Za-z0-9_.-]+)==([^\s;]+)", f.read(), re.M)}


def test_the_list_of_parts_names_every_package_with_its_checksums():
    bill = sbom.bill()
    libraries = {(c["name"], c["version"]): c for c in bill["components"]}
    assert locked() and locked() <= set(libraries)
    for part in locked():
        accepted = [p["value"] for p in libraries[part]["properties"]]
        assert accepted and all(re.fullmatch("[0-9a-f]{64}", value) for value in accepted)
    refs = [c["bom-ref"] for c in bill["components"]]
    assert len(refs) == len(set(refs)) and bill["dependencies"][0]["dependsOn"] == refs
    assert bill["metadata"]["component"]["version"] == common.version() and json.dumps(bill)
    assert {"python", "simple-icons", "qrcode-generator"} <= {c["name"] for c in bill["components"]}


def test_the_notices_name_the_versions_that_are_installed():
    with open(os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"), encoding="utf-8") as f:
        text = f.read()
    listed = {(name.lower(), number) for name, numbers in re.findall(r"^\| \[([A-Za-z0-9_-]+)\]\(https://github\.com/[^)]*\) ([^|]+)\|", text, re.M)
              for number in re.findall(r"(?<!Python )\b\d+(?:\.\d+)+", numbers)}
    assert locked() <= listed, sorted(locked() - listed)


def test_versions_that_differ_stop_the_build(tmp_path, monkeypatch):
    for folder, name, line in (("hub", "hub.py", 'VERSION = "1.2.3"\n'), ("obs", "crosschat.lua", 'local VERSION = "1.2.4"\n'),
                               ("extension", "manifest.json", '{"version": "1.2.3"}')):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / name).write_text(line, "utf-8")
    fresh = importlib.reload(common)
    monkeypatch.setattr(fresh, "ROOT", str(tmp_path))
    with pytest.raises(SystemExit, match="Versions differ"):
        fresh.version()

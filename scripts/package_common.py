# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""What the package scripts share: the version, the files that go in a download, and writing them so that the same
sources make the same download, byte for byte.

  python scripts/package_common.py <folder>     puts the program's folders there, and makes the links in that folder's
                                                documents work without the repository
  python scripts/package_common.py              says the time every file in a download gets, in seconds since 1970
                                                (installer/build.ps1 runs both for the setup program)

Standard library only, so it runs on the release job, which installs nothing.
"""
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ("extension", "hub", "obs")
LEFT_BEHIND = {"__pycache__", ".DS_Store", "Thumbs.db", "desktop.ini"}      # by Python and by file managers
DOCUMENTS = ("README.md", "CHANGELOG.md", "LICENSE", "THIRD_PARTY_NOTICES.md", "SECURITY.md", "PRIVACY.md",
             "docs/THEMES.md", "docs/COMPANION.md", "docs/SETTINGS.md", "docs/API.md")
REPOSITORY = "https://github.com/RandyNorthrup/crosschat-obs"
PICTURES = (".png", ".webp", ".jpg", ".gif", ".svg")


def version():
    with open(os.path.join(ROOT, "hub", "hub.py"), encoding="utf-8") as f:
        hub = re.search(r'^VERSION = "(.+)"', f.read(), re.M).group(1)
    with open(os.path.join(ROOT, "extension", "manifest.json"), encoding="utf-8") as f:
        extension = json.load(f)["version"]
    with open(os.path.join(ROOT, "obs", "crosschat.lua"), encoding="utf-8") as f:
        lua = re.search(r'^local VERSION = "(.+)"', f.read(), re.M).group(1)
    if not hub == extension == lua:
        sys.exit("Versions differ: hub %s, extension %s, OBS script %s" % (hub, extension, lua))
    return hub


def stamp():
    """The time every file in a download gets, in seconds since 1970: the commit's, so the same sources make the same
    download. It must not be one fixed time for every release: Python knows a changed file by its time and size, and
    would go on using what it compiled from the last release's."""
    if os.environ.get("SOURCE_DATE_EPOCH"):
        return int(os.environ["SOURCE_DATE_EPOCH"])
    try:
        return int(subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%ct"], capture_output=True, check=True, text=True).stdout)
    except (OSError, ValueError, subprocess.CalledProcessError):
        sys.exit("Run this in a clone of the repository, or set SOURCE_DATE_EPOCH to the release's time")


def git(folder, *words):
    return subprocess.run(["git", "-C", folder, *words], capture_output=True, check=True).stdout.decode("utf-8")


def sources(folder):
    """(path inside `folder`, file on disk) for every source file in it, sorted. In a clone, git says which those are, and
    a stray file stops the build: it would make the download another one than the commit's. In sources from an archive
    (which may lie inside some other project's clone), everything but what is known to be left behind."""
    try:
        clone = os.path.samefile(git(folder, "rev-parse", "--show-toplevel").strip(), os.path.dirname(os.path.abspath(folder)))
    except (OSError, subprocess.CalledProcessError):
        clone = False
    if clone:
        listed = git(folder, "ls-files", "-z").split("\0")
        stray = [name for name in git(folder, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if name]
        if stray:
            sys.exit("Not in git, so not in the download: %s in %s. Add it (git add) or delete it." % (", ".join(stray), folder))
    else:
        listed = [os.path.relpath(os.path.join(here, name), folder).replace(os.sep, "/") for here, _, names in os.walk(folder) for name in names]
    found = {inside: os.path.join(folder, *inside.split("/")) for inside in listed if inside and not LEFT_BEHIND & set(inside.split("/"))}
    return sorted((inside, path) for inside, path in found.items() if os.path.isfile(path))


def contents(files):
    """(path in the download, file on disk) for `files` and everything in the program folders, sorted."""
    found = [(name, os.path.join(ROOT, *name.split("/"))) for name in files]
    for folder in FOLDERS:
        found += [(folder + "/" + inside, path) for inside, path in sources(os.path.join(ROOT, folder))]
    return sorted(found)


def stand_alone(text, inside, shipped):
    """A document's text with its links to files that aren't in the download pointing at GitHub instead: the pictures,
    and the documents only the repository has. inside: the document's own path. shipped: every path in the download."""
    def link(found):
        before, target, after = found.groups()
        if re.match(r"[a-z][a-z0-9+.-]*:|#|/", target, re.I):
            return found.group(0)
        path, mark, anchor = target.partition("#")
        path = posixpath.normpath(posixpath.join(posixpath.dirname(inside), path))
        if path in shipped or path.startswith(".."):
            return found.group(0)
        return before + REPOSITORY + ("/raw/main/" if path.lower().endswith(PICTURES) else "/blob/main/") + path + mark + anchor + after
    text = re.sub(r"(\]\()([^)\s]+)([^)]*\))", link, text)
    return re.sub(r'(\b(?:src|href)=")([^"]+)(")', link, text)


def entries(files, runnable=()):
    """(path in the download, bytes, whether it is a script to run) for everything that goes in."""
    found = contents(files)
    shipped = {inside for inside, _ in found}
    for inside, path in found:
        with open(path, "rb") as f:
            data = f.read()
        script = inside.endswith(tuple(runnable))
        if script:
            data = data.replace(b"\r\n", b"\n")            # a script with Windows line ends doesn't run on a Mac or Linux
        elif inside.endswith(".md"):
            data = stand_alone(data.decode("utf-8"), inside, shipped).encode("utf-8")
        yield inside, data, script


def write_zip(name, files, folder="", runnable=()):
    """dist/<name>.zip and its .sha256. folder: the folder everything is in, inside the zip."""
    target, when = start(name + ".zip"), time.gmtime(stamp())[:6]
    with zipfile.ZipFile(target, "w") as z:                # not compressed: every zlib packs the same bytes in its own way
        for inside, data, script in entries(files, runnable):
            entry = zipfile.ZipInfo(folder + inside, when)
            entry.create_system = 3                        # Unix, so the modes below count
            entry.external_attr = (0o100755 if script else 0o100644) << 16
            z.writestr(entry, data)
    return finish(target)


def start(file):
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    return os.path.join(ROOT, "dist", file)


def finish(target):
    """Writes the checksum beside a download and says both."""
    with open(target, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(target + ".sha256", "w", encoding="ascii", newline="") as f:
        f.write("%s  %s" % (digest, os.path.basename(target)))
    print(target)
    print("sha256", digest)
    return target


def main(folder):
    for inside, path in contents(()):
        target = os.path.join(folder, *inside.split("/"))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copyfile(path, target)
    shipped = {os.path.relpath(os.path.join(here, name), folder).replace(os.sep, "/") for here, _, names in os.walk(folder) for name in names}
    for inside in sorted(shipped):
        if inside.endswith(".md") and inside.count("/") < 2:       # CrossChat's own, not a package's
            path = os.path.join(folder, *inside.split("/"))
            with open(path, encoding="utf-8", newline="") as f:
                text = f.read()
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(stand_alone(text, inside, shipped))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1])
    else:
        print(stamp())

# The CrossChat setup program

`CrossChat-Setup-<version>.exe` is the normal way to install CrossChat. The zip with `Install.cmd` is still published for anyone who prefers it.

<p align="center">
  <img src="../assets/screenshots/setup-welcome.png" alt="The first page of setup: what CrossChat is, and that it installs for your Windows account only" width="400">
  <img src="../assets/screenshots/setup-done.png" alt="The last page of setup: open CrossChat, and show how to add it to OBS" width="400">
</p>

## What it does

- Installs CrossChat for **your Windows account only**, in `%LOCALAPPDATA%\CrossChat`. It needs no administrator rights.
- Brings its own Python: python.org's **Windows embeddable package**, with CrossChat's few packages already in it. Nothing else has to be installed, and it doesn't touch any other Python on the PC.
- On a first install, writes a default `config.json`. You set your channels in CrossChat's **Settings**.
- If OBS's WebSocket server is off and OBS is closed, asks whether to switch it on. CrossChat follows your stream through it. If OBS is open, it tells you where to switch it on instead.
- Adds a **CrossChat** folder to the Start menu: Open chat, Try the demo, Theme Studio, Go live on X, Test X, Hide featured message, CrossChat folder, First steps, Uninstall.
- Registers CrossChat in **Settings → Apps → Installed apps**, under your account (`HKCU`).
- Puts the OBS script's path on your clipboard, and offers to open CrossChat and a "first steps" page at the end.

**Updating** is running the newer setup program. It keeps everything that's yours:

- `config.json`, `themes\`, `quick.json`, `filters.json`, `tts.json`;
- the sign-ins `twitch.bin`, `kick.bin` and `rumble.bin`, and the Discord webhook `discord.bin`;
- `logs\`, your chat history.

If OBS is open with CrossChat running, setup stops CrossChat, replaces its files and starts it again for that OBS.

The extension from the Chrome Web Store updates by itself. One loaded unpacked needs reloading: `chrome://extensions` (or `edge://extensions`) → the reload arrow on CrossChat. The browser keeps running the old extension until then, and the chat window shows a notice if it's too old to work.

## Uninstalling

Start menu → CrossChat → **Uninstall CrossChat**, or Settings → Apps → CrossChat → Uninstall. It stops CrossChat, offers to keep your settings, themes, quick replies, filters and read-aloud settings in `Documents\CrossChat backup`, asks separately about your chat history, and removes the folder, the Start-menu entries and the Apps entry. Sign-ins are always removed.

Two things only you can remove: the script in OBS (*Tools → Scripts*, select it, **−**), and the extension in your browser.

## Silent install, for scripts

```powershell
.\CrossChat-Setup-<version>.exe /S                        # installs; switches on OBS's WebSocket server if it's off
& "$env:LOCALAPPDATA\CrossChat\uninstall.exe" /S       # removes; keeps settings and themes in Documents\CrossChat backup
```

Setup ends with exit code 0 when CrossChat is installed. It ends with 2 when another program is using one of CrossChat's files. The CrossChat you had is still there then: close that program and run setup again.

While setup copies the new version, it keeps the one you had in `old version` in CrossChat's folder. If a file can't be written, that one comes back. If setup is cut off, by a power cut for example, the next setup brings it back first.

## Checking a download

Each setup program comes with a `.sha256` file and a signed build provenance attestation:

```powershell
gh attestation verify CrossChat-Setup-<version>.exe --repo RandyNorthrup/crosschat-obs
```

The setup program is code-signed by Randy Northrup through Azure Artifact Signing (see the README's [code signing policy](../README.md#code-signing-policy)). A newly signed program can still get a "Windows protected your PC" notice until Windows has seen enough downloads of it: choose **More info**, check the publisher says Randy Northrup, then **Run anyway**. The bundled `python.exe` and `pythonw.exe` are signed by the Python Software Foundation.

## How it's built

`installer/build.ps1` runs in the release workflow and makes the setup program from the repository:

1. Copies CrossChat's files as they are installed.
2. Downloads python.org's embeddable Python and checks it against the SHA-256 published on python.org's release page.
3. Fetches CrossChat's packages with pip into the bundle only (`--target`). It uses the exact versions and SHA-256 hashes in `hub/requirements.lock`, wheels only.
4. Checks that the bundled Python can run CrossChat.
5. Downloads NSIS 3.13 and checks it against its pinned SHA-256 and SourceForge's published MD5. Then builds `installer/crosschat.nsi`.

Nothing is installed on the build machine. To build it yourself on Windows: `pwsh installer/build.ps1`. The result is `dist\CrossChat-Setup-<version>.exe`.

The same commit makes the same setup program, byte for byte: its files go in by name order and without their times, Python's compiled files go by content and not by time, and the folder it was built in leaves no trace. The published one differs from yours in its signature only. The packages in it are listed in `CrossChat-<version>.cdx.json`, next to it on the release page.

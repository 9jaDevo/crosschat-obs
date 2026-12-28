# Third-party notices

CrossChat is MIT licensed (see [LICENSE](LICENSE)). It uses the following, under their own licenses.

## Included in this repository

| What | Where | License |
|---|---|---|
| [Simple Icons](https://simpleicons.org) 16.33.0: Twitch, YouTube, Kick, X, TikTok, Facebook, Instagram and Rumble glyphs | `hub/web/icons.js` | CC0 1.0 |
| [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) 2.0.4 by Kazuhiko Arase, for the pairing QR code | `hub/web/vendor/qrcode.js` | MIT |

The platform names and logos are trademarks of their owners and are used only to show where a chat message came from. CrossChat is not affiliated with or endorsed by OBS Project, Streamlabs, X Corp., Twitch, YouTube (Google), Kick, TikTok, Meta (Facebook, Instagram), Rumble or Discord.

## Shipped inside the Windows setup program (`CrossChat-Setup-<version>.exe`)

| What | License |
|---|---|
| [Python](https://www.python.org) 3.14 embeddable package (python.org), the Python CrossChat runs on | PSF License Agreement (its license file ships inside the setup program, next to Python) |
| The Python packages below, the same pinned and checksum-checked versions `Install.cmd` installs | As listed below (their license files ship with them) |
| [NSIS](https://nsis.sourceforge.io) 3.13, which builds the setup program and its uninstaller | zlib/libpng license |

## Installed by `Install.cmd`, `Install.command` and, on Linux, `scripts/install.sh` (downloaded from PyPI, checked against `hub/requirements.lock`)

| Package | License |
|---|---|
| [requests](https://github.com/psf/requests) 2.34.2 | Apache-2.0 |
| [websockets](https://github.com/python-websockets/websockets) 17.4 (16.1.1 on Python 3.10) | BSD-3-Clause |
| [urllib3](https://github.com/urllib3/urllib3) 2.8.1 (requests) | MIT |
| [idna](https://github.com/kjd/idna) 3.22 (requests) | BSD-3-Clause |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) 3.5.3 (requests) | MIT |
| [certifi](https://github.com/certifi/python-certifi) 2026.11.20 (requests) | MPL-2.0 |

## Used from your own system on Linux (not shipped with CrossChat)

| What | For | License |
|---|---|---|
| [libsecret](https://gnome.pages.gitlab.gnome.org/libsecret/)'s `secret-tool` | Keeping CrossChat's key in your desktop keyring | LGPL-2.1-or-later |
| [OpenSSL](https://www.openssl.org)'s libcrypto, the one Python uses | AES-256 for saved sign-ins | Apache-2.0 (3.x) |
| libX11 ([X.Org](https://www.x.org)) | Placing and closing the chat window | MIT/X11 |

## Loaded at run time, not shipped with CrossChat

| What | When | License |
|---|---|---|
| Emote pictures from Twitch's own servers | As they appear in chat | Twitch's terms |
| Emote pictures from [7TV](https://7tv.app), [BetterTTV](https://betterttv.com) and [FrankerFaceZ](https://www.frankerfacez.com) | As they appear in chat, unless you turn them off in Settings | Their makers' and each service's terms |
| Fonts from [Google Fonts](https://fonts.google.com) | Only when a theme names one (the built-in Bubbles theme uses Nunito) | Mostly SIL Open Font License 1.1; each font's page says |

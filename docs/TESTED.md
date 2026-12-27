# What was tested, where and how

CrossChat says what it was seen doing, and what it wasn't. This page keeps the evidence: versions, dates and what is still open.

- [On every change](#on-every-change)
- [With real accounts](#with-real-accounts)
- [Streaming apps](#streaming-apps)
- [On computers of our own](#on-computers-of-our-own)
- [Not seen yet](#not-seen-yet)

## On every change

GitHub's machines run these for every pull request and every change to `main`, and again before a release is built. The versions are the ones they had for CrossChat 1.9.3 on December 27, 2026.

| What | Windows Server 2025 | macOS 26.7.3, Apple silicon | Ubuntu 26.04 |
|---|:-:|:-:|:-:|
| The Python tests, on Python 3.10 and 3.14 | ✅ 481 pass | ✅ 478 pass | ✅ 482 pass |
| The JavaScript tests (extension, chat window, widgets, themes) | ✅ 186 pass | ✅ 186 pass | ✅ 186 pass |
| The download installed, run and uninstalled | ✅ | ✅ | ✅ |
| **OBS itself, end to end** (`scripts/obs_e2e.py`) | ✅ OBS 33.0.3, 27 checks | ✅ OBS 33.0.3, 28 checks | ✅ OBS 33.0.3 from Flathub, 28 checks |
| **CrossChat's windows in Chrome, by the extension** (`scripts/window_e2e.py`) | not run there | ✅ Chrome 159 | ✅ Chrome 159, on an X11 display |

Other builds of OBS on Ubuntu:

- **Ubuntu's own OBS 32.1.0** passed the 23 checks that don't need a Browser Source: that build of OBS has none.
- **The OBS Project's own package (its PPA)**, with CrossChat 1.9.2: OBS 32.2.0 on Ubuntu 24.04 passed all 27 checks. OBS 33.0.2 on Ubuntu 26.04 passed 23; the ones with the Browser Source weren't run there.

**What the OBS check does.** It sets up a throwaway OBS profile with the CrossChat script, the four widgets and the chat docked in OBS, and streams to a receiver on the same machine. Then it checks that:

- the script starts the hub with CrossChat's own Python;
- the hub follows the stream starting and stopping, and sees a stream to this computer as a test;
- the widgets and the docked chat show chat inside OBS's own browser, **Click here to retry** included;
- a message can be featured, and a saved theme reaches the widgets;
- another website can't change anything;
- OBS's WebSocket port is free and the hub is gone once OBS closes, and an OBS started again three seconds later works.

**What the window check does.** With a throwaway Chrome profile and the extension, it opens the chat window and a platform page, moves them, and closes them after the stream. The desktop itself is asked where each window really is. Decoy windows of the user's (the chat in a tab, the same page in a tab, other app windows) must stay where they are.

## With real accounts

Done by hand, on live streams, with a second account in the chat for moderation. These need real broadcasts, so they aren't repeated for every version: each row says when it was last seen working.

| Platform | Seen working | When |
|---|---|---|
| **Twitch** | Reading, replying, and **delete, timeout, ban and unban** of another account, from the chat window. Timeout and unban also from the chat docked in OBS. Each showed in the viewer's chat and the streamer's | October 31, 2026 |
| **YouTube** | Reading, replying, and **remove, 5-minute timeout and hide user** on another channel, in an unlisted live. Remove also from the docked chat. Hide user showed in Studio's hidden users too | October 31, 2026 |
| **Kick** | Reading, replying, and **delete, timeout, ban and unban** of another account. Timeout also from the docked chat | October 31, 2026 |
| **X** | Chat lines, viewer count, message box and End button on X's own page of a running livestream | December 18, 2026 |
| **Facebook** | Reading on an "Only me" live. Deleting a Page's comment on a public test live: gone in Live Producer and for the Page | October 31, 2026 |
| **Instagram** | Reading comments of a real **Practice** live. Replying was tried on a copy of that page | October 31, 2026 |
| **TikTok** | Chat, gift, follow, share and join rows on a real public LIVE | October 31, 2026 |
| **Rumble** | Reading, replying and deleting the streamer's own message on an unlisted live | October 31, 2026 |

One reply typed once in the chat window reached Twitch, YouTube and Kick.

The platforms' own pages change. The extension's tests run on saved copies of them, so they show that CrossChat still reads the page as it was, not that the page is still the same.

## Streaming apps

On Windows, with real installs, on November 8, 2026:

| App | Version | What was checked |
|---|---|---|
| **Streamlabs Desktop** | 1.21.9, signed out | CrossChat found it, whether it was open first or after CrossChat. A real stream, sent to a private receiver on the same PC, from start to stop. All four widgets and custom logos in the video it sent. CrossChat closed when it closed |
| **vMix** | 29.0.0.49, trial | All four widgets as Browser inputs, in vMix's output, with custom logos |
| **XSplit Broadcaster** | 4.6.2609.2802 | All four widgets as Webpage sources, in its preview |
| **Meld Studio** | 0.10.8.2 | All four widgets as Browser layers over a scene, in its preview |

With vMix, XSplit and Meld Studio, **Start stream** and **End stream** were pressed in the chat window of an installed CrossChat. No video was sent from them, and no real platform was used with any of the four.

## On computers of our own

**Windows 11** (December 27, 2026): the published 1.9.2 setup program installed, updated to 1.9.3 and uninstalled. Settings and quick replies were kept, the update check answered, and the backup was in `Documents\CrossChat backup`.

The same day, with 1.10.0 before its release: a program in another Windows sign-in session asked the hub for a page. It got "not from another account on this computer" (403), and a program in the hub's own session got its answer. On Linux, a test with a second real account does the same on every change. With one of CrossChat's files held open by another program, setup stopped (exit code 2) and left every file as it was, tried with three different files; the version already there still ran. In setup's own window, **Retry** asked again while the file was in use and finished once it was free. With a file taken only after setup had begun, or setup killed halfway, the old version came back whole. Once the file was free, setup stopped the running demo and installed over what was there, and uninstalling left nothing behind.

**Mac** (October 2026, OBS 33.0.1 from Homebrew):

| Checked | macOS 15.7.4, Mac mini (2018) | macOS 15.7.9, MacBook Pro (2018) |
|---|:-:|:-:|
| The download matches its checksum, and Finder unpacks it with `Install.command` still runnable | ✅ | ✅ checksum |
| The installer, with Homebrew's or another Python | ✅ 3.14, every question answered | ✅ 3.13, `--quiet` |
| OBS starts the hub; the hub follows the stream and leaves when OBS closes; the widgets and the docked chat | ✅ | ✅ |
| The key for sign-ins in the login Keychain: stored, read back, removed | ✅ | |
| The extension in Chrome 156, and the windows it places, moves and closes | ✅ | |
| Read-aloud in Chrome 156, with the Mac's own voices | ✅ | |
| The phone companion: pairing, chat, a test reply, read-aloud; refused before pairing, with a wrong code, from another website and once removed | ✅ | ✅ as the paired browser |
| The uninstaller | | ✅ |

**Linux** (October 2026, Ubuntu 25.10 on a real computer, on a virtual display):

| Checked | Ubuntu's OBS 30.2.3 | OBS 33.0.1 from Flathub |
|---|:-:|:-:|
| OBS starts the hub; the hub follows the stream and leaves when OBS closes | ✅ | ✅ the hub runs outside OBS's sandbox |
| The widgets and the docked chat | this OBS has no Browser Source | ✅ |
| The installer and uninstaller, with the key for sign-ins in GNOME Keyring 48 | ✅ | |
| The extension in Chrome 153: a test reply through the chat window (nothing posted) | ✅ | |
| Read-aloud, with speech-dispatcher and espeak-ng, and Chrome started with `--enable-speech-dispatcher` | ✅ | |
| The phone companion, from a Windows PC on the same network | ✅ | |

CrossChat's windows were also placed, moved and closed on Wayland (KWin 6.4.5, virtual screen) and through XWayland. On Wayland the desktop chooses where a window goes, for every program.

## Not seen yet

- **X:** the whole way from a stream starting in OBS to an X livestream and back, on this version.
- **TikTok:** the whole way on a streamer's own LIVE. TikTok lets accounts go LIVE from 1,000 followers.
- **Instagram:** a reply on a real live.
- **Rumble:** deleting or muting someone else. Rumble refused the only test possible with one account.
- **Kick:** alerts from a real Kick stream.
- **Windows:** the extension closing CrossChat's windows on a desktop someone sits at. The window check runs on macOS and Linux only.
- **Linux:** a desktop someone sits at, a display scale other than 100%, other distributions than Ubuntu, and other browsers than Google Chrome (Snap and Flatpak browsers too).
- **Mac:** Streamlabs Desktop for Mac.
- **Streaming apps:** going live to a real platform through any app but OBS.

Did you see one of these work, or not work? [Tell us](https://github.com/RandyNorthrup/crosschat-obs/issues).

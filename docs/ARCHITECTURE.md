# How CrossChat is built

CrossChat is a small program on the streamer's own computer, a few web pages it serves to that computer, and a browser extension. There is no CrossChat server.

```mermaid
flowchart LR
  subgraph PC["The streamer's computer"]
    OBS["Streaming app<br/>OBS, Streamlabs, or any other"]
    HUB["Hub<br/>hub/hub.py<br/>127.0.0.1:4466"]
    WIN["Chat window<br/>hub/web/app.js"]
    WID["On-stream widgets<br/>hub/web/widgets.js"]
    EXT["Browser extension<br/>extension/"]
    DISK[("Your CrossChat folder<br/>settings, sign-ins, history")]
  end
  API["Twitch, YouTube, Kick, Rumble"]
  PAGES["The streamer's own pages<br/>YouTube, X, TikTok, Facebook, Instagram, Rumble"]
  PHONE["Paired phone or PC<br/>port 4467"]
  OBS <-- "stream started, stopped" --> HUB
  API -- "chat, viewers" --> HUB
  HUB -- "replies, moderation (Twitch, Kick)" --> API
  HUB -- "live feed" --> WIN & WID & PHONE
  WIN -- "jobs" --> EXT
  EXT <-- "replies, chat shown there" --> PAGES
  EXT -- "chat, viewers" --> HUB
  WID --> OBS
  HUB <--> DISK
```

## The parts

| Part | What it does |
|---|---|
| `hub/hub.py` | The hub: follows the streaming app, reads Twitch, YouTube and Kick chat, takes in what the extension reads, applies filters, serves the pages, and hands out jobs |
| `hub/caller.py` | Tells whether a program that calls the hub belongs to the person running it |
| `hub/listener.py` | Lets connections in. It keeps answering when one is cut off while it is let in, which makes Python's own server on Windows close for good |
| `hub/twitch_api.py`, `kick_api.py`, `rumble_api.py` | The platforms' official APIs: signing in, sending, moderating |
| `hub/discord_relay.py` | Posts to one Discord channel through a webhook, if you connect one |
| `hub/devices.py`, `tailscale.py` | Paired devices, and this computer's own Tailscale address |
| `hub/chatlog.py`, `viewers.py` | Chat history, its exports, and viewer cards |
| `hub/vault.py` | Encrypts sign-ins: DPAPI on Windows, a key in the Keychain on a Mac or in the desktop keyring on Linux |
| `hub/settings_ui.py`, `config_file.py`, `setup_config.py` | Checks and saves settings |
| `hub/macos.py`, `linux.py` | What the hub does with Windows' own tools, done the Mac and the Linux way |
| `hub/updates.py`, `emotes.py`, `control.py` | The update notice, third-party emotes, and the commands behind shortcuts and OBS buttons |
| `hub/web/` | The pages: `app.js` (chat window and companion), `widgets.js` (what viewers see), `studio.js` (Theme Studio), `theme.js` and `feed.js` (shared) |
| `hub/presets/` | The themes that come with CrossChat |
| `extension/` | The browser extension: `background.js` passes messages on, `bridge.js` runs in the chat window, `windows.js` places CrossChat's own windows, and one or two scripts work on each platform's page |
| `obs/crosschat.lua` | The OBS script: starts the hub with OBS, and adds buttons and hotkeys |
| `scripts/`, `installer/` | Installing, uninstalling, and building the downloads |

## How a message travels

1. **In.** The hub reads Twitch, YouTube and Kick from their public, signed-out feeds, and Rumble through the streamer's API address. X, TikTok, Facebook and Instagram offer no such feed, so the extension reads what the streamer's own page shows and passes it on.
2. **Through.** `publish()` gives every message one shape and an id, checks it against the filters, keeps the newest 300, writes the history, and sends it to every open page.
3. **Out.** Pages listen to one feed, `/events` (server-sent events). The chat window gets everything. The widgets leave out what is hidden or deleted. The streamer's own overlay pages get only what viewers may see, and paired devices never see a sign-in that is under way.

## How a reply travels

1. The chat window posts the reply to the hub, which splits it into one job for each platform.
2. Twitch and Kick jobs go to their official APIs.
3. The other jobs go to the chat window that has the extension, one at a time. The extension types the reply into the platform's own chat box, on the streamer's own page, and says whether it was sent.
4. The chat window shows the result for each platform, with the reason when one failed.

## Which address answers whom

| Address | Who gets an answer |
|---|---|
| `http://127.0.0.1:4466` | CrossChat's own pages, the extension, and programs of the person running the hub |
| `http://localhost:4466` | The streamer's own overlay pages. The browser keeps them apart from CrossChat's: they read the public chat and can't change anything |
| `http://<computer>:4467` | Paired devices, and the pairing page. Open only while a device is paired or being paired |
| `http://127.0.0.1:4477` | The demo, with its own made-up stream |

The rules are in `refused()`, `remote_refused()` and `by_markup()` in `hub/hub.py`. [ASSURANCE.md](ASSURANCE.md) explains why they are enough. [API.md](API.md) lists every address and event.

## Where things are kept

Settings, sign-ins, themes, paired devices and chat history are in one folder: `%LOCALAPPDATA%\CrossChat` on Windows, `~/Library/Application Support/CrossChat` on a Mac, `~/.local/share/CrossChat` on Linux. Every file is replaced in one step, so a crash never leaves half a file. A damaged file is kept as `.bad` instead of being overwritten.

## Choices that shaped it

- **Python and two packages.** The hub needs only `requests` and `websockets`, installed from checksums. The Windows setup program brings its own Python.
- **No build step.** The code in the repository is the code that runs, in the hub, the pages and the extension.
- **The streaming app starts it.** The OBS script starts the hub and closes it with OBS, so nothing runs between streams.
- **The everyday browser does what needs a sign-in.** That is why the extension exists, and why it holds no login.

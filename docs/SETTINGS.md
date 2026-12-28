# Settings

Most settings are in the chat window: the gear (**Settings**), on the streaming PC. Everything is kept in `config.json`, and a few settings are only there.

| System | Where `config.json` is |
|---|---|
| Windows | `%LOCALAPPDATA%\CrossChat` |
| Mac | `~/Library/Application Support/CrossChat` |
| Linux | `~/.local/share/CrossChat` |

[`config.example.json`](../config.example.json) is a start. A file only needs the settings it changes. Restart OBS after changing it by hand (with Streamlabs or another app, close CrossChat and open it again). A setting changed in the window says itself whether it waits for a restart, and the file from before is kept as `config.json.bak`.

| Key | Default | |
|---|---|---|
| `twitch`, `youtube`, `kick` | `""` | Your channels. A name, an `@handle`, a channel ID or a link all work. |
| `tiktok` | `""` | Your TikTok `@name`. Its LIVE page opens in your browser when you go live (see [TikTok LIVE](../README.md#tiktok-live)). |
| `tiktok_window` | `"auto"` | Where that page goes: under the chat window, or `{"x", "y", "width", "height"}`. |
| `facebook` | `false` | `true`: Facebook Live comments from Live Producer (see [Platforms](https://github.com/RandyNorthrup/crosschat-obs/wiki/Platforms#facebook-live)). |
| `instagram` | `false` | `true`: Instagram Live comments from its Live producer (see [Platforms](https://github.com/RandyNorthrup/crosschat-obs/wiki/Platforms#instagram-live)). |
| `facebook_window`, `instagram_window`, `rumble_window` | `"auto"` | Where Live Producer, instagram.com and Rumble's chat window go. |
| `port` | `4466` | The hub's port on `127.0.0.1`. The extension expects 4466. |
| `broadcaster` | `"auto"` | How CrossChat knows you are live: `"obs"`, `"streamlabs"`, `"manual"` (a Start stream button), or `"auto"`: the OBS that started it, else a Streamlabs Desktop that is already running, else OBS. See [Streaming Apps](https://github.com/RandyNorthrup/crosschat-obs/wiki/Streaming-Apps). |
| `browser` | `"auto"` | `"auto"` (Chrome, else Edge), `"chrome"`, `"edge"` or a full path. On a Mac also `"chromium"`; on Linux also `"chromium"` and `"brave"` (after Edge), or a program on your PATH. It must be the browser that has the extension. |
| `window` | `"auto"` | `"auto"` docks the chat at the right edge of the main screen, or `{"x", "y", "width", "height"}`. Put it where OBS doesn't capture. |
| `open_window_on_stream_start` | `true` | Open the chat window when your stream starts. |
| `close_window_seconds_after_stream` | `120` | How long it stays after the stream ends. |
| `overlay.platforms` | `"all"` | Which platforms the on-stream chat shows, for example `["twitch"]`. A theme that names its own platforms, or `?platforms=` on one source, comes first. |
| `overlay.theme` | `"classic"` | The theme sources use without `?theme=` (the Theme Studio's **Set as default** overrides it). |
| `obs.host`, `obs.port`, `obs.password` | from OBS | Only if OBS's WebSocket isn't on this PC or you want to override what OBS has saved. |
| `remote.enabled`, `remote.port` | `true`, `4467` | The companion for paired devices. It only starts listening once you pair a device, and never on a network Windows calls Public. |
| `remote.tailscale` | `false` | Also listen on your PC's Tailscale address, for the companion away from home (see [the companion guide](COMPANION.md#keeping-it-private)). The switch in Settings → Paired devices sets it. |
| `remote.bind` | `"auto"` | Where the companion listens on the home network. `"auto"` is your PC's home-network address, on Windows only, and only on a network Windows calls Private. An address of your own is used as it is, without that check; `"0.0.0.0"` is every network adapter, and switches Tailscale's address off. On a Mac or Linux, set the computer's address here. |
| `updates.check` | `false` | `true`: ask GitHub once a day whether a newer CrossChat is out, and show a link to it. Nothing about you is sent. The switch in Settings → About sets it. |
| `twitch_client_id` | CrossChat's | Use your own Twitch app instead (a Public client from dev.twitch.tv). |
| `kick_client_id`, `kick_client_secret` | CrossChat's | Use your own Kick app instead (redirect URL `http://localhost:4466/kick/callback`). CrossChat's own works on port 4466 only. |
| `kick_chatroom` | `0` | Your Kick chatroom's number, only for when CrossChat can't find it by itself. |
| `emotes` | all on | `{"bttv": true, "ffz": true, "7tv": true}`: third-party emotes in the chat and widgets. |
| `logs.enabled`, `logs.keep_days` | `true`, `90` | Keep each stream's chat on this PC, and for how many days (1 to 3650). |
| `custom_overlays` | `""` | A folder of your own overlay pages, served at `http://localhost:4466/custom/<file>` (see [the API](API.md)). |
| `x.enabled` | `false` | Use X Live. |
| `x.auto_go_live` | `false` (the template the installers write sets `true`) | Go live on X when your stream starts. |
| `x.title` | `"Live now"` | Livestream title. |
| `x.title_file`, `x.title_prefix` | `""` | Use the first line of a text file as the title instead (handy with a "now building" file). |
| `x.source` | `"OBS"` | The source name in X Live Studio. |
| `x.delay_seconds` | `12` | How long after your stream starts to go live on X. |
| `x.post` | `""` | Text for the post that announces the livestream. |
| `x.end_with_obs` | `true` | End the X livestream when your stream stops. |
| `x.end_seconds_after_obs` | `15` | How long after your stream stops to end it on X, in case the stream comes straight back. |
| `x.window` | `"auto"` | Where X's page opens: `"auto"` or `{"x", "y", "width", "height"}`. |

## Kept in files of their own

These have no key in `config.json`: change them in Settings.

| File | What | From the start |
|---|---|---|
| `filters.json` | Words, viewers, `!commands`, bots, and TikTok joins | `!commands` and known bots are hidden, TikTok joins too |
| `tts.json` | Read-aloud: what, voice, speed, volume, longest message (20 to 500 characters), platforms | Off; questions only, 200 characters, every platform |
| `quick.json` | Quick replies: up to 30, each up to 100 characters | A few examples |
| `themes\` | Your themes, and which one is the default | Classic |

## Starting the hub by hand

The OBS script and the shortcuts do this for you. For trying things out, `hub/hub.py` takes:

| Option | Does |
|---|---|
| `--demo` | A made-up live stream. Connects to no account and posts nothing |
| `--test` | Reads real chat without a streaming app |
| `--twitch <channel>`, `--youtube <channel>`, `--kick <channel>` | That channel, for this run only |
| `--port <number>` | Another port on `127.0.0.1` |
| `--config <file>` | Another `config.json`. The environment variable `CROSSCHAT_CONFIG` does the same |
| `--themes <folder>`, `--log <file>`, `--obs-config <folder>` | Another themes folder, log file, or OBS settings folder |
| `--no-window`, `--quiet` | Open no window; show no message boxes |

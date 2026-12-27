# Security

## Reporting a problem

Please report security problems privately through GitHub: **[Report a vulnerability](https://github.com/RandyNorthrup/crosschat/security/advisories/new)**. Don't open a public issue for them. You'll get an answer within a few days.

Fixes go into the newest release only. [docs/ASSURANCE.md](docs/ASSURANCE.md) says who might attack CrossChat, what stops them, and where each rule is tested.

## What leaves your PC

CrossChat has no server of its own. It makes no analytics or crash-report connections, and checks for updates only if you switch that on. Everything it sends goes straight from your PC to the services below, over HTTPS or TLS, and only for the features you turn on.

| Where | What is sent | When |
|---|---|---|
| Twitch chat (`irc.chat.twitch.tv`) | Nothing about you: chat is read signed out, as an anonymous viewer | A Twitch channel is set |
| Twitch (`gql.twitch.tv`, fallback `decapi.me`) | Your channel name, to get the viewer count | A Twitch channel is set and you're live |
| Twitch API (`id.twitch.tv`, `api.twitch.tv`) | Your Twitch token, your replies, your moderation actions | You pressed **Connect Twitch** |
| YouTube (`www.youtube.com`) | Your channel or video id, signed out, to read chat | A YouTube channel is set |
| Kick (`kick.com`, `web.kick.com`, Pusher) | Your channel name and its public channel number, signed out, to read chat; to `web.kick.com` also a random id made for that request, to get the address of Kick's chat feed | A Kick channel is set |
| Kick API (`id.kick.com`, `api.kick.com`) | Your Kick token, your replies, your moderation actions | You pressed **Connect Kick** |
| X, YouTube, TikTok, Facebook, Instagram and Rumble, in your browser | The reply you typed, typed into the site's own chat box by the extension | You reply or moderate there |
| TikTok (`www.tiktok.com`), in your browser | Nothing beyond what your browser already does: CrossChat reads chat, gifts, follows, shares, likes (and joins, if you turn them on) from your own TikTok LIVE page there | A TikTok name is set and you're live |
| Facebook Live Producer, in your browser | Nothing beyond what your browser already does: CrossChat reads comments from Live Producer there | `"facebook": true` and you're live |
| Instagram's Live producer (`www.instagram.com`), in your browser | Nothing beyond what your browser already does: CrossChat reads comments from your own live there, and types your replies | `"instagram": true` and you're live |
| Rumble API (`rumble.com`) | Your own Live Stream API URL, to read your chat, Rants, subs and viewers | You connected Rumble and you're live |
| Discord (`discord.com`), through your webhook | Your webhook URL, and what you picked: a going-live notice with links to your Twitch, YouTube, Kick and TikTok channels, the messages you show on stream, all chat. Only what viewers already see on stream | You connected Discord and you're live (and **Send a test post**) |
| GitHub (`api.github.com`) | Nothing about you: one request for the newest CrossChat version number. Like any web request, GitHub sees your IP address | You switched on **Tell me when a new version is out** (off by default), at most once a day |
| 7TV, BetterTTV, FrankerFaceZ | Your Twitch channel's public numeric id, once an hour; then a request for each emote picture shown | Emotes are on (the default) and a Twitch channel is set |
| Twitch's picture server (`static-cdn.jtvnw.net`) | A request for each Twitch emote shown | Twitch chat has emotes |
| Google Fonts | A font request from your browser or OBS | Only if a theme uses a Google font |
| Microsoft or Google speech | The chat line being read aloud | Only if you pick a voice marked **online** for text-to-speech |

Viewers' names and messages are public chat. CrossChat keeps them only on your PC (see **Chat history** below).

## Encryption, and quantum computers

A large enough quantum computer could one day break the key exchange that most encrypted connections use today, and read traffic someone recorded years before. The answer is a *hybrid* key exchange: today's method and a post-quantum one (ML-KEM, [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)) together, so an attacker has to break both.

- **The Windows app offers a hybrid post-quantum key exchange (X25519MLKEM768)** and uses it wherever the service supports it. In December 2026 those were Twitch's and Kick's APIs, YouTube, Rumble, Discord, decapi.me and 7TV. Twitch's chat server, Kick's chat feed (Pusher) and GitHub's API didn't support it yet; CrossChat will use it there as soon as they do, with nothing to change.
- **On a Mac or Linux** the same is true when your Python comes with OpenSSL 3.5 or newer: `python3 -c "import ssl; print(ssl.OPENSSL_VERSION)"` shows it.
- **Your browser** does this by itself for the pages the extension works on.
- **Saved sign-ins** on a Mac or Linux use AES-256 and HMAC-SHA256, which NIST does not expect to replace. On Windows, Windows' own DPAPI encrypts them.

What this doesn't cover: certificates and signatures on the web, on Windows programs and on GitHub's attestations still use today's methods everywhere, and only their makers can change that. The companion on your home network uses plain `http`; away from home, Tailscale encrypts it.

## How CrossChat is built to be safe

**It runs only on your PC.**

- The hub listens on `127.0.0.1` and nowhere else.
- It answers only requests addressed to `127.0.0.1:<port>` or `localhost:<port>`, so a website can't reach it under another name (DNS rebinding).
- A connection cut off while it is let in doesn't stop it. (Python's own server closes for good on Windows when that happens, so CrossChat doesn't use it.)

**Other websites get nothing from it.**

- A page from another website can't read anything from the hub, not even the chat, and can't make it do anything: open a window, go live on X, feature a message, send test events, read chat history.
- The CrossChat window, the Theme Studio and the pairing page refuse to be put in another site's frame, where a hidden frame could take your clicks. Your browser also runs nothing in them but CrossChat's own scripts, and lets them talk to nobody but CrossChat, so a message that got around the escaping could still do nothing.
- One exception lets the CrossChat window itself open: **Click here to retry** in OBS's dock. When the CrossChat dock in OBS loaded before CrossChat answered, OBS shows its own error page, which counts as another site. So the hub opens the chat window for a click on a link to it, as a whole page, in OBS's own browser (its User-Agent says `OBS/`, which no website can make a browser say). That only opens the window, as you'd open it yourself; nothing is read or done for the page that had the link.
- Changes are accepted only as JSON from the hub's own pages, or from a program on this PC. A page elsewhere can't send that without the browser checking first, and the hub refuses those checks.
- What does something is refused when a page's markup or style sheet asks for it rather than its code, so a shared theme's CSS can't operate CrossChat.
- **Another person signed in to the same computer gets nothing** (fast user switching on Windows, a second account on Linux). The hub asks the system whose program is calling and answers only yours, and the system's own services. A program that is gone before the hub can ask is turned away too. (On Windows, an account that is signed in over SSH counts as a service.)
  - macOS doesn't tell a program that without special rights. On a Mac you share with someone you don't trust, close CrossChat when you're done.
- **Your own programs are trusted.** Anything you run on this PC can read chat and reply through the hub, as it could read your files.
- If a second CrossChat window takes over posting replies or reading aloud and then closes, the job goes back to the window that had it.
- Requests are limited: headers to 16 KB, bodies to 256 KB, theme files to 224 KB.
- Theme and history names are restricted to letters, digits, dashes and, for history, underscores, so a request can't reach other files.

**Your own overlay pages can't act as you.**

- Pages in your `custom_overlays` folder are served at `http://localhost:4466/custom/`. The browser keeps that address apart from the CrossChat window's `http://127.0.0.1:4466/`.
- They get their own files and the chat as viewers see it on stream: no filtered messages, notes, accounts, devices, filters, history or replies.
- They can't reply, moderate, change settings or open the CrossChat window. Kick's sign-in comes back to that address too, so the hub moves the browser on at once, to an address without the code.

**The widgets load nothing from elsewhere.** OBS's widgets only load CrossChat's own files, emote pictures from 7TV, BetterTTV, FrankerFaceZ and Twitch, and Google Fonts. A shared theme's custom CSS can't make them contact any other server. Custom CSS can still change what the widgets show, so only import themes from people you trust.

**The companion (paired devices on your home network)** runs on a second port, 4467 by default.

- It only starts listening once you pair a device or start a pairing, so nothing is exposed before you ask for it.
- With the usual setting (`"auto"`), it listens on your PC's home-network address only, not on every network adapter. (With an address of your own in `"remote": {"bind": ...}` it listens there and doesn't check the network; `"0.0.0.0"` is every adapter, and switches the Tailscale address off.)
- **It refuses to start on a network Windows calls Public**, such as café or hotel Wi-Fi, where other people could listen in, or when Windows can't say. If your home network shows as Public, set it to Private: Settings > Network & internet > your network.
- If your PC moves to another network (a laptop taken out), or the network is switched to Public, the companion closes and starts again only on a Private network.
- **On a Mac or Linux** there is no such Private/Public setting for apps to ask, so on the home network the companion never starts by itself: it listens only on the address you put in `"remote": {"bind": ...}`. (On Linux, the Tailscale switch below works without it.)
- It closes when no device is paired and no pairing is in progress. Removing a device ends its open pages at once.
- Oversized or slow requests are dropped, and it takes at most 64 connections at once and 16 from one address, so one device on the network can't tie it up.
- It answers only requests addressed to a plain IP address, so a website can't reach it under its own name (DNS rebinding).
- Every request needs a paired device's key, except the pairing page itself.
  - The key is 32 random bytes in an HttpOnly, SameSite=Strict cookie.
  - CrossChat stores only its SHA-256 hash, in `devices.json`.
- Pairing codes are 6 random digits. They last 5 minutes, allow 5 wrong tries, and work once.
- Changes must come from the companion page itself, as JSON.
- Paired devices can read chat and reply, moderate, star, feature, read a chat message aloud and send test events. They can't:
  - pair other devices;
  - connect Twitch, Kick, Rumble or Discord;
  - switch Tailscale or the update notice;
  - change themes, filters or text-to-speech settings;
  - read or export whole streams of chat history (a viewer card does show that viewer's earlier messages);
  - open windows;
  - go live on X;
  - act as the extension;
  - make the PC say anything that isn't a message from the chat.
- It is plain `http` on your local network. Don't forward the port.
- **Away from home, with Tailscale** (off until you switch it on in Settings → Paired devices): the companion also listens on your PC's own Tailscale address, a private, encrypted network between your own devices.
  - The address counts only when Windows has it on Tailscale's own network adapter and that adapter is up (on Linux: the address of Tailscale's own interface, `tailscale0`, asked of the kernel, while it's up and running). An address in Tailscale's range alone isn't trusted: internet providers hand out that range too.
  - Pairing is still needed. Anyone else on your tailnet (a shared node, say) reaches only the pairing page.
  - It closes when Tailscale stops or the switch goes off, and opens again when Tailscale is back.

**Twitch:**

- CrossChat signs in with Twitch's device code flow as a public app. There is no client secret to leak.
- It asks for three permissions only: `user:write:chat`, `moderator:manage:chat_messages`, `moderator:manage:banned_users`.
- The tokens are encrypted for your Windows account with DPAPI (`twitch.bin`), so a copy of the file is useless elsewhere. On a Mac, they're encrypted with AES-256 and sealed with HMAC-SHA256 under a random key CrossChat keeps in your login Keychain; the same goes for `kick.bin`, `rumble.bin` and `discord.bin`, and the uninstaller removes the key. On Linux, see **Linux: sign-ins in the desktop keyring** below.
- **Disconnect** deletes the file and revokes the token at Twitch. If Twitch doesn't confirm, CrossChat says so, and you can remove it at twitch.tv → Settings → Connections.
- The sign-in page CrossChat opens is always on `https://www.twitch.tv/`.

**Rumble:**

- CrossChat reads Rumble through its official Live Stream API: a private URL you paste in Settings. It works like a password, so it's kept encrypted for your Windows account (`rumble.bin`; on a Mac or Linux, like the Twitch tokens), never logged, never put in an error message and never handed to a page or device.
- Rumble's answer also holds your stream key; CrossChat uses only the chat, Rants, subs and viewer count from it.
- **Disconnect** deletes the file. To cancel the URL itself, reset it at rumble.com/account/livestream-api.

**Discord:**

- CrossChat only posts, through a webhook you make in your server's settings. There is no bot, no Discord sign-in, and nothing is read from Discord. A webhook can post in its one channel and nothing else.
- The webhook URL works like a password, so it's kept encrypted for your Windows account (`discord.bin`; on a Mac or Linux, like the Twitch tokens), never logged, never put in an error message and never shown again or handed to a page or device. Connecting checks it with Discord first.
- Chat can't ping anyone: every post says no mentions are allowed, and every `@` is broken up. Discord formatting in chat is shown as typed, and links in chat are shown as code, which can't be clicked or previewed.
- Only what viewers already see on stream is posted: never messages your filters hid, notes, tests or anything about your PC. Nothing is posted during a test stream to this PC.
- Posts are spaced at least 2 seconds apart, and CrossChat waits as long as Discord asks. If the webhook is deleted, CrossChat stops and says so.
- **Disconnect** deletes the file. To stop the webhook everywhere, delete it in Discord.

**Update notice:** off unless you switch it on (in the installer or Settings → About). Then, at most once a day, CrossChat asks GitHub's public API for the newest release's version number: a fixed address, no cookies, nothing about you. It never downloads or installs anything. The link it shows is made by CrossChat from the version number and always goes to this repository's release page.

**Kick:**

- CrossChat signs in with Kick's OAuth 2.1 code flow with PKCE. Kick sends your browser back to `http://localhost:4466/kick/callback` on your own PC, and nowhere else.
- The sign-in is accepted only with the one-time random `state` CrossChat made when you pressed **Connect Kick**, so another site can't slip its own sign-in in.
- It asks for: `user:read`, `channel:read`, `chat:write`, `moderation:ban`, `moderation:chat_message:manage`.
- The tokens are encrypted for your Windows account with DPAPI (`kick.bin`; on a Mac or Linux, like the Twitch tokens). **Disconnect** deletes the file and revokes both tokens at Kick, and says so if Kick doesn't confirm.
- **About the Kick app secret.** Kick requires an app secret even for apps installed on people's PCs, so CrossChat's ships inside it, like every desktop app that signs in to Kick. It can't be used to get anyone's tokens: Kick only ever sends a sign-in back to the `localhost` address registered for the app, which is each person's own PC, and the PKCE code only works with the one-time key the hub made. If you'd rather use your own Kick app, register one at kick.com and set `"kick_client_id"` and `"kick_client_secret"` in `config.json`.

**The extension reads no logins.**

- It has no Chrome permissions at all: no cookies, no tabs, no storage. (Placing and closing CrossChat's own windows needs none either: see **CrossChat's windows** below.)
- It may only touch these pages:
  - `127.0.0.1:4466`, the CrossChat window;
  - `studio.x.com`, for X Live;
  - `www.youtube.com/live_chat`, YouTube's chat box;
  - `www.tiktok.com`, for your own TikTok LIVE page. It first asks CrossChat which TikTok account is yours, and on every other TikTok page, someone else's LIVE included, it reads nothing and sends nothing;
  - `www.facebook.com/live/producer`, Facebook's Live Producer, which only ever shows your own broadcasts. No other part of Facebook;
  - `www.instagram.com/` (the home page only, where CrossChat opens it), for Instagram's Live producer, which opens over that page and only ever shows your own live. The extension reads only that live's comments and viewer count, and only while CrossChat says Instagram is on and you're live: never the feed, messages or profiles. It never presses the share button beside the comment box;
  - `rumble.com/chat/popup/`, Rumble's chat window, only to type your replies in your own live's chat and carry out the deletes and mutes you ask for (CrossChat tells it which one). It never presses the paid Rant button.
- TikTok has no public chat API. Tools that connect to TikTok LIVE chat directly usually go through an outside "signing" service, which learns which live you're reading (and gets your TikTok session too if you sign in through it to send messages). CrossChat uses no outside service: it reads chat only from your own LIVE page, in your own browser.
- On YouTube, X, TikTok, Facebook, Instagram and Rumble it types your reply into the site's own chat box, as the account already signed in there. Moderation on YouTube, Facebook and Rumble goes through the site's own message menu.
- Twitch and Kick replies don't use the extension at all: they go through those platforms' official APIs, from the hub.

**CrossChat's windows.** The extension places, moves and closes the windows CrossChat opens (the chat window, and the platform pages: X Live Studio, your TikTok LIVE page, Live Producer, Instagram and Rumble's chat), through the browser's own window API (`chrome.windows`). That API needs no extension permission, so the extension still asks for none. On Windows the hub still places a window it can see itself, with Windows' own window functions (they put the visible edges exactly in place); the extension closes them there too. Otherwise the hub uses the system's way (Windows' own window functions, AppleScript on a Mac, X11 on Linux) only when the extension isn't there or can't.

- It acts only when the hub asks, and the hub's jobs reach it only through the CrossChat window (the page at `127.0.0.1:4466`, the one page the extension takes jobs from), never by itself and never for a website. Paired devices can't ask for window jobs.
- It touches a window only while that window is a bare window of the kind CrossChat opens (`--app`: the browser calls it an "app" window) with a single tab, at that window's own address: the chat page for the chat window, the platform's own address (one the extension may read anyway) for a platform page. A platform page must also be the window the hub recorded when it opened it, or else one at the exact address the hub opened (and, for a page that has just opened, one that wasn't open before the hub opened it).
- Your ordinary browser windows are never moved or closed, even with the CrossChat chat or one of those platform pages open in a tab, and nor is the Theme Studio. The extension can't read the address of any other site's tab at all.
- A job names only the window's role, the address CrossChat opened, the place, and window ids. The extension answers with window ids only (and, when it can't do a job, why).

**Custom logos can't run or call out.** A theme can hold a logo only as a small PNG, WebP or JPEG inside the theme file. SVG and web addresses are refused when a theme is read, and logos are drawn as images. The Theme Studio accepts an SVG only by redrawing it as a picture.

**Other streaming apps.** With Streamlabs Desktop, CrossChat only asks its local port (`127.0.0.1:28194`) whether it is live, and sends it nothing else. **Start stream** and **Close CrossChat** are refused when another website or a paired device asks.

**Chat text is never treated as code.**

- The pages put names and messages on screen as plain text, never as HTML.
- Emotes from 7TV, BetterTTV and FrankerFaceZ are kept only when the name is a plain word and the picture is on that service's own `https` address.
- Text-to-speech reads only messages from the chat. Filtered messages and your own messages are never read, and filtered messages can't be put on stream, from any device.

**Chat history:**

- Each stream's chat is saved on your PC, in `logs\` in your CrossChat folder, one file per stream, and deleted after 90 days, or the number of days you choose in Settings → Channels & options. Turn chat history off there to keep none, or delete the folder at any time.
- Whole streams are only readable from this PC. A paired device sees one viewer's earlier messages at a time, on their viewer card. Websites can't read any of it.
- CSV exports neutralize spreadsheet formulas: a chat line starting with `=`, `+`, `-` or `@` (or with one of them after a semicolon) is written as text, so opening the file in Excel can't run anything a viewer typed.
- HTML exports escape everything.

**OBS:** the hub reads OBS's WebSocket port and password from OBS's own settings file each time it connects. It never writes them anywhere and never logs them.

**Linux: sign-ins in the desktop keyring.**

- `twitch.bin`, `kick.bin`, `rumble.bin` and `discord.bin` are encrypted as on a Mac: AES-256-CBC (from OpenSSL's libcrypto, which Python itself uses) and sealed with HMAC-SHA256, under a random 64-byte key. A changed file is refused before anything is decrypted.
- The key lives in your desktop keyring (GNOME Keyring, KWallet or another Secret Service), as the item "CrossChat: key for saved sign-ins", through libsecret's `secret-tool`. It's handed to `secret-tool` on its standard input and read back from its output, never put on a command line, where other users of the computer could see it.
- **With no keyring, nothing is kept.** If no Secret Service answers (no desktop session, no keyring installed, `secret-tool` missing), CrossChat refuses to save the sign-in, drops it, and says why. It never falls back to plain text. A locked keyring asks you to unlock it.
- As on Windows, other programs running as you can reach your unlocked keyring; other accounts on the computer can't. A copied file is useless without the key.
- The CrossChat folder (`~/.local/share/CrossChat`) is made readable by your account only (0700).
- The uninstaller removes the key from the keyring.
- The OBS script hands the hub only standard input, output and error, never OBS's own open files and sockets.

**Your files** are in `%LOCALAPPDATA%\CrossChat` (on a Mac `~/Library/Application Support/CrossChat`, on Linux `~/.local/share/CrossChat`):

- `config.json`, your channels and options, and `config.json.bak`, the one before your last change in Settings;
- `themes\`, with your default theme's name in `default.txt`;
- `quick.json`, your quick replies;
- `filters.json` and `tts.json`, your filter and text-to-speech settings;
- `devices.json`, hashes of paired devices' keys;
- `twitch.bin` and `kick.bin`, the tokens, `rumble.bin`, your Rumble API URL, and `discord.bin`, your Discord webhook, all encrypted for your Windows account (on a Mac or Linux, under CrossChat's key in your Keychain or keyring);
- `update-check.json`, when the update notice last asked GitHub and what it found;
- `logs\`, chat history;
- `crosschat.log`, and `crosschat.log.1`, the one before it. The log has no passwords, keys, tokens or cookies;
- the demo's own `quick-demo.json` and `crosschat-demo.log`.

A settings file CrossChat can't read is kept beside the new one with `.bad` at the end of its name.

## Checking a download

Every download comes with a `.sha256` file and a signed build provenance attestation. The attestation proves the download was built by this repository's release workflow from the tagged source. With the GitHub CLI:

```powershell
gh attestation verify CrossChat-Setup-<version>.exe --repo RandyNorthrup/crosschat
```

The project was called `crosschat-obs` until the end of 2026, and an attestation keeps the name from the day it was made. For 1.9.3 and older, use `--repo RandyNorthrup/crosschat-obs`.

The Windows setup program also carries an Authenticode signature by **Randy Northrup** (Azure Artifact Signing), timestamped. To check it: right-click the file → Properties → Digital Signatures, or in PowerShell `Get-AuthenticodeSignature .\CrossChat-Setup-<version>.exe` (Status should be `Valid`, the signer `CN=Randy Northrup, …`).

How releases are made:

- The release is built from a fresh checkout by a job that installs nothing on the machine. Tests run in a separate job with read-only access.
- GitHub Actions are pinned to exact commits.
- Code signing runs in the release job from a GitHub environment only `v*` tags can use. No signing secret is stored: Azure trusts GitHub's short-lived OIDC token from that environment only, and the identity it gets can only sign with CrossChat's certificate profile. The job checks the signature, signer and timestamp before publishing.
- The installer installs CrossChat's two Python packages and their dependencies at the exact versions it was tested with, checked against their SHA-256 hashes (`hub/requirements.lock`). pip refuses anything that doesn't match.

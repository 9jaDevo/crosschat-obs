# Why CrossChat can be trusted: the assurance case

[SECURITY.md](../SECURITY.md) says what CrossChat does and doesn't do. This page says why those statements hold: who might attack it, where it stops trusting, which design rules it follows, and how the usual mistakes are kept out.

## What it promises

1. **Nobody else operates it.** No website, viewer, shared theme, overlay page, foreign browser extension, unpaired device or other account on the computer can make CrossChat go live, reply, moderate or change a setting.
2. **Nobody else reads it.** The same parties can't read chat, history, accounts or settings through it. An overlay page of yours reads only what viewers see anyway.
3. **It keeps secrets.** Sign-ins are encrypted for your account on your computer, never shown on a page, never written to the log and never sent anywhere but to the service they belong to.
4. **It does nothing by surprise.** It goes live on X only for your own running stream or your own click. It contacts only the services [SECURITY.md](../SECURITY.md#what-leaves-your-pc) lists.
5. **What you download is what was built** from the public source.

## Who might attack, and what stops them

| From | What they could try | What stops it | Where it is tested |
|---|---|---|---|
| **A website in your browser** | Read `/events`, open `/x/go`, post a reply, frame the window, or reach the hub under a name of its own (DNS rebinding) | Only `127.0.0.1` and `localhost` are answered. Requests are refused by `Origin` and `Sec-Fetch-Site`. Changes are JSON from CrossChat's own pages. Framing is refused | `test_server.py`, `test_features_14.py`, `test_security.py` |
| **A shared theme** | CSS or markup that calls the hub, or loads something from another server | A request made by markup is refused by `Sec-Fetch-Dest`. A content policy allows only CrossChat, the emote services and Google Fonts. Themes are checked and filled in value by value | `test_security.py`, `theme.test.mjs` |
| **A viewer** | HTML, scripts or links in a name or message; formulas in an export; a copied streamer name; a flood of lines | Text is put on pages as text. Exports neutralize formulas. The streamer is recognized by account, or by what CrossChat itself sent. Lengths, queues and requests have limits | `alerts.test.mjs`, `pages.test.mjs`, `own-lines.test.mjs`, `test_security.py` |
| **An overlay page of yours** (from someone else, say) | Reply as you, read history, read a sign-in on its way back | It runs at an address of its own, which the browser keeps apart. It gets a reduced feed and nothing else | `test_features_14.py`, `test_security.py` |
| **Another browser extension** | Call the hub | The browser marks requests of an extension that wasn't allowed to reach this computer, and those are refused | `test_security.py` |
| **A device on your network** | Guess a pairing code, use up every connection, keep reading after it was removed | The port is open only while something is paired. A code has 6 digits, 5 minutes and 5 tries. Each address and device has a share of the connections. Removing a device ends its open pages | `test_companion.py`, `test_security.py` |
| **Any program that can connect** | Cut its connections off at the moment they are let in, which stops Python's own server on Windows for good | CrossChat lets connections in itself and carries on with the next one | `test_listener.py` |
| **Another account on the computer** | Call the hub on `127.0.0.1` | The system is asked who is calling (Windows and Linux) | `test_caller.py` |
| **A platform, or someone posing as one** | An answer that is too big, malformed or false | TLS with certificate checks, and timeouts. A message that can't be read is skipped and the rest goes on. Every reader of outside data is tried with thousands of random and half-valid inputs | `test_reliability.py`, `test_platforms.py`, `test_random_input.py` |
| **Someone changing a package on its way to you** | A changed dependency or download | Dependencies are pinned to their checksums. Workflow actions are pinned to commits. The setup program is signed. Every download has a provenance attestation | `test_install_scripts.py`, `release.yml` |

## Where trust changes

```mermaid
flowchart LR
  W["Websites, viewers,<br/>themes, other extensions"] -- untrusted --> B{{"Browser rules +<br/>refused()"}} --> H["Hub"]
  D["Devices on<br/>the network"] -- untrusted --> P{{"Pairing +<br/>remote_refused()"}} --> H
  A["Other accounts<br/>on the computer"] -- untrusted --> C{{"caller.py"}} --> H
  S["Platforms"] -- "partly trusted" --> T{{"TLS + checks"}} --> H
  H --> V{{"vault.py"}} --> F[("Sign-ins on disk")]
```

**Your own programs are trusted.** A program you run can read your files and your screen, so CrossChat can't protect you from one, and doesn't claim to.

## Design rules

These follow the principles of Saltzer and Schroeder.

- **Economy of mechanism.** Two run-time packages, no web framework, no build step. Every request passes one gate that decides whether it is answered.
- **Safe by default.** The hub listens on `127.0.0.1` only. The companion, Tailscale, Discord, the update check and X livestreams are off until you switch them on. What no rule allows is refused.
- **Complete mediation.** Every request is checked again. A paired device's key is checked on each one, so removing it works at once.
- **Open design.** The source, this page and the known weak points are public. No safety rests on a secret in the code. The keys of CrossChat's Twitch and Kick apps are in it for everyone to see: they name the app, and reach nobody's account without that person's own sign-in.
- **Separation of privilege.** The part that holds sign-ins (the hub) can't act in your browser. The part that acts in your browser (the extension) holds no sign-ins.
- **Least privilege.** The extension asks for no Chrome permissions and only for the sites it works on. Twitch and Kick are asked only for the rights that sending and moderating need. Each workflow job gets only the rights it uses.
- **Least common mechanism.** Your overlay pages, the chat window, paired devices and the demo each have an address and a feed of their own.
- **Psychological acceptability.** Pairing is a scan and a button. When CrossChat refuses something, it says why.

## Usual mistakes, and how they are kept out

| Weakness | How it is kept out |
|---|---|
| Cross-site scripting (CWE-79) | Pages build text nodes, never HTML from data. The few HTML files the hub writes itself escape every value. Every page has a content policy that runs only CrossChat's own scripts |
| Cross-site request forgery (CWE-352) | `refused()` goes by `Origin`, `Sec-Fetch-Site` and `Sec-Fetch-Dest`. Changes need JSON, which another site can't send without asking first |
| DNS rebinding (CWE-350) | The `Host` header has to be `127.0.0.1` or `localhost`, or a plain IP address for the companion |
| Path traversal (CWE-22) | Names of themes and history files are letters, digits, dashes and underscores. Overlay files must lie inside their folder once links are resolved. Windows' device names are refused |
| Command injection (CWE-78) | Programs are started with a list of arguments, never through a shell |
| Formula injection (CWE-1236) | Every exported cell that could start a formula is neutralized |
| Guessing a code (CWE-307) | 5 tries, 5 minutes, one use. Codes and keys come from the system's random source and are compared in constant time |
| Secrets in logs (CWE-532) | Addresses that hold a secret are never logged, not even by the libraries |
| Weak protection at rest (CWE-311, CWE-327) | Windows: DPAPI. Mac and Linux: AES-256 with HMAC-SHA256, a new random value each time, and a key that stays in the keyring |
| Using up memory or connections (CWE-400, CWE-770) | Limits on headers, bodies, themes, feeds, queues, and connections for each address and device |
| Weak dependencies (CWE-1395) | Two run-time packages, pinned to checksums. Dependabot watches them |
| Mistakes in the code itself | Tests on three systems and two Python versions, Ruff, type checks, CodeQL, and tests that feed the parsers random input |

## Security reviews

**December 2026, before and after 1.9.3: all of it.** The hub and its pages, the extension, the OBS script, the installers and the release workflow, measured against the five promises and the places where trust changes above.

- **How.** Every place where something from outside comes in was followed through the code: each address the hub answers, each reader of a platform's data, each script on a platform's page. Two AI review tools from different makers did this separately. Every finding was then checked against the code, and tried out where that was possible. What held up was fixed, with a test wherever a test can show it. The fixes were then reviewed too, and what that found was fixed the same way.
- **What it found.** The [changelog](../CHANGELOG.md) lists it under **Security** for 1.9.3 and the version after. The most serious: a shared theme's CSS could operate CrossChat (and go live on X, with X livestreams switched on), any browser extension could call the hub, one connection cut off at the wrong moment silenced the hub on Windows, and another account on the same computer could use it.
- **What it isn't.** No outside company and no second person took part.

The next one is due with the next change to one of those places, and by December 2027 at the latest.

## What remains

- A program you run yourself can use the hub, as it could read your files.
- On a Mac, another account signed in to the same computer can reach the hub. On Windows, one signed in over SSH can: Windows runs it among the services, which are let in because an antivirus program may pass the browser's requests on.
- The companion uses plain `http` on your home network, so someone who can read that network's traffic can read the chat. With Tailscale, that traffic is encrypted.
- TikTok, Facebook, Instagram, X and parts of YouTube and Rumble work through their pages. When a page changes, that part can stop working until CrossChat is updated.
- One person maintains CrossChat. Independent review tools check each release, but no second person does.

Found something this page misses? Please [tell us privately](https://github.com/RandyNorthrup/crosschat/security/advisories/new).

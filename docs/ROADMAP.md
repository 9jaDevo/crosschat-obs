# Roadmap for 2027

What the maintainer means to do with CrossChat until the end of 2027, and what CrossChat won't become. These are plans, not promises: one person works on it, and a platform that changes its page comes first.

Something missing? [Say so in an issue](https://github.com/RandyNorthrup/crosschat-obs/issues). Security fixes never wait for a plan.

## All year

- **Keep every platform working.** Pages and APIs change without notice, and chat that stopped is fixed before anything new is made.
- **Keep the parts current:** the two packages, the bundled Python, and the newest OBS, Chrome and systems, tested on every change.
- **See the missing things work.** [What was tested](TESTED.md#not-seen-yet) lists what nobody has seen on a real stream yet. Each needs a streamer who goes live there: [TikTok LIVE](https://github.com/RandyNorthrup/crosschat-obs/issues/2) comes first.

## Planned

| What | Why |
|---|---|
| **Alerts with your own sounds and pictures** | Alerts can be themed today, but not given a sound or picture of your own |
| **Follow alerts on Twitch and Kick** | Only TikTok's followers show up today. Twitch needs one more permission, which stays your choice |
| **Tips as alerts** | From services that a program on your own computer can ask, without a CrossChat server in between |
| **A goal widget** | Subs, follows or tips toward a number you set |
| **Filters that also act** | A word that hides a message could also time its author out, if you say so |
| **Stream titles and categories on Twitch and Kick** | Set them once, from the chat window |
| **Smaller parts** | `hub/hub.py` has grown long. Splitting it makes changes easier to review |
| **Python 3.11 or newer on Mac and Linux** | Python 3.10 has had no security fixes since October 2026. The Windows setup program brings its own Python |

## Thinking about it

- **The chat window in other languages.** Its text is English only.
- **A chat window that stays on top** of a game.
- **Signed tags,** besides the signed setup program and the attestations.
- **A second maintainer.** [Governance](../GOVERNANCE.md) says how that works.

## What CrossChat won't do

- **No CrossChat server, account or telemetry.** What would need one isn't built.
- **No reading of passwords, cookies or sign-in tokens** in your browser.
- **Nothing goes live by surprise.** A stream starts elsewhere only while yours is running, or when you press the button.
- **No streaming program.** OBS and the others do that. CrossChat is the chat beside them.

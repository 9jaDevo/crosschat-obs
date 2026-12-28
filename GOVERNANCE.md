# Governance

CrossChat has one maintainer, who makes the final decisions. Everything is discussed and decided in the open, in [issues](https://github.com/RandyNorthrup/crosschat-obs/issues) and pull requests, except security reports, which stay private until they are fixed.

| Role | Who | What they do |
|---|---|---|
| Owner and maintainer | Randy Northrup ([@RandyNorthrup](https://github.com/RandyNorthrup)) | Decides what fits, reviews and merges changes, answers security reports, keeps the [code of conduct](CODE_OF_CONDUCT.md), and makes the releases |
| Contributors | Anyone who opens an issue or a pull request | Follow [CONTRIBUTING.md](CONTRIBUTING.md) and the code of conduct |
| Security reporters | Anyone who finds a weakness | Report it [privately](https://github.com/RandyNorthrup/crosschat-obs/security/advisories/new), as [SECURITY.md](SECURITY.md) describes |

## How decisions are made

- What fits the project is written down in [CONTRIBUTING.md](CONTRIBUTING.md#what-fits-the-project).
- When people disagree, the maintainer decides and gives the reasons in the issue or pull request.
- Someone who has contributed well for a while can be asked to become a maintainer. A second maintainer is welcome.

## If the maintainer is gone

- Someone the maintainer trusts has the access to go on within a week: answer and close issues, accept changes and make releases. GitHub builds and signs a release by itself, so nothing on the maintainer's own computer is needed.
- CrossChat runs on your own computer and needs no server of ours, so the copy you have goes on working.
- All of it is in the public repository under the [MIT license](LICENSE): the source, the tests, the workflows that build the downloads, and this documentation. Anyone may continue it.
- What the license alone doesn't hand on is the name on the Windows signature, the Chrome Web Store listing and the Twitch and Kick apps that CrossChat signs in with. Your own Twitch or Kick app works in their place (`twitch_client_id` and `kick_client_id` in `config.json`).

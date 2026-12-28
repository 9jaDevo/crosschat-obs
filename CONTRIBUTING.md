# Contributing

Bug reports, ideas and pull requests are welcome on [GitHub](https://github.com/RandyNorthrup/crosschat-obs/issues). Please open an issue before a large change, so we can agree on it first. The [code of conduct](CODE_OF_CONDUCT.md) applies everywhere, and [GOVERNANCE.md](GOVERNANCE.md) says who decides what.

Found a security problem? Please [report it privately](https://github.com/RandyNorthrup/crosschat-obs/security/advisories/new), not in an issue. [SECURITY.md](SECURITY.md) has the details.

## Good places to start

- Issues labeled [good first issue](https://github.com/RandyNorthrup/crosschat-obs/labels/good%20first%20issue) are small and explained.
- A platform changed its page and something stopped working: the scripts in `extension/` are short, one per platform, with tests in `tests/js/`.
- A new preset theme: make it in the Theme Studio, export it, and add the file to `hub/presets/`.
- Anything in the documentation that is wrong or unclear.

## Run it from the source

You need Python 3.10 or newer, and Node.js 22 or newer for the JavaScript tests. There is nothing to build.

```sh
git clone https://github.com/RandyNorthrup/crosschat-obs
cd crosschat-obs
python -m venv .venv
.venv/bin/python -m pip install --require-hashes -r hub/requirements.lock              # Windows: .venv\Scripts\python
.venv/bin/python -m pip install --require-hashes -r scripts/requirements-dev.lock
.venv/bin/python hub/hub.py --demo --port 4477
```

Open <http://127.0.0.1:4477/>. The demo makes up a live stream on every platform. It connects to no account and posts nothing, so it is the safe way to try a change.

For the extension: `chrome://extensions` → **Developer mode** → **Load unpacked** → the `extension` folder.

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains the parts and how they talk to each other.

## Before you open a pull request

```sh
ruff check hub scripts tests
python -m mypy
python -m pytest -q
node --test "tests/js/*.test.mjs"
```

GitHub runs these on Windows, macOS and Linux, on the oldest and the newest Python CrossChat supports. It also installs and removes each download, and runs OBS itself with the script and the widgets.

### Tests are required

- **A new feature comes with automated tests** of what it does.
- **A fix comes with a test that fails without it.** Please check that it really does: run it once against the old code.
- At least 90% of the statements and 80% of the branches in `hub/` have to run in the tests, all systems together. `scripts/coverage_gate.py` checks it on every pull request.
- Code that reads something from outside (a platform's answer, a file, a request) gets a test in `tests/test_random_input.py` too: whatever comes in, it must not stop the rest.
- A test must not touch a real account, start a real stream or need the internet. `tests/conftest.py` gives every test an empty folder of its own.

### Coding standards

- **Python** has type annotations, checked by [mypy](https://mypy-lang.org/) as on each system, and follows [PEP 8](https://peps.python.org/pep-0008/) with lines of up to 160 characters, checked by [Ruff](https://docs.astral.sh/ruff/). Only `requests` and `websockets` may be needed at run time.
- **JavaScript** is plain modern JavaScript, checked with `node --check`: no framework, no build step, nothing loaded from another server.
- Text that comes from a viewer, a theme or a website is put on a page as text, never as HTML.
- **Every source file starts with its license**: `SPDX-License-Identifier: MIT` and the copyright line.
- Comments say why, not what. All text is in US English.

### What reviewers look at

Every change is reviewed before it is merged, the maintainer's own included, with this list:

1. Does it do what it says, on Windows, macOS and Linux?
2. Is there a test, and does it fail without the change?
3. What can a hostile viewer, website, theme or device on the network do with it? See [docs/ASSURANCE.md](docs/ASSURANCE.md).
4. Does it ask for a new permission, open a new connection or keep new data? Then SECURITY.md and PRIVACY.md say so in the same change.
5. Are the README, the docs, the wiki and `CHANGELOG.md` still true? When a page looks different, `node scripts/pictures.cjs` takes its pictures again, and `node scripts/videos.cjs` the videos.

The maintainer works alone, so independent review tools stand in for a second person, and the pull request says what they found.

## What fits the project

- **Local first.** No CrossChat server, no CrossChat account, no telemetry.
- **Official ways first.** Where a platform has an API for something, CrossChat uses it. Otherwise it works only on the streamer's own pages, in their own browser.
- **It never touches a login.** The extension reads no cookies, passwords or tokens.
- **It never goes live by surprise.** Nothing starts a stream unless the streamer's own stream is running or they pressed the button.

## Versions and releases

Versions follow [Semantic Versioning](https://semver.org/). To release one:

1. Set the version in `hub/hub.py`, `pyproject.toml`, `extension/manifest.json`, `obs/crosschat.lua` and `docs/API.md`. `tests/test_in_step.py` fails while they differ.
2. In `CHANGELOG.md`, turn `[Unreleased]` into the version and its date.
3. Merge to `main` through a pull request, and wait for every check.
4. Push the tag: `git tag -a vX.Y.Z -m "CrossChat X.Y.Z"` and `git push origin vX.Y.Z`.

`.github/workflows/release.yml` then waits for every check of that commit on `main` to pass, builds the downloads, signs the Windows setup program, records where they were built and publishes them. The extension goes to the Chrome Web Store by hand ([docs/CHROME_WEB_STORE.md](docs/CHROME_WEB_STORE.md)).

## License

CrossChat is under the [MIT license](LICENSE). By contributing, you agree that your work is too, and you confirm that you may give it. Please sign off your commits (`git commit -s`), which says so under the [Developer Certificate of Origin](https://developercertificate.org/).

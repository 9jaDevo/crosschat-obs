# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""The macOS helpers in hub/macos.py. The path handling and the rules run everywhere; the rest needs a Mac."""
import asyncio
import os
import subprocess
import sys

import hub
import macos
import pytest

mac_only = pytest.mark.skipif(sys.platform != "darwin", reason="needs macOS")


def test_a_browser_is_named_by_its_app_folder(tmp_path):
    assert macos.bundle("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") == "/Applications/Google Chrome.app"
    assert macos.bundle("/Applications/Microsoft Edge.app/") == "/Applications/Microsoft Edge.app"
    mine = tmp_path / "My Browser.app"
    mine.mkdir()
    assert macos.browser(str(mine)) == str(mine)
    assert macos.browser(str(tmp_path / "Missing.app")) is None
    assert macos.browser(str(tmp_path)) is None                  # a folder, but not an app


def test_no_browser_means_no_windows():
    assert macos.windows(None, "CrossChat") == []
    macos.place(None, 0, 0, 1, 1)                                # nothing to move or close: nothing happens
    macos.close(None)


def test_a_refusal_is_not_asked_again_for_a_minute(monkeypatch):
    asked = []
    monkeypatch.setattr(macos, "_refused", {"until": 0.0})
    monkeypatch.setattr(macos, "_script", lambda *a, **k: asked.append(a) or None)     # macOS says no, or nobody answers
    assert macos.windows("/Applications/Google Chrome.app", "CrossChat") is None
    assert macos.windows("/Applications/Google Chrome.app", "CrossChat") is None
    assert len(asked) == 1                                       # the second time CrossChat didn't even ask


def test_a_window_opens_even_when_crosschat_may_not_manage_it(monkeypatch):
    answers = iter([[], None])                                   # before: no windows; after: macOS refuses
    launched = []
    monkeypatch.setattr(macos, "windows", lambda app, prefix=None: next(answers))
    monkeypatch.setattr(macos.subprocess, "run", lambda command, **k: launched.append(command))
    handle = asyncio.run(macos.open_app("/Applications/Google Chrome.app", "http://127.0.0.1:4466/", (10, 20, 300, 400)))
    assert handle is None
    assert launched == [["open", "-n", "-a", "/Applications/Google Chrome.app", "--args", "--app=http://127.0.0.1:4466/",
                         "--window-position=10,20", "--window-size=300,400"]]


@mac_only
def test_the_hub_does_its_windows_jobs_the_mac_way(home):
    home(None)
    assert hub.MAC
    left, top, right, bottom = hub.work_area()
    assert right > left and bottom > top
    assert hub.obs_open(os.getpid()) and not hub.obs_open(2 ** 22 + 12345)
    assert hub.network_category("192.168.1.20") == ""
    assert isinstance(hub.browser_windows("CrossChat"), list)


@mac_only
def test_obs_settings_default_to_obs_own_folder_on_a_mac(home, tmp_path, monkeypatch):
    assert macos.OBS_SETTINGS == os.path.expanduser("~/Library/Application Support/obs-studio")
    folder = tmp_path / "obs-studio" / "plugin_config" / "obs-websocket"
    folder.mkdir(parents=True)
    (folder / "config.json").write_text('{"server_port": 4999, "server_password": "pw", "server_enabled": true}')
    monkeypatch.setattr(macos, "OBS_SETTINGS", str(tmp_path / "obs-studio"))
    home(None)
    assert hub.obs_settings() == {"host": "127.0.0.1", "port": 4999, "password": "pw", "enabled": True}


class Browser:
    """The answers of a Mac's browser to CrossChat's window script, and what it was asked."""

    def __init__(self, monkeypatch, answers):
        self.asked, self.answers = [], answers
        monkeypatch.setattr(macos, "_refused", {"until": 0.0})
        monkeypatch.setattr(macos, "_later", lambda job, *a: job(*a))
        monkeypatch.setattr(macos, "_script", self.script)
        monkeypatch.setattr(macos.subprocess, "run", lambda command, **kw: self.asked.append(tuple(command[:4])))

    def script(self, source, *argv, timeout=10):
        self.asked.append(argv)
        if argv and argv[1] == "list":
            return self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return "ok"


APP = "/Applications/Google Chrome.app"


def test_the_new_window_is_found_placed_and_closed_by_its_number(monkeypatch):
    mac = Browser(monkeypatch, ["[1, 2]", "[1, 2]", "[1, 2, 7]"])
    assert asyncio.run(macos.open_app(APP, "http://127.0.0.1:4466/", (10, 20, 300, 400))) == (APP, 7)
    assert mac.asked[1] == ("open", "-n", "-a", APP) and mac.asked[-1] == (APP, "place", 7, 10, 20, 300, 400)
    macos.close((APP, 7))
    macos.close_titled(APP, "CrossChat")
    assert mac.asked[-2:] == [(APP, "close", 7), (APP, "close-titled", "CrossChat")]
    before = len(mac.asked)
    macos.close(None)
    macos.place(None, 1, 2, 3, 4)
    macos.close_titled(None, "CrossChat")
    assert len(mac.asked) == before                                                      # nothing to do: macOS isn't asked


def test_a_window_that_never_shows_or_a_refusal_halfway_ends_the_search(monkeypatch):
    Browser(monkeypatch, ["[1]"])
    assert asyncio.run(macos.open_app(APP, "http://a", (1, 2, 3, 4), wait=0.3)) is None
    Browser(monkeypatch, ["[1]", None])
    assert asyncio.run(macos.open_app(APP, "http://a", (1, 2, 3, 4), wait=5)) is None

    def broken(*a, **k):
        raise OSError("no open")
    monkeypatch.setattr(macos.subprocess, "run", broken)
    assert asyncio.run(macos.open_app(APP, "http://a", (1, 2, 3, 4))) is None


def test_an_odd_window_list_counts_as_none(monkeypatch):
    Browser(monkeypatch, ["not json"])
    assert macos.windows(APP) == []


def test_the_screens_size_is_asked_now_and_then_and_checked(monkeypatch):
    monkeypatch.setattr(macos, "_screen", {"at": 0.0, "area": (0, 25, 1440, 900)})
    answers = ["[0, 38, 1728.4, 1080]", "[0, 0, 0, 0]", None]
    monkeypatch.setattr(macos, "_script", lambda *a, **k: answers.pop(0))
    assert macos.work_area() == macos.work_area() == (0, 38, 1728, 1080) and len(answers) == 2      # (asked once)
    for _ in range(2):
        macos._screen["at"] = 0.0
        assert macos.work_area() == (0, 38, 1728, 1080)                                  # nonsense or no answer: the last one known


def test_apples_script_runner_is_asked_without_a_shell(monkeypatch):
    ran = []

    def run(command, **kw):
        ran.append((command, kw))
        if len(ran) == 3:
            raise subprocess.TimeoutExpired("osascript", 10)
        return subprocess.CompletedProcess(command, 0 if len(ran) == 1 else 1, " [1] \n", "")
    monkeypatch.setattr(macos.subprocess, "run", run)
    assert macos._script("code", "a; rm -rf /", 5) == "[1]"
    assert ran[0][0] == ["osascript", "-l", "JavaScript", "-e", "code", "a; rm -rf /", "5"] and not ran[0][1].get("shell")
    assert macos._script("code") is None and macos._script("code") is None               # refused; no answer
    ran.clear()
    macos.message_box('say "hi"')
    assert ran[0][0][-1] == 'say "hi"'                                                   # (an argument, never part of the script)

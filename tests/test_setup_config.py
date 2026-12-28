# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""hub/setup_config.py, which the installers run: the first config.json, and OBS's WebSocket server."""
import json
import os
import subprocess
import sys

import config_file
import pytest
import setup_config

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(HERE, "config.example.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def answers(monkeypatch):
    for name in [n for n in os.environ if n.startswith("CROSSCHAT_")]:
        monkeypatch.delenv(name)
    return lambda **given: [monkeypatch.setenv("CROSSCHAT_" + k, v) for k, v in given.items()]


def test_the_installers_answers_become_config_json(tmp_path, answers):
    answers(TWITCH=" me ", YOUTUBE="@me", TIKTOK="tok", FACEBOOK="1", X="1", X_AUTO="0", X_TITLE="Evening stream", EMOTES="0", UPDATES="1")
    setup_config.config(TEMPLATE, str(tmp_path / "config.json"))
    made, template = read(tmp_path / "config.json"), json.load(open(TEMPLATE, encoding="utf-8-sig"))
    assert (made["twitch"], made["youtube"], made["kick"], made["tiktok"]) == ("me", "@me", "", "tok")
    assert made["facebook"] is True and made["instagram"] is False
    assert (made["x"]["enabled"], made["x"]["auto_go_live"], made["x"]["title"], made["x"]["source"]) == (
        True, False, "Evening stream", template["x"]["source"])
    assert not any(made["emotes"].values()) and made["updates"] == {"check": True}


def test_nothing_that_goes_online_is_switched_on_without_a_yes(tmp_path, answers):
    answers()
    setup_config.config(TEMPLATE, str(tmp_path / "config.json"))
    made = read(tmp_path / "config.json")
    assert made["updates"] == {"check": False} and made["x"]["enabled"] is False and made["facebook"] is False
    assert (made["twitch"], made["youtube"], made["kick"], made["tiktok"]) == ("", "", "", "")


def test_your_config_json_is_never_replaced(tmp_path):
    target = tmp_path / "config.json"
    setup_config.ensure(TEMPLATE, str(target))
    assert read(target) == json.load(open(TEMPLATE, encoding="utf-8-sig"))
    target.write_text('{"twitch": "me"}', encoding="utf-8")
    setup_config.ensure(TEMPLATE, str(target))
    assert read(target) == {"twitch": "me"}


def test_obs_websocket_is_switched_on_with_a_password(tmp_path):
    path = tmp_path / "obs-websocket" / "config.json"
    setup_config.websocket(str(path))                                           # OBS never made one yet
    made = read(path)
    assert made["server_enabled"] and made["auth_required"] and made["server_port"] == 4455 and len(made["server_password"]) >= 16
    setup_config.websocket(str(path))
    assert read(path) == made                                                   # its password stays
    path.write_text('\ufeff{"server_port": 4456, "server_password": "mine", "server_enabled": false, "other": 1}', encoding="utf-8")
    setup_config.websocket(str(path))
    assert read(path) == {"server_port": 4456, "server_password": "mine", "server_enabled": True, "other": 1}
    path.write_text('{"auth_required": false}', encoding="utf-8")               # (switched off by its owner: left so)
    setup_config.websocket(str(path))
    assert read(path) == {"auth_required": False, "server_enabled": True}


def test_the_commands_the_installers_run(tmp_path):
    def command(*words):
        return subprocess.run([sys.executable, os.path.join(HERE, "hub", "setup_config.py"), *words], capture_output=True, text=True)
    assert command("ensure", TEMPLATE, str(tmp_path / "a.json")).returncode == 0 and (tmp_path / "a.json").exists()
    assert command("config", TEMPLATE, str(tmp_path / "b.json")).returncode == 0 and (tmp_path / "b.json").exists()
    assert command("websocket", str(tmp_path / "c.json")).returncode == 0 and read(tmp_path / "c.json")["server_enabled"]
    wrong = command("ensure", TEMPLATE)
    assert wrong.returncode == 1 and "Used by the installers" in wrong.stderr


def test_a_damaged_file_is_set_aside_or_left_where_it_is(tmp_path):
    path = tmp_path / "filters.json"
    path.write_text("{ broken", encoding="utf-8")
    assert config_file.set_aside(str(path)) and (tmp_path / "filters.json.bad").read_text() == "{ broken"
    assert config_file.set_aside(str(path)) is False                            # nothing there


def test_one_setting_in_a_config_json_there_is_none_of_or_of_the_wrong_shape(tmp_path):
    path = tmp_path / "config.json"
    config_file.change(str(path), "twitch", "me")
    assert read(path) == {"twitch": "me"}
    path.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError, match="isn't a settings file"):
        config_file.change(str(path), "twitch", "me")
    assert read(path) == [1, 2]


def test_whether_a_process_is_there(monkeypatch):
    for trouble, there in ((None, True), (ProcessLookupError(), False), (PermissionError(), True), (OSError(), False)):
        def kill(pid, signal, trouble=trouble):
            if trouble:
                raise trouble
        monkeypatch.setattr(config_file.os, "kill", kill)
        assert config_file.process_running(4) is there

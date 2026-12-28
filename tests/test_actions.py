# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""What the chat window's buttons set going, from the request to the outcome: connecting and disconnecting accounts,
sending replies and moderating (with a stand-in for each platform's API), and whether the companion may listen."""
import asyncio
import json
import subprocess
import urllib.parse

import discord_relay
import hub
import kick_api
import pytest
import requests
import rumble_api
import twitch_api
from test_accounts import Answer, Net
from test_companion import drain, http, post, run, serving
from test_live_feeds import until

pytestmark = pytest.mark.usefixtures("plain_files")
real_sleep = asyncio.sleep
RUMBLE = "https://rumble.com/-livestream-api/get-data?key=made-up"             # gitleaks:allow


@pytest.fixture
def quick(monkeypatch):
    async def sleep(seconds):
        await real_sleep(0.001)
    monkeypatch.setattr(hub.asyncio, "sleep", sleep)
    monkeypatch.setattr(twitch_api, "WHO_PAUSES", (0.001, 0.001))
    monkeypatch.setattr(kick_api, "WHO_PAUSES", (0.001, 0.001))


async def press(port, path, body=None):
    status, _, answer = await post(port, path, body or {})
    assert status == 200, answer
    return json.loads(answer)


async def event(queue, kind, seconds=5):
    """The next event of a kind."""
    while True:
        found = await asyncio.wait_for(queue.get(), seconds)
        if found["type"] == kind:
            return found


def listening(queue=None):
    queue = queue or asyncio.Queue()
    hub.clients.add(queue)
    return queue


# ---- Twitch's sign-in --------------------------------------------------------------------------------------------------
CODE = Answer(200, {"device_code": "dc", "user_code": "ABCD", "verification_uri": "https://www.twitch.tv/activate", "interval": 1})
ME = Answer(200, {"data": [{"id": "1", "login": "me"}]})
TOKENS = Answer(200, {"access_token": "at", "refresh_token": "rt"})


def twitch_sign_in(home, monkeypatch, script):
    """Press Connect Twitch: the states the window is told, in order."""
    home({"twitch": "chan"})
    net = Net(monkeypatch, twitch_api)
    net.script = script

    async def test(port):
        queue = listening()
        assert await press(port, "/twitch/connect") == {"ok": True}
        states = [await event(queue, "twitch_auth")]
        if states[0]["state"] == "pending":
            states.append(await event(queue, "twitch_auth"))
        return states
    return run(serving(test))


def test_connecting_twitch(home, monkeypatch, quick):
    waiting = Answer(400, {"message": "authorization_pending"})
    states = twitch_sign_in(home, monkeypatch, {"POST /device": CODE, "POST /token": [waiting, TOKENS], "GET /users": ME})
    assert states == [{"type": "twitch_auth", "state": "pending", "user_code": "ABCD", "verification_uri": "https://www.twitch.tv/activate"},
                      {"type": "twitch_auth", "state": "on", "login": "me"}]


@pytest.mark.parametrize("trouble", [requests.ConnectionError("no network"), Answer(503, text="busy"), Answer(429, text="slow down")])
def test_a_short_outage_while_you_type_the_code_does_not_end_the_sign_in(home, monkeypatch, quick, trouble):
    states = twitch_sign_in(home, monkeypatch, {"POST /device": CODE, "POST /token": [trouble, trouble, TOKENS], "GET /users": ME})
    assert states[-1]["state"] == "on"


@pytest.mark.parametrize("trouble", [requests.ConnectionError("no network"), Answer(503, text="busy")])
def test_a_short_outage_right_after_the_code_does_not_cost_the_sign_in(home, monkeypatch, quick, trouble):
    states = twitch_sign_in(home, monkeypatch, {"POST /device": CODE, "POST /token": TOKENS, "GET /users": [trouble, trouble, ME]})
    assert states[-1] == {"type": "twitch_auth", "state": "on", "login": "me"}


@pytest.mark.parametrize("script, why", [
    ({"POST /device": requests.ConnectionError("HTTPSConnectionPool(host=...)")}, "Twitch did not answer. Try again in a moment."),
    ({"POST /device": Answer(200, text="<html>")}, "Twitch did not answer. Try again in a moment."),
    ({"POST /device": Answer(400)}, "Twitch refused to start the sign-in (400)"),
    ({"POST /device": CODE, "POST /token": Answer(400, {"message": "invalid device code"})}, "Twitch did not sign in (invalid device code)."),
    ({"POST /device": CODE, "POST /token": TOKENS, "GET /users": requests.ConnectionError("no network")},
     "Twitch didn't say which account this is. Press Connect again."),
])
def test_a_twitch_sign_in_that_fails_says_why(home, monkeypatch, quick, script, why):
    assert twitch_sign_in(home, monkeypatch, script)[-1] == {"type": "twitch_auth", "state": "error", "why": why}
    assert not hub.TW.on()


def test_a_twitch_sign_in_that_cannot_be_saved_is_told(home, monkeypatch, quick):
    def full(*a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(twitch_api, "replace_file", full)
    states = twitch_sign_in(home, monkeypatch, {"POST /device": CODE, "POST /token": TOKENS, "GET /users": ME})
    assert states[-1]["state"] == "on"                                          # it works until CrossChat closes
    assert "Could not save it" in hub.messages[-1]["text"]


def test_disconnecting_twitch_and_kick(home, monkeypatch):
    home({})
    net, other = Net(monkeypatch, twitch_api), Net(monkeypatch, kick_api)
    net.script = other.script = {"POST /revoke": Answer(200)}
    hub.TW.tokens, hub.KK.tokens = {"access_token": "at"}, {"access_token": "kt"}

    async def test(port):
        queue = listening()
        assert await press(port, "/twitch/disconnect") == {"ok": True}
        assert (await event(queue, "twitch_auth"))["state"] == "off"
        net.script = other.script = {"POST /revoke": requests.ConnectionError("no network")}
        answer = await press(port, "/kick/disconnect")
        assert answer["ok"] and "Kick didn't confirm" in answer["why"]
        assert (await event(queue, "kick_auth"))["state"] == "off"
    run(serving(test))


def test_a_crosschat_without_its_own_apps_says_so(home):
    home({})
    hub.TW.client_id = hub.KK.client_id = ""

    async def test(port):
        assert "twitch_client_id" in (await press(port, "/twitch/connect"))["why"]
        assert "kick_client_id" in (await press(port, "/kick/connect"))["why"]
    run(serving(test))


# ---- Kick's sign-in ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("script, back, state, words", [
    ({"POST /token": TOKENS, "GET /users": Answer(200, {"data": [{"user_id": 1, "name": "me"}]})}, "code=abc", "on", "connected to CrossChat as me"),
    ({}, "error=access_denied&error_description=You+said+no", "error", "not connected"),
    ({"POST /token": requests.ConnectionError("HTTPSConnectionPool(host=...)")}, "code=abc", "error", "not connected"),
    ({"POST /token": TOKENS, "GET /users": Answer(500)}, "code=abc", "error", "not connected"),
])
def test_connecting_kick(home, monkeypatch, script, back, state, words):
    home({"kick": "chan"})
    Net(monkeypatch, kick_api).script = script

    async def test(port):
        queue = listening()
        asked = urllib.parse.parse_qs(urllib.parse.urlsplit((await press(port, "/kick/connect"))["url"]).query)
        assert (await event(queue, "kick_auth"))["state"] == "pending"
        status, head, _ = await http(port, "GET", "/kick/callback?%s&state=%s" % (back, asked["state"][0]))
        assert status == 303 and "/kick/done" in head
        told = await event(queue, "kick_auth")
        assert told["state"] == state and "HTTPSConnectionPool" not in told.get("why", "")
        assert words in (await http(port, "GET", "/kick/done"))[2].decode()
    run(serving(test))


# ---- Rumble and Discord ----------------------------------------------------------------------------------------------------
def test_connecting_and_disconnecting_rumble(home, monkeypatch):
    folder = home({})
    monkeypatch.setattr(hub, "streaming", asyncio.Event())

    async def test(port):
        queue = listening()
        assert "isn't a Rumble" in (await press(port, "/rumble/connect", {"url": "https://evil.example/?key=1"}))["why"]
        assert await press(port, "/rumble/connect", {"url": RUMBLE}) == {"ok": True}
        assert "rumble" not in hub.status                                       # (no stream: nothing to wait for)
        hub.streaming.set()
        assert await press(port, "/rumble/connect", {"url": RUMBLE}) == {"ok": True} and hub.status["rumble"] == "waiting"
        assert "made-up" not in json.dumps(drain(queue))                        # the address holds a key: it never leaves the hub
        assert (folder / "rumble.bin").exists()
        hub.viewers["rumble"] = 4
        assert await press(port, "/rumble/disconnect") == {"ok": True}
        assert "rumble" not in hub.status and "rumble" not in hub.viewers and not (folder / "rumble.bin").exists()
        monkeypatch.setattr(rumble_api, "replace_file", full_disk)
        assert "Could not save it" in (await press(port, "/rumble/connect", {"url": RUMBLE}))["why"] and not hub.RB.on()
    run(serving(test))


def full_disk(*a):
    raise OSError(28, "No space left on device")


def test_a_discord_webhook_that_cannot_be_saved_or_reached_says_so(home, monkeypatch):
    home({})
    hook = "https://discord.com/api/webhooks/%s/%s" % ("1" * 18, "x" * 68)      # gitleaks:allow
    monkeypatch.setattr(discord_relay.requests, "get", lambda url, **kw: Answer(200, {"id": "1" * 18, "name": "chat"}))
    monkeypatch.setattr(discord_relay.requests, "post", lambda url, **kw: Answer(500))

    async def test(port):
        monkeypatch.setattr(discord_relay, "replace_file", full_disk)
        assert "Could not save it" in (await press(port, "/discord/connect", {"url": hook}))["why"] and not hub.DC.on()
        monkeypatch.undo_file()
        assert await press(port, "/discord/connect", {"url": hook}) == {"ok": True}
        assert "answered 500" in (await press(port, "/discord/test"))["why"]
        monkeypatch.setattr(discord_relay, "replace_file", full_disk)
        assert "Could not save it" in (await press(port, "/discord/options", {"live": False}))["why"]
    kept = discord_relay.replace_file
    monkeypatch.undo_file = lambda: monkeypatch.setattr(discord_relay, "replace_file", kept)
    run(serving(test))


@pytest.mark.parametrize("answer, words", [
    (requests.ConnectionError("https://discord.com/api/webhooks/1/secret"), "did not answer"), (Answer(404), "doesn't know that webhook"),
    (Answer(500), "answered 500"), (Answer(200, text="<html>"), "wasn't readable"), (Answer(200, []), "wasn't readable"),
    (Answer(200, {"id": "2"}), "another webhook")])
def test_a_webhook_discord_does_not_confirm_is_not_kept(tmp_path, monkeypatch, answer, words):
    def get(url, **kw):
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(discord_relay.requests, "get", get)
    relay = discord_relay.Discord(str(tmp_path / "d.bin"), hub.NAMES)
    with pytest.raises(discord_relay.DiscordError, match=words) as told:
        relay.set("https://discord.com/api/webhooks/%s/%s" % ("1" * 18, "x" * 68))      # gitleaks:allow
    assert "secret" not in str(told.value) and not relay.on() and not (tmp_path / "d.bin").exists()


# ---- sending replies ---------------------------------------------------------------------------------------------------------
class Account:
    """A signed-in Twitch or Kick that notes what it is asked to do."""

    def __init__(self, error=None):
        self.did, self.error = [], error

    def on(self):
        return True

    def state(self):
        return {"state": "on"}

    def send(self, *said):
        self.did.append(said)
        if self.error:
            raise self.error

    moderate = send


def outcome(home, body, path="/send", config=None, twitch=None, kick=None, window=None):
    """Press Send (or a moderation button) and wait for what the window is told."""
    home(config or {"twitch": "chan", "kick": "kchan"})
    if twitch:
        hub.TW = twitch
    if kick:
        hub.KK = kick

    async def test(port):
        queue = listening()
        if window:
            hub.state["executor"] = queue
        answer = await press(port, path, body)
        assert answer["ok"], answer
        if window:
            job = (await event(queue, "outbox"))["job"]
            hub.jobs[job["id"]].set_result(window(job))
        told = await event(queue, "sent")
        assert told["job_id"] == answer["job_id"]
        return told["answer"]
    return run(serving(test))


def test_a_reply_goes_out_on_each_platform_its_own_way(home):
    twitch, kick, jobs = Account(), Account(), []

    def window(job):
        jobs.append(job)
        return {"youtube": {"ok": True}}
    answer = outcome(home, {"text": "@Ann  hello\nthere", "to": ["twitch", "kick", "youtube", "x", "nowhere"],
                            "reply": {"p": "twitch", "id": "abc-1;x", "name": "Ann"}}, twitch=twitch, kick=kick, window=window)
    assert answer == {"twitch": {"ok": True}, "kick": {"ok": True}, "youtube": {"ok": True}, "x": {"ok": False, "why": "no answer"}}
    assert twitch.did == [("chan", "hello there", "abc-1x")]                    # threaded: Twitch adds the @name itself
    assert kick.did == [("kchan", "@Ann hello there", "")]                      # (the message replied to is not Kick's)
    assert jobs[0]["to"] == ["youtube", "x"] and jobs[0]["text"] == "@Ann hello there"


def test_replies_that_cannot_go_out_say_why(home):
    assert outcome(home, {"text": "hi", "to": ["twitch", "kick", "youtube"]}) == {
        "twitch": {"ok": False, "why": "Connect Twitch in Settings to reply on Twitch"},
        "kick": {"ok": False, "why": "Connect Kick in Settings to reply on Kick"},
        "youtube": {"ok": False, "why": hub.NO_EXECUTOR}}
    refused = outcome(home, {"text": "hi", "to": ["twitch", "kick"]}, twitch=Account(twitch_api.TwitchError("Slow mode")),
                      kick=Account(requests.ConnectionError()))
    assert refused == {"twitch": {"ok": False, "why": "Slow mode"}, "kick": {"ok": False, "why": "Kick did not answer"}}


def test_test_mode_posts_nothing(home):
    twitch, kick = Account(), Account()
    answer = outcome(home, {"text": "hi", "to": ["twitch", "kick"], "dry": True}, twitch=twitch, kick=kick)
    assert twitch.did == kick.did == [] and all(a == {"ok": False, "why": "test mode, nothing is posted"} for a in answer.values())


@pytest.mark.parametrize("body, why", [({"text": " \n ", "to": ["twitch"]}, "nothing to send"), ({"text": "hi", "to": ["nowhere"]}, "no platform"),
                                       ({"text": "x" * 501, "to": ["twitch"]}, "too long for Twitch")])
def test_a_reply_that_cannot_be_sent_is_turned_away_at_once(home, body, why):
    home({})

    async def test(port):
        answer = await press(port, "/send", body)
        assert answer["ok"] is False and why in answer["why"]
    run(serving(test))


# ---- moderating ----------------------------------------------------------------------------------------------------------------
def test_moderating_on_twitch_and_kick(home):
    for p, channel in (("twitch", "chan"), ("kick", "kchan")):
        account = Account()
        body = {"p": p, "action": "timeout", "name": "Bo", "user_id": "5 ;", "message_id": "m-1", "seconds": 60, "reason": " be\nnice "}
        assert outcome(home, body, "/mod", **{p: account}) == {"ok": True}
        assert account.did == [(channel, "timeout", "5", "m-1", 60, "be nice")]
        refused = (twitch_api.TwitchError if p == "twitch" else kick_api.KickError)("Not a moderator")
        assert outcome(home, body, "/mod", **{p: Account(refused)}) == {"ok": False, "why": "Not a moderator"}
        assert outcome(home, body, "/mod", **{p: Account(requests.ConnectionError())})["why"] == "%s did not answer" % hub.NAMES[p]
        assert outcome(home, body, "/mod")["why"] == "Connect %s in Settings to moderate %s chat." % (hub.NAMES[p], hub.NAMES[p])


def test_moderating_on_youtube_is_the_extensions_job(home):
    body = {"p": "youtube", "action": "delete", "message_id": "abc"}
    assert outcome(home, body, "/mod", window=lambda job: {"ok": True, "job": job["action"]})["ok"] is True
    assert outcome(home, body, "/mod") == {"ok": False, "why": hub.NO_EXECUTOR}


def test_what_a_platform_cannot_do_is_turned_away_at_once(home):
    home({})

    async def test(port):
        assert (await press(port, "/mod", {"p": "tiktok", "action": "ban"}))["ok"] is False
        assert "no longer in the chat" in (await press(port, "/mod", {"p": "rumble", "action": "delete", "message_id": "gone"}))["why"]
    run(serving(test))


# ---- whether the companion may listen --------------------------------------------------------------------------------------------
class Ran:
    def __init__(self, out, code=0):
        self.stdout, self.returncode = out, code


def test_how_windows_rates_the_network(monkeypatch):
    monkeypatch.setattr(hub, "MAC", False)
    monkeypatch.setattr(hub, "LINUX", False)
    asked = []

    def answers(found):
        def job(command, **kw):
            asked.append(command[-1])
            if isinstance(found, Exception):
                raise found
            return found
        monkeypatch.setattr(hub.subprocess, "run", job)
        return hub.network_category("192.168.1.5'; Remove-Item x")
    assert answers(Ran("Private\r\n")) == "Private" and "'192.168.1.5'" in asked[0] and "Remove-Item" not in asked[0]
    assert answers(Ran("", 1)) == "" and answers(Ran("  \n")) == ""
    assert answers(OSError("no PowerShell")) == "" and answers(subprocess.TimeoutExpired("powershell", 15)) == ""
    monkeypatch.setattr(hub, "LINUX", True)
    assert answers(Ran("Private\r\n")) == ""                                    # (only Windows can say)


@pytest.mark.parametrize("mac, linux, category, words", [
    (False, False, "Private", ""), (False, False, "DomainAuthenticated", ""), (False, False, "Public", "Public"),
    (False, False, "", "couldn't ask Windows"), (True, False, "", "macOS doesn't tell"), (False, True, "", "Linux doesn't tell")])
def test_the_companion_listens_only_on_a_network_known_to_be_private(monkeypatch, mac, linux, category, words):
    monkeypatch.setattr(hub, "MAC", mac)
    monkeypatch.setattr(hub, "LINUX", linux)
    monkeypatch.setattr(hub, "network_category", lambda address: category)
    why = run(hub.network_refusal("192.168.1.5"))
    assert (words in why and why.startswith("The companion stays off")) if words else why == ""
    assert run(hub.network_refusal("127.0.0.1")) == "This PC is not on a network."


def test_a_companion_port_in_use_is_told(home):
    async def go():
        taken = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
        port = taken.sockets[0].getsockname()[1]
        home({"remote": {"bind": "127.0.0.1", "port": port}})
        hub.DEV.start_pairing()
        await hub.lan_on()
        taken.close()
        assert hub.remote_server is None and "could not open port %d" % port in hub.remote_why
        assert "could not open port %d" % port in hub.messages[-1]["text"]
        await hub.lan_on()                                                      # free again
        assert hub.remote_server and hub.remote_why == ""
        await hub.remote_off()
        assert hub.remote_server is None
    run(go())


def test_the_companion_starts_over_on_another_network(home, monkeypatch):
    async def go():
        home({"remote": {"port": 0}})
        where = {"ip": "127.0.0.1", "why": ""}
        did = []

        async def refusal(address):
            return where["why"]

        async def lan_on():
            did.append("on")
        monkeypatch.setattr(hub, "lan_ip", lambda: where["ip"])
        monkeypatch.setattr(hub, "network_refusal", refusal)
        monkeypatch.setattr(hub, "lan_on", lan_on)
        monkeypatch.setattr(hub, "lan_off", lambda: did.append("off"))
        monkeypatch.setattr(hub, "remote_server", object())
        monkeypatch.setattr(hub, "remote_address", "127.0.0.1")
        hub.DEV.start_pairing()
        await hub.companion_round(1)
        assert did == []
        where["ip"] = "10.0.0.7"                                                # another network
        await hub.companion_round(2)
        assert did == ["off", "on"]
        where.update(ip="127.0.0.1", why="Public now")                          # the same one, switched to Public
        await hub.companion_round(3)
        assert did == ["off", "on"]                                             # (looked at every fourth round)
        await hub.companion_round(4)
        assert did == ["off", "on"] * 2
    run(go())


def test_this_pcs_address_without_a_network(monkeypatch):
    class NoNetwork:
        def __init__(self, *a):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def connect(self, where):
            raise OSError("network is unreachable")
    monkeypatch.setattr(hub.socket, "socket", NoNetwork)
    assert hub.lan_ip() == "127.0.0.1"


def test_a_missing_tailscale_port_is_told(home, monkeypatch):
    async def go():
        taken = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
        port = taken.sockets[0].getsockname()[1]
        home({"remote": {"tailscale": True, "port": port}})
        monkeypatch.setattr(hub.tailscale, "address", lambda: "127.0.0.1")
        hub.DEV.start_pairing()
        await hub.tailscale_on()
        taken.close()
        assert hub.tailscale_server is None and "could not open port %d" % port in hub.companion_event()["why"]
    run(go())


# ---- X -------------------------------------------------------------------------------------------------------------------------
def test_x_is_only_ever_made_public_by_a_public_stream(home, monkeypatch):
    home({"x": {"enabled": True}})
    monkeypatch.setattr(hub, "streaming", asyncio.Event())
    opened = []

    async def open_page(role, url, where):
        opened.append(url)
    monkeypatch.setattr(hub, "open_page", open_page)

    async def test(port):
        async def go(mode):
            return (await http(port, "GET", "/x/go?mode=" + mode))[2].decode(), opened[-1].partition("#")[2], hub.state["x_armed"]
        assert await go("live") == ("The stream is not live, so X was only opened", "", None)
        hub.streaming.set()
        hub.state["local"] = True                                               # (a test to this PC only)
        assert (await go("live"))[1:] == ("", None)
        hub.state["local"] = False
        said, tail, armed = await go("live")
        assert (said, tail, armed[0]) == ("live", "golive", "live")
        assert (await go("private"))[1] == "golive-private" and (await go("dry"))[1] == "golive-dry"
        hub.X.clear()
        assert (await http(port, "GET", "/x/go?mode=live"))[2] == b"X is switched off in config.json" and len(opened) == 5
    try:
        run(serving(test))
    finally:
        hub.state["local"] = False


@pytest.mark.parametrize("query, words", [
    ("ok=1&mode=live", "X: live."), ("ok=0&mode=live&step=title<b>", "stopped at: titleb"), ("ok=1&mode=end", "livestream ended"),
    ("ok=0&mode=end&step=button", "could not end the livestream there (button)"), ("ok=1&mode=dry", "X test (dry): worked"),
    ("ok=0&mode=private&step=menu", "X test (private): stopped at: menu")])
def test_how_x_went_is_told(home, query, words):
    home({"x": {"enabled": True}})
    hub.status["x"], hub.state["x_end"] = "on", True

    async def test(port):
        assert (await http(port, "GET", "/x/result?" + query))[0] == 200
        assert words in hub.messages[-1]["text"]
        if "mode=end" in query:
            assert hub.state["x_end"] is False and hub.status["x"] == ("off" if "ok=1" in query else "on")
    run(serving(test))
    hub.state["x_end"] = False


# ---- the update notice ---------------------------------------------------------------------------------------------------------------
def test_an_update_check_that_fails_says_nothing_and_a_full_disk_does_not_matter(home, monkeypatch, quick):
    home({"updates": {"check": True}})
    asked = []

    def newest(version):
        asked.append(version)
        raise hub.updates.UpdateError("GitHub did not answer")

    async def go():
        queue = asyncio.Queue()
        hub.local_clients.add(queue)
        monkeypatch.setattr(hub.updates, "newest", newest)
        monkeypatch.setattr(hub.config_file, "replace_file", full_disk)
        hub.update_state.update(checked=0, found=None)
        await until(lambda: queue.qsize() > 0, hub.update_watch())
        return drain(queue)
    told = run(go())[0]
    assert asked == [hub.VERSION] and told["version"] == ""
    hub.update_state.update(checked=0, found=None, wake=None)

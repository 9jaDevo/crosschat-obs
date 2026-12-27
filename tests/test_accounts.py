# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Twitch's, Kick's and Rumble's official APIs, against a stand-in for their servers: signing in, renewing, sending,
moderating, and what CrossChat makes of every kind of refusal. Nothing here reaches the internet."""
import json
import threading
import time
import urllib.parse

import kick_api
import pytest
import requests
import rumble_api
import twitch_api

pytestmark = pytest.mark.usefixtures("plain_files")


class Answer:
    def __init__(self, status=200, body=None, text=None, reason="OK"):
        self.status_code, self.reason = status, reason
        self.text = text if text is not None else ("" if body is None else json.dumps(body))

    def json(self):
        return json.loads(self.text)


class Net:
    """Answers requests from a script: {"METHOD path": answer, or a list used one by one, or a function of the request}."""

    def __init__(self, monkeypatch, module):
        self.script, self.asked = {}, []
        monkeypatch.setattr(module.requests, "post", lambda url, **kw: self.answer("POST", url, kw))
        monkeypatch.setattr(module.requests, "get", lambda url, **kw: self.answer("GET", url, kw))
        monkeypatch.setattr(module.requests, "request", lambda method, url, **kw: self.answer(method, url, kw))

    def answer(self, method, url, kw):
        path = urllib.parse.urlsplit(url).path
        self.asked.append((method, path, kw))
        found = next(a for key, a in self.script.items() if key.split(" ")[0] == method and path.endswith(key.split(" ")[1]))
        if isinstance(found, list):
            found = found.pop(0) if len(found) > 1 else found[0]
        if callable(found):
            found = found(kw)
        if isinstance(found, Exception):
            raise found
        return found

    def last(self, method, end):
        return next(kw for m, path, kw in reversed(self.asked) if m == method and path.endswith(end))


@pytest.fixture(params=["twitch", "kick"])
def account(request, monkeypatch, tmp_path):
    """A signed-in account of each kind, its server, and its kind of error."""
    if request.param == "twitch":
        net, one, error = Net(monkeypatch, twitch_api), twitch_api.Twitch("cid", str(tmp_path / "t.bin")), twitch_api.TwitchError
        net.script = {"GET /users": Answer(200, {"data": [{"id": "9", "login": "me"}]})}
    else:
        net = Net(monkeypatch, kick_api)
        one, error = kick_api.Kick("cid", "secret", str(tmp_path / "k.bin"), "http://localhost:4466/kick/callback"), kick_api.KickError
        net.script = {"GET /channels": Answer(200, {"data": [{"broadcaster_user_id": 9}]})}
    one.tokens, one.user = {"access_token": "old", "refresh_token": "once"}, {"id": "1", "login": "me"}
    one.save()
    return one, net, error


SEND = {"twitch_api": "POST /chat/messages", "kick_api": "POST /chat"}
SENT = {"twitch_api": Answer(200, {"data": [{"is_sent": True}]}), "kick_api": Answer(200, {"data": {"is_sent": True}})}


# ---- renewing a sign-in ------------------------------------------------------------------------------------------------
def test_an_expired_token_is_renewed_and_the_message_goes_out(account):
    one, net, _ = account
    module = type(one).__module__
    net.script[SEND[module]] = lambda kw: SENT[module] if kw["headers"]["Authorization"] == "Bearer new" else Answer(401, {"message": "expired"})
    net.script["POST /token"] = Answer(200, {"access_token": "new", "refresh_token": "next"})
    one.send("chan", "hello", "parent")
    assert one.tokens == {"access_token": "new", "refresh_token": "next"}
    assert net.last("POST", "/token")["data"]["refresh_token"] == "once"
    again = type(one)("cid", one.path) if module == "twitch_api" else type(one)("cid", "secret", one.path, "")
    assert again.tokens == one.tokens and again.user == one.user                      # kept for the next start


@pytest.mark.parametrize("status", [429, 500, 503])
def test_an_outage_while_renewing_does_not_sign_you_out(account, status):
    one, net, error = account
    net.script[SEND[type(one).__module__]] = Answer(401, {})
    net.script["POST /token"] = Answer(status, text="busy")
    with pytest.raises(error, match="right now"):
        one.send("chan", "hello")
    assert one.on() and one.tokens["refresh_token"] == "once"


@pytest.mark.parametrize("status", [400, 401])
def test_a_refused_renewal_signs_you_out_and_says_so(account, status, tmp_path):
    one, net, error = account
    net.script[SEND[type(one).__module__]] = Answer(401, {})
    net.script["POST /token"] = Answer(status, {"message": "Invalid refresh token"})
    with pytest.raises(error, match="signed CrossChat out"):
        one.send("chan", "hello")
    assert not one.on() and one.state()["state"] == "error" and "Connect" in one.state()["why"]
    assert not list(tmp_path.glob("*.bin"))
    with pytest.raises(error, match="not connected"):
        one.send("chan", "hello")


def test_two_messages_at_once_renew_the_token_once(account):
    """A refresh token may work only once: a second renewal with it would sign the streamer out."""
    one, net, _ = account
    module, both = type(one).__module__, threading.Barrier(2)
    one.broadcaster("chan")

    def send(kw):
        if kw["headers"]["Authorization"] == "Bearer new":
            return SENT[module]
        both.wait(5)                                                 # both find out at the same moment
        return Answer(401, {})

    def token(kw):
        time.sleep(0.1)
        return Answer(200, {"access_token": "new", "refresh_token": "next"}) if kw["data"]["refresh_token"] == "once" else Answer(400, {})
    net.script[SEND[module]], net.script["POST /token"] = send, token
    failed = []

    def one_message():
        try:
            one.send("chan", "hello")
        except Exception as error:
            failed.append(error)
    jobs = [threading.Thread(target=one_message) for _ in range(2)]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join(10)
    assert failed == [] and one.on()
    assert sum(path.endswith("/token") for _, path, _ in net.asked) == 1


# ---- sending and moderating ---------------------------------------------------------------------------------------------
def test_what_twitch_is_asked(monkeypatch, tmp_path):
    net, one = Net(monkeypatch, twitch_api), twitch_api.Twitch("cid", str(tmp_path / "t.bin"))
    one.tokens, one.user = {"access_token": "at"}, {"id": "1", "login": "me"}
    net.script = {"GET /users": Answer(200, {"data": [{"id": "9"}]}), "POST /chat/messages": SENT["twitch_api"],
                  "DELETE /moderation/chat": Answer(204), "POST /moderation/bans": Answer(200, {"data": []}), "DELETE /moderation/bans": Answer(204)}
    one.send("chan", "hi", "p1")
    assert net.last("POST", "/chat/messages")["json"] == {"broadcaster_id": "9", "sender_id": "1", "message": "hi", "reply_parent_message_id": "p1"}
    one.moderate("chan", "delete", message_id="m1")
    assert net.last("DELETE", "/moderation/chat")["params"] == {"broadcaster_id": "9", "moderator_id": "1", "message_id": "m1"}
    one.moderate("chan", "timeout", user_id="5", seconds=99999999, reason="r" * 600)
    data = net.last("POST", "/moderation/bans")["json"]["data"]
    assert data["duration"] == 1209600 and len(data["reason"]) == 500          # Twitch's own limits: two weeks, 500 characters
    one.moderate("chan", "ban", user_id="5")
    assert "duration" not in net.last("POST", "/moderation/bans")["json"]["data"]
    one.moderate("chan", "unban", user_id="5")
    assert net.last("DELETE", "/moderation/bans")["params"]["user_id"] == "5"
    with pytest.raises(twitch_api.TwitchError, match="unknown action"):
        one.moderate("chan", "explode")
    assert sum(path.endswith("/users") for _, path, _ in net.asked) == 1       # the channel is looked up once


def test_what_kick_is_asked(monkeypatch, tmp_path):
    net, one = Net(monkeypatch, kick_api), kick_api.Kick("cid", "", str(tmp_path / "k.bin"), "")
    one.tokens = {"access_token": "at"}
    net.script = {"GET /channels": Answer(200, {"data": [{"broadcaster_user_id": 9}]}), "POST /chat": SENT["kick_api"], "DELETE /chat/m%2F1": Answer(204),
                  "POST /moderation/bans": Answer(200, {}), "DELETE /moderation/bans": Answer(200, text=" ")}
    one.send("chan", "hi", "p1")
    assert net.last("POST", "/chat")["json"] == {"content": "hi", "type": "user", "broadcaster_user_id": 9, "reply_to_message_id": "p1"}
    one.moderate("chan", "delete", message_id="m/1")
    one.moderate("chan", "timeout", user_id="5", seconds=61, reason="r" * 200)
    body = net.last("POST", "/moderation/bans")["json"]
    assert body["duration"] == 2 and len(body["reason"]) == 100 and body["user_id"] == 5        # whole minutes, rounded up
    one.moderate("chan", "ban", user_id="5")
    assert set(net.last("POST", "/moderation/bans")["json"]) == {"broadcaster_user_id", "user_id"}
    one.moderate("chan", "unban", user_id="5")
    with pytest.raises(kick_api.KickError, match="unknown action"):
        one.moderate("chan", "explode")


def test_a_platform_that_says_no_is_quoted(account):
    one, net, error = account
    module = type(one).__module__
    net.script[SEND[module]] = Answer(403, {"message": "You are banned from this channel."})
    with pytest.raises(error, match="You are banned"):
        one.send("chan", "hi")
    net.script[SEND[module]] = Answer(500, text="<html>", reason="Internal Server Error")
    with pytest.raises(error, match="Internal Server Error|HTTP 500"):
        one.send("chan", "hi")
    net.script[SEND[module]] = Answer(200, {"data": [{"is_sent": False, "drop_reason": {"message": "Slow mode"}}]} if module == "twitch_api"
                                      else {"data": {"is_sent": False}})
    with pytest.raises(error, match="Slow mode|did not post"):
        one.send("chan", "hi")
    one.broadcasters.clear()
    net.script = {"GET /users": Answer(200, {"data": []}), "GET /channels": Answer(200, {"data": []})}
    with pytest.raises(error, match="no (Twitch|Kick) channel called chan"):
        one.send("chan", "hi")


# ---- signing in ----------------------------------------------------------------------------------------------------------
def test_signing_in_to_twitch(monkeypatch, tmp_path):
    net, one = Net(monkeypatch, twitch_api), twitch_api.Twitch("cid", str(tmp_path / "t.bin"))
    with pytest.raises(twitch_api.TwitchError, match="No sign-in"):
        one.poll()
    net.script = {"POST /device": Answer(500), "GET /users": Answer(200, {"data": [{"id": "1", "login": "me", "email": "secret"}]})}
    with pytest.raises(twitch_api.TwitchError, match="refused"):
        one.start()
    net.script["POST /device"] = Answer(200, {"device_code": "dc", "user_code": "ABCD", "verification_uri": "https://evil.example/", "interval": 0})
    assert one.start()["verification_uri"] == "https://www.twitch.tv/activate"         # never anywhere but Twitch
    assert one.state() == {"state": "pending", "user_code": "ABCD", "verification_uri": "https://www.twitch.tv/activate"}
    net.script["POST /token"] = [Answer(400, {"message": "authorization_pending"}), Answer(200, {"access_token": "at", "refresh_token": "rt"})]
    assert one.poll() is False and one.poll() is True
    assert one.state() == {"state": "on", "login": "me"} and one.user == {"id": "1", "login": "me"}
    one.start()
    net.script["POST /token"] = Answer(400, {"message": "invalid device code"})
    with pytest.raises(twitch_api.TwitchError, match="invalid device code"):
        one.poll()
    one.start()
    one.pending["expires"] = 0
    with pytest.raises(twitch_api.TwitchError, match="ran out"):
        one.poll()
    assert one.pending is None


def test_signing_in_to_kick(monkeypatch, tmp_path):
    net, one = Net(monkeypatch, kick_api), kick_api.Kick("cid", "secret", str(tmp_path / "k.bin"), "http://localhost:4466/kick/callback")
    asked = urllib.parse.parse_qs(urllib.parse.urlsplit(one.start()).query)
    assert asked["code_challenge_method"] == ["S256"] and one.state()["state"] == "pending"
    with pytest.raises(kick_api.KickError, match="doesn't match"):
        one.finish("code", "another state")
    net.script = {"POST /token": Answer(400, {"error_description": "bad code"}), "GET /users": Answer(200, {"data": [{"user_id": 1, "name": "me"}]})}
    with pytest.raises(kick_api.KickError, match="bad code"):
        one.finish("code", asked["state"][0])
    assert one.state()["state"] == "error"
    state = urllib.parse.parse_qs(urllib.parse.urlsplit(one.start()).query)["state"][0]
    net.script["POST /token"] = Answer(200, {"access_token": "at", "refresh_token": "rt"})
    one.finish("code", state)
    form = net.last("POST", "/token")["data"]
    assert form["client_secret"] == "secret" and form["code_verifier"] and one.state() == {"state": "on", "login": "me"}
    with pytest.raises(kick_api.KickError):
        one.finish("code", state)                                      # an answer works once


def test_signing_out(account):
    one, net, _ = account
    net.script["POST /revoke"] = requests.ConnectionError("no network")
    assert one.forget() is False and not one.on() and one.state()["state"] == "off"      # gone here even so
    assert one.forget() is True                                                          # (nothing left to revoke)


def test_no_app_no_account(tmp_path):
    assert twitch_api.Twitch("", str(tmp_path / "t")).state()["state"] == "off"
    assert "Kick app" in kick_api.Kick("", "", str(tmp_path / "k"), "").state()["why"]


# ---- Rumble ---------------------------------------------------------------------------------------------------------------
def test_rumbles_answer_and_its_refusals(monkeypatch, tmp_path):
    net, one = Net(monkeypatch, rumble_api), rumble_api.Rumble(str(tmp_path / "r.bin"))
    address = "https://rumble.com/-livestream-api/get-data?key=abc-secret"
    for bad in ("http://rumble.com/-livestream-api/get-data?key=abc-secret", "https://evil.example/?key=abc-secret", ""):
        with pytest.raises(rumble_api.RumbleError):
            one.set(bad)
    net.script = {"GET /get-data": Answer(200, {"livestreams": []})}
    one.set(address)
    assert one.on() and "abc-secret" not in json.dumps(one.state())
    for wrong in (Answer(500), Answer(403), Answer(200, []), Answer(200, text="<html>"), requests.ConnectionError("https://rumble.com/?key=abc-secret")):
        net.script = {"GET /get-data": wrong}
        with pytest.raises(rumble_api.RumbleError) as told:
            one.fetch()
        assert "abc-secret" not in str(told.value)                            # the key stays out of what is shown and logged
    net.script = {"GET /get-data": Answer(200, {"livestreams": []})}
    assert one.fetch() == {"livestreams": []}
    one.forget()
    with pytest.raises(rumble_api.RumbleError, match="not connected"):
        one.fetch()
    assert not one.on() and not (tmp_path / "r.bin").exists()

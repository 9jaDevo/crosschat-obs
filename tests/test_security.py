# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""What a hostile theme, website, viewer or device on the network can't do (the December 2026 security review)."""
import asyncio
import json
import logging
import os
import time

import chatlog
import discord_relay
import hub
import pytest
from test_companion import drain, http, pair, post, run, same_origin, serving

DOING = ("/x/go?mode=live", "/stream?go=end", "/leave", "/show", "/feature?clear=1", "/x/feed?lines=[]", "/tiktok/feed", "/x/state")


@pytest.mark.parametrize("purpose", ["image", "style", "font", "script", "iframe", "video", "manifest", "object"])
def test_a_themes_css_cannot_operate_crosschat(home, monkeypatch, purpose):
    """url(/x/go?mode=live) in a shared theme is asked for by the hub's own page: only its purpose gives it away."""
    home()
    did = []

    async def x_go(mode):
        did.append(mode)
        return "ok"
    monkeypatch.setattr(hub, "x_go", x_go)

    async def test(port):
        mine = {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": purpose}
        for path in (*DOING, "/", "/studio", "/logs", "/events", "/settings"):
            assert (await http(port, "GET", path, mine))[0] == 403, path
        assert did == []
        assert (await http(port, "GET", "/web/feed.js", mine))[0] == 200 and (await http(port, "GET", "/overlay/chat", mine))[0] == 200
        for allowed in ({}, {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "empty"}, {"Sec-Fetch-Site": "none", "Sec-Fetch-Dest": "document"}):
            assert (await http(port, "GET", "/x/go?mode=dry", allowed))[0] == 200      # a program, the page's code, the address typed by hand
        assert did == ["dry"] * 3
    run(serving(test))


def test_a_link_cannot_operate_crosschat_but_opens_its_pages(home):
    home()

    async def test(port):
        link = {"Sec-Fetch-Site": "same-origin", "Sec-Fetch-Dest": "document"}
        for path in DOING:
            assert (await http(port, "GET", path, link))[0] == 403, path
        for path in ("/", "/studio", "/version"):
            assert (await http(port, "GET", path, link))[0] == 200, path
    run(serving(test))


def test_only_an_extension_allowed_to_reach_this_pc_operates_crosschat(home):
    """What Chrome 159 says about a request of an extension with "host_permissions" for 127.0.0.1, and of one without."""
    home()

    async def test(port):
        allowed, foreign = {"Sec-Fetch-Site": "none"}, {"Sec-Fetch-Site": "cross-site"}
        for path in ("/targets", "/x/state"):
            assert (await http(port, "GET", path, {**allowed, "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty"}))[0] == 200
            assert (await http(port, "GET", path, {**allowed, "Origin": "chrome-extension://abc"}))[0] == 200     # (older browsers name it)
            for extra in ({"Origin": "chrome-extension://abc"}, {}):                                               # (no-cors: no Origin)
                assert (await http(port, "GET", path, {**foreign, **extra, "Sec-Fetch-Dest": "empty"}))[0] == 403
    run(serving(test))


def test_a_deleted_message_stays_off_the_stream(home):
    home()
    hub.publish("twitch", "ann", "regrettable", mid="tw-1")
    hub.publish("twitch", "Troll", "one", mid="tw-2")
    hub.publish("youtube", "troll", "someone else", mid="yt-1")
    assert hub.feature("tw-1")
    watcher = asyncio.Queue()
    hub.clients.add(watcher)
    hub.send({"type": "delete", "id": "tw-1"})
    hub.send({"type": "purge", "p": "twitch", "name": "troll"})
    assert hub.state["featured"] is None and {"type": "feature", "msg": None} in drain(watcher)
    assert [m["id"] for m in hub.messages if m.get("gone")] == ["tw-1", "tw-2"]
    assert not hub.feature("tw-1") and hub.feature("yt-1")
    feed = hub.PublicFeed()
    for m in hub.messages:
        feed.put_nowait(m)
    assert [m["id"] for m in drain(feed)] == ["yt-1"]

    async def test(port):
        assert json.loads((await post(port, "/tts/say", {"id": "tw-1"}))[2])["ok"] is False
    run(serving(test))


def test_filters_hold_for_super_chats_and_other_events_too(home):
    home()
    hub.FILTERS = hub.clean_filters({"words": ["slur"], "users": ["@Troll"]})
    hub.publish("youtube", "someone", "a slur here", mid="a", kind="event", alert="superchat", system="Super Chat $5.00")
    hub.publish("twitch", "troll", "", mid="b", kind="event", alert="sub", system="troll subscribed")
    hub.publish("twitch", "slur", "", mid="c", kind="event", alert="sub", system="slur subscribed")
    hub.publish("twitch", "nightbot", "!hello", mid="d", kind="event", alert="cheer", system="nightbot cheered")   # (commands and bots: chat only)
    assert [m.get("hidden") for m in list(hub.messages)[-4:]] == ["word", "user", "word", None]
    assert not hub.feature("a")
    hub.FILTERS = hub.clean_filters({"words": ["hello"]})
    hub.hide_earlier()                                              # a new filter reaches events already shown
    assert hub.messages[-1]["hidden"] == "word"


def test_a_removed_device_is_cut_off_at_once(home):
    home()

    async def test(port):
        cookie, other = await pair(port), await pair(port)
        lines = []
        for mine in (cookie, other):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(("GET /events HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\n\r\n" % (port, mine["Cookie"])).encode())
            await reader.readuntil(b"executor")
            lines.append((reader, writer))
        first = hub.DEV.listing()[0]["id"]
        hub.DEV.revoke(first)
        hub.hang_up(device=first)
        hub.publish("twitch", "ann", "said after the removal")
        assert b"after the removal" not in await asyncio.wait_for(lines[0][0].read(), 5)     # (ends: the hub hung up)
        await asyncio.wait_for(lines[1][0].readuntil(b"after the removal"), 5)               # the other one reads on
        hub.hang_up(address="127.0.0.1")                             # the companion closes: a network switched to Public, say
        await asyncio.wait_for(lines[1][0].read(), 5)
        for _, writer in lines:
            writer.close()
    run(serving(test, remote=True))
    assert not hub.companion_lines and not hub.remote_open


def test_one_device_cannot_take_every_place_on_the_companion(home, monkeypatch):
    home()
    monkeypatch.setattr(hub, "REMOTE_HEAD_SECONDS", 1)

    async def test(port):
        silent = [await asyncio.open_connection("127.0.0.1", port) for _ in range(hub.REMOTE_EACH)]
        await asyncio.sleep(0.2)
        try:
            turned_away = (await http(port, "GET", "/pair"))[0] == 0
        except ConnectionError:                                      # (how Windows puts it)
            turned_away = True
        assert turned_away                                           # this address has its share
        await asyncio.sleep(1.2)
        assert (await http(port, "GET", "/pair"))[0] == 200          # and silence doesn't keep a place for long
        for _, writer in silent:
            writer.close()
    assert hub.REMOTE_EACH < hub.REMOTE_CONNECTIONS / 2
    run(serving(test, remote=True))


def test_a_paired_device_never_sees_a_sign_in_under_way(home):
    home()
    feed = hub.CompanionFeed()
    feed.put_nowait({"type": "twitch_auth", "state": "pending", "code": "ABCD", "url": "https://www.twitch.tv/activate"})
    feed.put_nowait({"type": "kick_auth", "state": "pending", "url": "https://id.kick.com/oauth/authorize?state=secret"})
    feed.put_nowait({"type": "kick_auth", "state": "on", "login": "me"})
    assert drain(feed) == [{"type": "twitch_auth", "state": "pending"}, {"type": "kick_auth", "state": "pending"},
                           {"type": "kick_auth", "state": "on", "login": "me"}]


def test_visiting_an_address_uses_up_no_pairing_try(home):
    home()

    async def test(port):
        hub.DEV.start_pairing()
        for _ in range(6):
            assert (await http(port, "GET", "/pair?code=000000"))[0] == 200
        assert hub.DEV.pairing_open() and hub.DEV.code["tries"] == 0
    run(serving(test, remote=True))


def test_nonsense_gets_a_short_answer_and_one_line_in_the_log(home, caplog):
    home()

    async def test(port):
        with caplog.at_level(logging.INFO):
            assert (await http(port, "GET", "//["))[0] == 400
            deep = b"[" * 100000
            assert (await http(port, "POST", "/pair", same_origin(port), deep))[0] == 400
            hub.DEV.start_pairing()
            assert (await post(port, "/pair", {"code": "\u00e9"}))[0] == 200
    run(serving(test, remote=True))
    assert "Traceback" not in caplog.text and not any(r.exc_info for r in caplog.records)


def test_other_websites_cannot_read_the_hubs_files(home):
    home()

    async def test(port):
        assert "Access-Control-Allow-Origin" not in (await http(port, "GET", "/web/feed.js", {"Origin": "https://evil.example"}))[1]
    run(serving(test))


@pytest.mark.parametrize("before", range(0, 420, 7))
def test_a_link_in_discord_is_never_cut_open(before):
    text = "a" * before + " https://evil.example/" + "b" * 300 + " _more_ *text*"
    line = discord_relay.line({"p": "twitch", "kind": "chat", "name": "x", "text": text}, {"twitch": "Twitch"})
    assert len(line) <= discord_relay.LINE_MOST and line.count("`") % 2 == 0
    outside = "".join(line.split("`")[::2])
    assert "://" not in outside


def test_a_spreadsheet_split_at_semicolons_runs_nothing_either():
    for text in ("hi;=1+cmd|A1!A0;", "hi; +1", "hi\t@x", 'hi;"=1', "=1", "a;b;-2"):
        for piece in chatlog.cell(text).replace("\t", ";").split(";"):
            assert piece.strip(' "')[:1] not in ("=", "+", "-", "@"), (text, piece)
    assert chatlog.cell("5 - 3 = 2; fine") == "5 - 3 = 2; fine"


def test_old_history_goes_even_when_no_new_stream_is_kept(home, tmp_path):
    folder = home({"logs": {"enabled": False, "keep_days": 90}})
    (folder / "logs").mkdir()
    old, new = folder / "logs" / "2026-01-01_0000.jsonl", folder / "logs" / "2026-12-01_0000.jsonl"
    old.write_text("{}\n")
    new.write_text("{}\n")
    os.utime(old, (time.time() - 91 * 86400,) * 2)
    hub.companion_setup()
    assert not old.exists() and new.exists()


def test_secret_addresses_stay_out_of_the_log(home):
    folder = home()
    handlers = list(logging.getLogger().handlers)
    try:
        hub.start_log()
        logging.getLogger("urllib3.connectionpool").warning("Failed to parse headers (url=%s)", "https://rumble.com/?key=SECRET")
        logging.getLogger("crosschat").info("a line of its own")
    finally:
        for handler in set(logging.getLogger().handlers) - set(handlers):
            handler.close()
            logging.getLogger().removeHandler(handler)
    text = (folder / "crosschat.log").read_text(encoding="utf-8")
    assert "a line of its own" in text and "SECRET" not in text


def test_a_cheer_deleted_on_twitch_goes_as_a_chat_line_and_as_an_alert(home, monkeypatch):
    home()
    lines = ["@badges=;bits=100;display-name=Ann;id=c1 :ann!ann@ann.tmi.twitch.tv PRIVMSG #chan :Cheer100 regrettable",
             "@target-msg-id=c1 :tmi.twitch.tv CLEARMSG #chan :Cheer100 regrettable"]

    class Writer:
        def write(self, data): pass
        async def drain(self): pass
        def close(self): pass

    async def connection(*_, **__):
        reader = asyncio.StreamReader()
        reader.feed_data(("\r\n".join(lines) + "\r\n").encode())
        return reader, Writer()
    monkeypatch.setattr(hub.asyncio, "open_connection", connection)

    async def test():
        reading = asyncio.create_task(hub.twitch("chan"))
        for _ in range(200):
            await asyncio.sleep(0.01)
            if any(m.get("gone") for m in hub.messages):
                break
        reading.cancel()
    run(test())
    assert {m["id"]: m.get("gone") for m in hub.messages if m["p"] == "twitch"} == {"tw-c1": True, "tw-cheer-c1": True}


def test_the_words_filter_reads_a_tiktok_gifts_name_but_no_platform_sentence(home):
    home()
    hub.FILTERS = hub.clean_filters({"words": ["rose", "sub", "gifted"]})
    hub.tiktok_event("gift", "ann", {"gift": "Rose", "count": 3}, "tt-1")
    hub.publish("twitch", "bob", "", mid="tw-1", kind="event", alert="gift", amount="a sub", system="bob gifted a sub")
    assert [m.get("hidden") for m in list(hub.messages)[-2:]] == ["word", None]


def test_a_paired_device_with_several_addresses_has_one_share(home, monkeypatch):
    home()
    monkeypatch.setattr(hub, "REMOTE_EACH", 3)
    monkeypatch.setattr(hub, "remote_open", type(hub.remote_open)())

    async def test(port):
        cookie, other = await pair(port), await pair(port)
        lines = []

        async def feed(mine):                                        # as if each came from an address of its own
            hub.remote_open.clear()
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(("GET /events HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: %s\r\n\r\n" % (port, mine["Cookie"])).encode())
            lines.append(writer)
            try:
                return b"200 OK" in await asyncio.wait_for(reader.readline(), 5)
            except ConnectionError:
                return False
        try:
            assert [await feed(cookie) for _ in range(4)] == [True, True, True, False]
            assert await feed(other)                                 # the others still get theirs
        finally:
            for writer in lines:
                writer.close()
    run(serving(test, remote=True))


def test_your_overlay_pages_cannot_read_which_kick_account_is_connected(home):
    home()

    async def test(port):
        elsewhere = {"Host": "127.0.0.1:%d" % port, "Sec-Fetch-Site": "cross-site", "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate"}
        assert (await http(port, "GET", "/kick/done", elsewhere))[0] == 200                    # on the way back from Kick
        assert (await http(port, "GET", "/kick/done", {"Host": "localhost:%d" % port}))[0] == 403
        assert (await http(port, "GET", "/kick/callback", {**elsewhere, "Host": "localhost:%d" % port}))[0] == 303
    run(serving(test))


def test_old_history_goes_every_day_while_crosschat_stays_open(home, monkeypatch):
    home()
    went = []
    monkeypatch.setattr(hub, "HISTORY_EVERY", 0.01)
    monkeypatch.setattr(hub.LOG, "prune", lambda: went.append(1))

    async def test():
        watching = asyncio.create_task(hub.history_watch())
        await asyncio.sleep(0.3)
        watching.cancel()
    run(test())
    assert len(went) > 1

# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""The chat connections from end to end, each against a stand-in for its platform on this PC: Twitch's chat server,
YouTube's pages and Kick's chat feed; the viewer counts; and what happens when a stream starts and stops."""
import asyncio
import json
import time

import hub
import pytest
import requests
from test_accounts import Answer
from test_companion import drain, run
from websockets.asyncio.server import serve as websocket_server

real_sleep, real_open = asyncio.sleep, asyncio.open_connection
VIDEO = "abcdefghijk"


@pytest.fixture
def live(home, monkeypatch):
    """A hub with a stream on, its waits cut short, and a queue holding everything it sends to the pages."""
    async def sleep(seconds):
        await real_sleep(0.001)

    def setup(config=None):
        home(config or {})
        hub.seen.clear()
        hub.skipped_already.clear()
        monkeypatch.setattr(hub, "streaming", asyncio.Event())
        monkeypatch.setattr(hub.asyncio, "sleep", sleep)
        hub.streaming.set()
        hub.state["since"] = time.time()
        queue = asyncio.Queue()
        hub.clients.add(queue)
        return queue
    yield setup
    hub.clients.clear()


async def until(true, job, seconds=5):
    """Run a job that never ends until `true()` holds."""
    task, deadline = asyncio.create_task(job), time.monotonic() + seconds
    try:
        while not true():
            assert time.monotonic() < deadline and not task.done(), "it never happened"
            await real_sleep(0.005)
    finally:
        while not task.done():      # more than once: up to Python 3.11, wait_for loses a cancel that comes as its job ends
            task.cancel()
            await asyncio.wait({task}, timeout=0.05)


# ---- Twitch ------------------------------------------------------------------------------------------------------------
TWITCH_LINES = [
    ":tmi.twitch.tv 001 justinfan1 :Welcome, GLHF!",
    "@room-id=777;slow=0 :tmi.twitch.tv ROOMSTATE #chan",
    "PING :tmi.twitch.tv",
    "@badges=moderator/1,subscriber/12;color=#FF0000;display-name=Ann;emotes=25:0-4;id=m1;user-id=5;first-msg=1 "
    ":ann!ann@ann.tmi.twitch.tv PRIVMSG #chan :Kappa hello: there",
    "@display-name=Bo;emotes=25:8-12;id=m2;user-id=6 :bo!bo@bo.tmi.twitch.tv PRIVMSG #chan :\x01ACTION waves\x01",
    "@bits=100;display-name=Cy;id=m3;user-id=7 :cy!cy@cy.tmi.twitch.tv PRIVMSG #chan :cheer100 nice",
    "@display-name=Di;id=m4;msg-id=resub;msg-param-cumulative-months=7;system-msg=Di\\ssubscribed\\sfor\\s7\\smonths "
    ":tmi.twitch.tv USERNOTICE #chan :still here",
    "@display-name=Ed;id=m5;msg-id=announcement;system-msg= :tmi.twitch.tv USERNOTICE #chan :read this",
    "PRIVMSG",                                                                  # (nonsense must not end the connection)
    "@login=ann;target-msg-id=m1 :tmi.twitch.tv CLEARMSG #chan :Kappa hello",
    "@ban-duration=600;target-user-id=6 :tmi.twitch.tv CLEARCHAT #chan :Bo",
    ":tmi.twitch.tv CLEARCHAT #chan",                                           # (the whole chat cleared: names nobody)
    ":tmi.twitch.tv RECONNECT",
]


def test_twitch_chat_from_the_first_line_to_a_reconnect(live, monkeypatch):
    async def go():
        queue, heard, rooms, asked = live({"twitch": "chan"}), [], [], []

        async def server(reader, writer):
            heard.append([(await reader.readline()).decode().strip() for _ in range(3)])
            if len(heard) == 1:
                writer.write(("\r\n".join(TWITCH_LINES) + "\r\n").encode())
                heard.append((await reader.readline()).decode().strip())
            await reader.read()                                                 # (until CrossChat hangs up)
            writer.close()

        async def emotes(room):
            rooms.append(room)
        monkeypatch.setattr(hub, "load_emotes", emotes)
        hub.state.pop("twitch_room", None)
        listening = await hub.listener.start_server(server, "127.0.0.1", 0)

        def to_twitch(host, port, ssl=None):
            asked.append((host, port, ssl))
            return real_open("127.0.0.1", listening.sockets[0].getsockname()[1])
        monkeypatch.setattr(hub.asyncio, "open_connection", to_twitch)
        await until(lambda: len(heard) >= 3, hub.twitch("chan"))                # it came back after RECONNECT
        listening.close()
        return drain(queue), heard, rooms, asked
    events, heard, rooms, asked = run(go())
    assert set(asked) == {("irc.chat.twitch.tv", 6697, True)}                   # always encrypted
    assert heard[0][0] == "CAP REQ :twitch.tv/tags twitch.tv/commands"
    assert heard[0][1].startswith("NICK justinfan") and heard[0][2] == "JOIN #chan"
    assert heard[1] == "PONG :tmi.twitch.tv" and rooms == ["777"]
    said = {e["id"]: e for e in events if e["type"] == "msg"}
    ann = said["tw-m1"]
    assert (ann["name"], ann["text"], ann["color"], ann["badges"], ann["emotes"]) == (
        "Ann", "Kappa hello: there", "#FF0000", ["moderator", "subscriber"], "25:0-4")
    assert (ann["mid"], ann["uid"], ann["first"]) == ("m1", "5", "ever")
    assert said["tw-m2"]["text"] == "waves" and "emotes" not in said["tw-m2"]   # (/me: the emote places no longer fit)
    assert said["tw-m3"]["kind"] == "chat"
    assert (said["tw-cheer-m3"]["alert"], said["tw-cheer-m3"]["amount"]) == ("cheer", "100 bits")
    assert (said["tw-m4"]["alert"], said["tw-m4"]["amount"], said["tw-m4"]["text"], said["tw-m4"]["system"]) == (
        "resub", "7", "still here", "Di subscribed for 7 months")
    assert said["tw-m5"]["text"] == "read this"
    assert [e["id"] for e in events if e["type"] == "delete"] == ["tw-m1", "tw-cheer-m1"]
    assert [(e["p"], e["name"]) for e in events if e["type"] == "purge"] == [("twitch", "bo")]


def test_twitch_hanging_up_or_a_line_too_long_only_starts_over(live, monkeypatch):
    async def go():
        live({"twitch": "chan"})
        calls = []

        async def server(reader, writer):
            calls.append(1)
            if len(calls) == 2:
                writer.write(b"x" * 200_000 + b"\r\n")
            writer.close()
        listening = await hub.listener.start_server(server, "127.0.0.1", 0)
        monkeypatch.setattr(hub.asyncio, "open_connection", lambda *a, **k: real_open("127.0.0.1", listening.sockets[0].getsockname()[1]))
        await until(lambda: len(calls) >= 4, hub.twitch("chan"))
        listening.close()
    run(go())


def test_a_connection_lost_in_the_middle_of_a_line_is_noticed_at_once():
    async def go():
        reader = hub.told_when_lost(asyncio.StreamReader())
        line = asyncio.create_task(reader.readline())
        await real_sleep(0)
        reader.feed_data(b"half a li")                                          # both before readline gets its turn
        reader.set_exception(ConnectionResetError("gone"))
        await asyncio.wait({line}, timeout=0.2)
        assert line.done(), "it waits for the rest of the line"
        with pytest.raises(ConnectionResetError):
            await reader.readline()
        return line.result()
    assert run(go()) == b"half a li"


# ---- YouTube -----------------------------------------------------------------------------------------------------------
def watch_page(video=VIDEO, live='"isLive":true'):
    return '<script>var x = {"videoDetails":{"videoId":"%s"},%s}</script>' % (video, live)


def chat_page(menu=True, chat=True):
    items = [{"title": "Top chat", "continuation": {"reloadContinuationData": {"continuation": "top"}}}]
    if menu:
        items.append({"title": "Live chat", "continuation": {"reloadContinuationData": {"continuation": "every"}}})
    data = {"contents": {"liveChatRenderer": {
        "continuations": [{"invalidationContinuationData": {"continuation": "shown"}}],
        "header": {"liveChatHeaderRenderer": {"viewSelector": {"sortFilterSubMenuRenderer": {"subMenuItems": items}}}}}} if chat else {}}
    return ('<script>{"INNERTUBE_API_KEY":"KEY","INNERTUBE_CLIENT_VERSION":"2.1"}</script><script>window["ytInitialData"] = %s;</script>'
            % json.dumps(data))


def poll_answer(token, *actions, wait=2000):
    return Answer(200, {"continuationContents": {"liveChatContinuation": {
        "continuations": [{"timedContinuationData": {"continuation": token, "timeoutMs": wait}}], "actions": list(actions)}}})


def line(mid, name, text, when, kind="liveChatTextMessageRenderer", **more):
    return {"addChatItemAction": {"item": {kind: {"id": mid, "authorName": {"simpleText": name}, "message": {"runs": [{"text": text}]},
                                                  "timestampUsec": str(int(when * 1e6)), "authorExternalChannelId": "UC" + name, **more}}}}


class YouTube:
    """youtube.com, as far as CrossChat asks it."""

    def __init__(self, monkeypatch, pages, polls):
        self.pages, self.polls, self.asked = pages, polls, []
        monkeypatch.setattr(hub.web, "get", self.get)
        monkeypatch.setattr(hub.web, "post", self.post)

    def get(self, url, **kw):
        self.asked.append(url)
        found = self.pages["chat" if "live_chat" in url else "live"]
        page = found.pop(0) if len(found) > 1 else found[0]
        if isinstance(page, Exception):
            raise page
        return Answer(text=page)

    def post(self, url, json=None, **kw):
        self.asked.append(json["continuation"])
        found = self.polls.pop(0) if self.polls else Answer(200, {})
        if isinstance(found, Exception):
            raise found
        return found


def test_youtube_chat_from_finding_the_stream_to_its_end(live, monkeypatch):
    now = time.time()
    tube = YouTube(monkeypatch, {"live": [watch_page(live='"isLive":false'), requests.ConnectionError("no answer"), watch_page()],
                                 "chat": [chat_page(chat=False), chat_page()]},
                   [poll_answer("two", line("a", "Ann", "hello", now), line("old", "Bo", "from yesterday", now - 86400)),
                    requests.ConnectionError("a hiccup"),
                    poll_answer("three", line("a", "Ann", "hello", now),                       # (told twice: shown once)
                                line("s", "Cy", "well played", now, "liveChatPaidMessageRenderer", purchaseAmountText={"simpleText": "$5.00"}),
                                {"removeChatItemAction": {"targetItemId": "a"}}),
                    Answer(200, {})])

    async def go():
        queue = live({"youtube": "@someone"})
        await until(lambda: len([a for a in tube.asked if "live_chat" in a]) >= 3, hub.youtube("@someone"))
        return drain(queue)
    events = run(go())
    assert tube.asked[0] == "https://www.youtube.com/@someone/live"
    assert "https://www.youtube.com/live_chat?is_popout=1&v=" + VIDEO in tube.asked
    assert [a for a in tube.asked if not a.startswith("https")][:4] == ["every", "two", "two", "three"]     # every message, not "Top chat"
    said = [e for e in events if e["type"] == "msg" and e["p"] == "youtube"]
    assert [(e["id"], e["name"], e["text"]) for e in said] == [("yt-a", "Ann", "hello"), ("yt-s", "Cy", "well played")]
    assert (said[0]["mid"], said[0]["uid"]) == ("a", "UCAnn")
    assert (said[1]["alert"], said[1]["amount"], said[1]["system"]) == ("superchat", "$5.00", "Super Chat $5.00")
    assert [e["id"] for e in events if e["type"] == "delete"] == ["yt-a"]
    assert not [e for e in events if e["type"] == "msg" and "Top chat" in e["text"]]


def test_youtube_says_when_only_top_chat_can_be_had(live, monkeypatch):
    tube = YouTube(monkeypatch, {"live": [watch_page()], "chat": [chat_page(menu=False)]}, [])

    async def go():
        queue = live({"youtube": "UCabc"})
        await until(lambda: len([a for a in tube.asked if "live_chat" in a]) >= 3, hub.youtube("UCabc"))
        return drain(queue)
    events = run(go())
    assert tube.asked[0] == "https://www.youtube.com/channel/UCabc/live" and "shown" in tube.asked
    assert len([e for e in events if e["type"] == "msg" and "showing Top chat" in e["text"]]) == 1      # once a stream, not at each try


def test_youtube_stops_looking_when_the_stream_ends(live, monkeypatch):
    tube = YouTube(monkeypatch, {"live": [watch_page()], "chat": [chat_page(chat=False)]}, [])

    async def go():
        live({"youtube": "@someone"})

        def ended():
            if len(tube.asked) > 3:
                hub.streaming.clear()
            return hub.status.get("youtube") == "off"
        await until(ended, hub.youtube("@someone"))
    run(go())
    assert hub.state["youtube_chat"] is None


# ---- Kick --------------------------------------------------------------------------------------------------------------
def pusher(event, data=None):
    return json.dumps({"event": event, "data": json.dumps(data) if data is not None else "{}"})


KICK_EVENTS = [
    pusher("pusher_internal:subscription_succeeded"),
    pusher("pusher:ping"),
    "not json",
    pusher("App\\Events\\ChatMessageEvent", {"id": "k1", "content": "hi [emote:37226:KEKW] all", "sender": {
        "id": 5, "username": "Ann", "identity": {"color": "#00FF00", "badges": [{"type": "moderator"}]}}}),
    pusher("App\\Events\\MessageDeletedEvent", {"message": {"id": "k1"}}),
    pusher("App\\Events\\GiftedSubscriptionsEvent", {"gifter_username": "Bo", "gifted_usernames": ["a", "b"]}),
    pusher("App\\Events\\StreamHostEvent", {"host_username": "Cy", "number_viewers": 12}),
]


def test_kick_chat_from_the_channels_record_to_a_reconnect(live, monkeypatch):
    async def go():
        queue, heard, feeds = live({"kick": "chan"}), [], []

        async def server(ws):
            heard.append(json.loads(await ws.recv()))
            if len(heard) == 1:
                for said in KICK_EVENTS:
                    await ws.send(said)
                heard.append(json.loads(await ws.recv()))                       # the answer to the ping
                await real_sleep(0.1)
        records = [requests.ConnectionError("no answer"), Answer(200, {"id": 42, "chatroom": {"id": 99}})]

        def record(url, **kw):
            assert url == "https://kick.com/api/v2/channels/chan"
            found = records.pop(0)
            if isinstance(found, Exception):
                raise found
            return found
        async with websocket_server(server, "127.0.0.1", 0) as listening:
            def feed(channel):
                feeds.append(channel)
                return "ws://127.0.0.1:%d/" % listening.sockets[0].getsockname()[1]
            monkeypatch.setattr(hub, "kick_feed", feed)
            monkeypatch.setattr(hub.requests, "get", record)
            await until(lambda: len(heard) >= 3, hub.kick("chan", 0))
        return drain(queue), heard, feeds
    events, heard, feeds = run(go())
    assert heard[0] == heard[2] == {"event": "pusher:subscribe", "data": {"auth": "", "channel": "chatrooms.99.v2"}}
    assert heard[1] == {"event": "pusher:pong", "data": {}} and feeds[:2] == [42, 42]      # (the address is asked for again each time)
    said = [e for e in events if e["type"] == "msg"]
    ann = next(e for e in said if e["id"] == "kk-k1")
    assert (ann["name"], ann["text"], ann["color"], ann["badges"], ann["mid"], ann["uid"]) == (
        "Ann", "hi :KEKW: all", "#00FF00", ["moderator"], "k1", "5")
    assert [(e["name"], e["alert"], e["amount"]) for e in said if e["kind"] == "event"] == [("Bo", "gift", "2 subs"), ("Cy", "raid", "12")]
    assert [e["id"] for e in events if e["type"] == "delete"] == ["kk-k1"]


def test_a_quiet_kick_chat_is_asked_whether_it_is_still_there(live, monkeypatch):
    real_wait = asyncio.wait_for

    async def impatient(job, seconds):
        return await real_wait(job, 0.05 if seconds == 100 else seconds)

    async def go():
        live({"kick": "chan"})
        heard = []

        async def server(ws):
            async for said in ws:
                heard.append(json.loads(said)["event"])
        async with websocket_server(server, "127.0.0.1", 0) as listening:
            monkeypatch.setattr(hub, "kick_feed", lambda channel: "ws://127.0.0.1:%d/" % listening.sockets[0].getsockname()[1])
            monkeypatch.setattr(hub.requests, "get", lambda *a, **k: Answer(200, {"id": 42, "chatroom": {"id": 99}}))
            monkeypatch.setattr(hub.asyncio, "wait_for", impatient)
            await until(lambda: "pusher:ping" in heard, hub.kick("chan", 0))
    run(go())


# ---- viewer counts -----------------------------------------------------------------------------------------------------
def test_twitchs_viewer_count_and_its_fallback(monkeypatch):
    answers = {"post": Answer(200, {"data": {"user": {"stream": {"viewersCount": 12}}}}), "get": Answer(text="34\n")}
    monkeypatch.setattr(hub.requests, "post", lambda url, **kw: answers["post"])
    monkeypatch.setattr(hub.requests, "get", lambda url, **kw: answers["get"])
    assert hub.twitch_viewers("chan") == 12
    answers["post"] = Answer(200, {"data": {"user": {"stream": None}}})
    assert hub.twitch_viewers("chan") is None                                   # not live there
    answers["post"] = Answer(200, text="<html>")
    assert hub.twitch_viewers("chan") == 34                                     # decapi.me answers instead
    answers["get"] = Answer(text="chan is offline")
    assert hub.twitch_viewers("chan") is None


def test_youtubes_viewer_count(home, monkeypatch):
    home({})
    assert hub.youtube_viewers() is None                                        # no stream found yet: nothing is asked
    count = {"originalViewCount": "1234"}
    monkeypatch.setattr(hub.web, "post", lambda url, **kw: Answer(200, {"actions": [{"other": 1}, {
        "updateViewershipAction": {"viewCount": {"videoViewCountRenderer": count}}}]}))
    hub.state.update(youtube_video=VIDEO, youtube_chat={"key": "k", "version": "v", "token": "t"})
    assert hub.youtube_viewers() == 1234
    count.clear()
    count["viewCount"] = {"runs": [{"text": "2,345"}, {"text": " watching now"}]}
    assert hub.youtube_viewers() == 2345
    count["viewCount"] = {"simpleText": "Waiting"}
    assert hub.youtube_viewers() is None
    monkeypatch.setattr(hub.web, "post", lambda url, **kw: Answer(200, {}))
    assert hub.youtube_viewers() is None


def test_kicks_viewer_count(monkeypatch):
    for answer, count in ((Answer(200, {"livestream": {"viewer_count": 7}}), 7), (Answer(200, {"livestream": None}), None), (Answer(403), None)):
        monkeypatch.setattr(hub.requests, "get", lambda url, _answer=answer, **kw: _answer)
        assert hub.kick_viewers("chan") == count


def test_the_counts_are_added_up_and_sent(live, monkeypatch):
    async def go():
        queue = live({"twitch": "chan", "youtube": "@someone", "kick": "chan"})
        monkeypatch.setattr(hub, "twitch_viewers", lambda name: 10)
        monkeypatch.setattr(hub, "youtube_viewers", lambda: "a lot")            # (nonsense counts as unknown)
        monkeypatch.setattr(hub, "kick_viewers", lambda name: 5)
        await until(lambda: queue.qsize() > 0, hub.audience())
        return drain(queue)
    event = run(go())[0]
    assert event == {"type": "viewers", "counts": {"twitch": 10, "youtube": None, "kick": 5}, "total": 15}


# ---- a stream starts and stops ----------------------------------------------------------------------------------------------
class Posts:
    """Discord, as far as a starting stream goes."""

    def __init__(self):
        self.notices = []

    def live(self, text):
        self.notices.append(text)

    def chat(self, m):
        pass

    def state(self):
        return {"state": "on"}


def begin(live, monkeypatch, config, local=False):
    """What a stream starting sets going: (X's modes, pages opened, Discord's notices)."""
    async def go():
        queue = live({"twitch": "chan", **config})
        hub.streaming.clear()
        modes, opened, shown = [], [], []

        async def x_go(mode):
            modes.append(mode)

        async def show_window(*a, **k):
            shown.append(1)
        monkeypatch.setattr(hub, "x_go", x_go)
        monkeypatch.setattr(hub, "show_window", show_window)
        monkeypatch.setattr(hub, "ARGV", [])
        monkeypatch.setattr(hub, "DC", Posts())
        for chat in hub.PAGE_CHATS:
            async def note_it(_name=chat.name):
                opened.append(_name)
            monkeypatch.setattr(chat, "open", note_it)
        hub.CFG["open_window_on_stream_start"] = True
        await hub.stream_started(local=local)
        await hub.stream_started(local=local)                                   # (told twice: nothing happens twice)
        for _ in range(20):
            await real_sleep(0.005)
        hub.streaming.clear()
        return modes, opened, shown, hub.DC.notices, drain(queue)
    return run(go())


X_ON = {"x": {"enabled": True, "auto_go_live": True, "source": "OBS", "title": "Hi"}, "tiktok": "someone"}


def test_a_public_stream_goes_live_everywhere_once(live, monkeypatch):
    modes, opened, shown, notices, events = begin(live, monkeypatch, X_ON)
    assert modes == ["live"] and opened == ["tiktok"] and shown == [1] and len(notices) == 1
    assert "https://www.twitch.tv/chan" in notices[0]
    assert [e["type"] for e in events][:2] == ["clear", "status"]


def test_a_test_to_this_pc_only_tells_nobody(live, monkeypatch):
    modes, opened, shown, notices, _ = begin(live, monkeypatch, X_ON, local=True)
    assert modes == [] and opened == [] and notices == [] and shown == [1]


def test_a_stream_ending_ends_xs_and_closes_the_windows(live, monkeypatch):
    async def go():
        queue = live({"twitch": "chan", "x": {"enabled": True, "end_with_obs": True}})
        closed = []

        async def close_windows():
            closed.append(1)
        monkeypatch.setattr(hub, "close_windows", close_windows)
        hub.status["x"] = "on"
        hub.viewers.update(twitch=5, x=3)
        hub.state["x_end"] = False
        await hub.stream_stopped()
        await hub.stream_stopped()                                              # (again: nothing more)
        for _ in range(20):
            await real_sleep(0.005)
        return closed, drain(queue)
    closed, events = run(go())
    assert closed == [1] and hub.state["x_end"] is True
    assert hub.viewers == {"x": 3}                                              # X keeps its own count until it is over there
    assert [e["text"] for e in events if e["type"] == "msg"] == ["Stream ended."]


# ---- Rumble, asked every few seconds -----------------------------------------------------------------------------------------
class Rumble:
    def __init__(self, answers):
        self.answers, self.why = answers, ""

    def on(self):
        return True

    def state(self):
        return {"state": "error" if self.why else "on", "why": self.why}

    def fetch(self):
        found = self.answers.pop(0) if self.answers else {}
        if isinstance(found, str):
            self.why = found
            raise hub.RumbleError(found or "Rumble did not answer.")
        return found


def test_rumble_is_asked_again_after_an_outage_and_says_a_bad_address_once(live, monkeypatch):
    async def go():
        queue = live({})
        rumble = Rumble(["", {}, "That address no longer works.", "That address no longer works."])
        monkeypatch.setattr(hub, "RB", rumble)
        read = []
        monkeypatch.setattr(hub, "rumble_read", lambda data, told, last: read.append(data))
        await until(lambda: len(read) >= 2, hub.rumble_watch())
        return read, drain(queue)
    read, events = run(go())
    assert read[0] == {}
    assert len([e for e in events if e["type"] == "msg" and "no longer works" in e["text"]]) == 1
    assert [e["state"] for e in events if e["type"] == "rumble_auth"] == ["error"]


# ---- emotes ----------------------------------------------------------------------------------------------------------------------
def test_a_channels_emotes_reach_the_pages(live, monkeypatch):
    async def go():
        queue = live({"emotes": {"bttv": True, "ffz": False, "7tv": False}})
        asked = []

        def load(room, which):
            asked.append((room, which))
            return ({"catJAM": "https://cdn.betterttv.net/emote/a1/2x.webp"}, ["ffz: no answer"]) if room == "777" else ({}, [])
        monkeypatch.setattr(hub.emote_sources, "load", load)
        await hub.load_emotes("777")
        await hub.load_emotes("0")                                              # nothing found: the ones known stay
        hub.CFG["emotes"] = {}
        await hub.load_emotes("777")                                            # switched off: nobody is asked
        return asked, drain(queue)
    asked, events = run(go())
    assert asked == [("777", ["bttv"]), ("0", ["bttv"])]
    assert [e["emotes"] for e in events] == [{"catJAM": "https://cdn.betterttv.net/emote/a1/2x.webp"}]
    hub.EMOTES.clear()

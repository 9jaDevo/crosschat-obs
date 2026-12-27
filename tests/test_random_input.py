# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Random input (Hypothesis) for everything that reads what others wrote: the platforms' answers, chat lines, requests,
files and settings. Two kinds: made-up values, and real-looking answers with a part swapped for something else, the way
a platform changes its format. Nothing may crash, get out of its folder, or slip past what keeps it harmless."""
import asyncio
import copy
import io
import json
import os
import re

import discord_relay
import emotes
import hub
import pytest
import requests
import settings_ui
import updates
import viewers
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from test_accounts import Answer
from test_companion import run

settings.register_profile("crosschat", max_examples=int(os.environ.get("CROSSCHAT_EXAMPLES", 200)), deadline=None, derandomize=True,
                          suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow], database=None)
settings.load_profile("crosschat")

text = st.text(max_size=40)
junk = st.recursive(st.none() | st.booleans() | st.integers(-10 ** 20, 10 ** 20) | st.floats(allow_nan=False) | text,
                    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(text, inner, max_size=3), max_leaves=6)


def places(value, way=()):
    """The way to every part of a JSON value."""
    yield way
    for key in (value if isinstance(value, dict) else range(len(value)) if isinstance(value, list) else ()):
        yield from places(value[key], (*way, key))


@st.composite
def nearly(draw, value):
    """`value` with up to three of its parts swapped for something else, or gone."""
    value = copy.deepcopy(value)
    for _ in range(draw(st.integers(1, 3))):
        way = draw(st.sampled_from(sorted(places(value), key=repr)))
        if not way:
            continue
        inside = value
        for key in way[:-1]:
            inside = inside[key]
        if draw(st.booleans()):
            inside[way[-1]] = draw(junk)
        else:
            del inside[way[-1]]
    return value


@pytest.fixture
def quiet(home, monkeypatch):
    """A hub with nobody listening; what it publishes ends up in the list returned."""
    home({"twitch": "chan", "youtube": "@someone", "kick": "chan", "tiktok": "someone", "x": {"enabled": True}, "facebook": True, "instagram": True})
    for chat in hub.PAGE_CHATS:
        chat.told.clear()
    told = []
    monkeypatch.setattr(hub, "send", lambda event, only=None: told.append(event))
    monkeypatch.setattr(hub, "spawn", lambda job: job.close())
    return told


# ---- Twitch ------------------------------------------------------------------------------------------------------------
@given(text)
def test_twitchs_tags(raw):
    tags = hub.irc_tags(raw)
    assert all(isinstance(k, str) and isinstance(v, str) for k, v in tags.items())
    alert, amount = hub.twitch_notice(tags)
    assert isinstance(alert, str) and isinstance(amount, str)


# ---- YouTube -----------------------------------------------------------------------------------------------------------
def chat_item(kind, **more):
    return {"addChatItemAction": {"item": {kind: {
        "id": "a", "authorName": {"simpleText": "Ann"}, "message": {"runs": [
            {"text": "hi "}, {"emoji": {"emojiId": "x", "shortcuts": [":x:"], "isCustomEmoji": True}}]},
        "timestampUsec": "1700000000000000", "authorExternalChannelId": "UC1",
        "authorBadges": [{"liveChatAuthorBadgeRenderer": {"icon": {"iconType": "MODERATOR"}}}], **more}}}}


GOOD_LINE = chat_item("liveChatTextMessageRenderer")
GOOD_LINE["addChatItemAction"]["item"]["liveChatTextMessageRenderer"]["id"] = "good"
ACTIONS = [
    chat_item("liveChatTextMessageRenderer"),
    chat_item("liveChatPaidMessageRenderer", purchaseAmountText={"simpleText": "$5.00"}),
    chat_item("liveChatMembershipItemRenderer", headerPrimaryText={"runs": [{"text": "Member for 3 months"}]}),
    chat_item("liveChatSponsorshipsGiftPurchaseAnnouncementRenderer", header={"liveChatSponsorshipsHeaderRenderer": {
        "authorName": {"simpleText": "Bo"}, "primaryText": {"runs": [{"text": "Gifted 5 memberships"}]}}}),
    {"removeChatItemAction": {"targetItemId": "a"}}]


@given(nearly(ACTIONS))
def test_an_odd_youtube_line_never_costs_the_others(actions):
    """Whatever one line looks like, the line after it still shows and the chat goes on."""
    answer = {"continuationContents": {"liveChatContinuation": {
        "continuations": [{"timedContinuationData": {"continuation": "next", "timeoutMs": 2000}}],
        "actions": [*(actions if isinstance(actions, list) else [actions]), GOOD_LINE]}}}
    chat = {"key": "k", "version": "v", "token": "now"}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(hub.web, "post", lambda *a, **k: Answer(200, answer))
        events, wait = hub.yt_poll(chat)
    assert events[-1]["id"] == "yt-good" and chat["token"] == "next" and 1.5 <= wait <= 8
    for e in events:
        json.dumps(e)
        assert e["type"] == "delete" or (isinstance(e["name"], str) and isinstance(e["text"], str) and isinstance(e["usec"], int))


YOUTUBE_ANSWER = {"continuationContents": {"liveChatContinuation": {
    "continuations": [{"timedContinuationData": {"continuation": "next", "timeoutMs": 2000}}], "actions": ACTIONS}}}


@given(nearly(YOUTUBE_ANSWER) | junk)
def test_an_odd_youtube_answer_is_one_the_chat_can_go_on_from(answer):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(hub.web, "post", lambda *a, **k: Answer(200, answer))
        try:
            found = hub.yt_poll({"key": "k", "version": "v", "token": "now"})
        except (requests.RequestException, *hub.ODD):               # (what youtube() counts as a failed try)
            return
    assert found is None or (isinstance(found[0], list) and 1.5 <= found[1] <= 8)


PAGE = {"contents": {"liveChatRenderer": {"continuations": [{"invalidationContinuationData": {"continuation": "shown"}}], "header": {
    "liveChatHeaderRenderer": {"viewSelector": {"sortFilterSubMenuRenderer": {"subMenuItems": [
        {"title": "Live chat", "continuation": {"reloadContinuationData": {"continuation": "every"}}}]}}}}}}}


@given(nearly(PAGE) | junk)
def test_an_odd_youtube_chat_page(data):
    html = '"INNERTUBE_API_KEY":"KEY" "clientVersion":"2.1" ytInitialData = %s;' % json.dumps(data)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(hub.web, "get", lambda *a, **k: Answer(text=html))
        try:
            found = hub.yt_open("abcdefghijk")
        except hub.ODD:
            return
    assert found is None or found["key"] == "KEY"


@given(text, text)
def test_the_json_inside_a_page(html, marker):
    found = hub.page_json(html, marker or "x")
    assert found is None or isinstance(found, dict)


# ---- Kick ---------------------------------------------------------------------------------------------------------------
KICK = {"id": "k1", "content": "hi [emote:1:KEKW]", "sender": {"id": 5, "username": "Ann", "identity": {"color": "#fff", "badges": [{"type": "vip"}]}},
        "gifter_username": "Bo", "gifted_usernames": ["a"], "host_username": "Cy", "number_viewers": 3, "username": "Di", "months": 4}


@given(st.sampled_from(["GiftedSubscriptionsEvent", "StreamHostEvent", "SubscriptionEvent"]), nearly(KICK))
def test_kicks_alerts(kind, data):
    try:
        name, system, alert, amount = hub.kick_alert(kind, data)
    except hub.ODD:                                                         # (what kick() skips one event for)
        return
    assert alert in ("gift", "raid", "sub", "resub") and isinstance(system, str) and isinstance(amount, str)


# ---- Rumble -------------------------------------------------------------------------------------------------------------
RUMBLE = {
    "livestreams": [{"is_live": True, "id": "abc", "watching_now": 5, "chat": {
        "recent_messages": [{"username": "Ann", "text": "hi", "created_on": "2030-01-01T00:00:00+00:00", "badges": ["premium"]}],
        "recent_rants": [{"username": "Bo", "text": "wow", "amount_cents": 500, "created_on": "2030-01-01T00:00:00+00:00"}]}}],
    "subscribers": {"recent_subscribers": [{"username": "Cy", "subscribed_on": "2030-01-01T00:00:00+00:00"}]},
    "gifted_subs": {"num_gifted_subs": 7, "latest_gifted_sub": {"purchased_by": "Di", "total_gifts": 2}}}


@given(nearly(RUMBLE))
def test_an_odd_rumble_answer_never_stops_the_chat(quiet, data):
    if not isinstance(data, dict):
        return                                                                  # (rumble_api.py refuses those)
    quiet.clear()
    hub.streaming.clear()
    hub.rumble_read(data, hub.collections.deque(maxlen=50), {"gifts": 5})
    json.dumps(quiet)


# ---- the platforms' own pages, passed on by the extension ------------------------------------------------------------------
@given(st.sampled_from(["tiktok", "facebook", "instagram"]), nearly([{"id": "a1", "name": "Ann", "text": "hi", "kind": "gift", "gift": "Rose",
       "count": 3, "handle": "ann", "own": True}]) | junk, st.text(max_size=8))
def test_what_a_page_reports_never_stops_the_chat(quiet, name, lines, viewers_said):
    chat = next(c for c in hub.PAGE_CHATS if c.name == name)
    said = {"lines": json.dumps(lines), "viewers": viewers_said, "page": "@Someone"}
    chat.feed(lambda key: said.get(key, ""))
    json.dumps(quiet)


@given(nearly([{"id": "a1", "name": "Ann", "handle": "ann", "text": "hi"}]) | junk, st.text(max_size=8))
def test_what_xs_page_reports_never_stops_the_chat(quiet, lines, viewers_said):
    said = {"lines": json.dumps(lines), "viewers": viewers_said}
    hub.x_feed(lambda key: said.get(key, ""))
    json.dumps(quiet)


# ---- emotes: only pictures from the three services ---------------------------------------------------------------------------
SEVEN = {"emote_set": {"emotes": [{"name": "EZ", "data": {"host": {"url": "//cdn.7tv.app/emote/01ABC"}}}]}}
BTTV = {"channelEmotes": [{"id": "c", "code": "Mine"}], "sharedEmotes": [{"id": "s", "code": "Shared"}]}
FFZ = {"sets": {"3": {"emoticons": [{"name": "LilZ", "urls": {"1": "//cdn.frankerfacez.com/emote/1/1"}}]}}}


@given(st.sampled_from([("7tv", SEVEN), ("bttv", BTTV), ("ffz", FFZ)]).flatmap(lambda given: st.tuples(st.just(given[0]), nearly(given[1]) | junk)))
def test_an_odd_emote_list_never_costs_the_others(found):
    service, data = found
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(emotes.requests, "get", lambda url, **kw: Answer(200, data))
        kept, problems = emotes.load("777", [service])
    assert isinstance(problems, list)
    for name, url in kept.items():
        assert isinstance(name, str) and re.match(r"https://[\w.-]+\.(betterttv\.net|frankerfacez\.com|7tv\.app)/[^\s\"'<>]*$", url), url


# ---- Discord: nobody is pinged and nothing is clickable --------------------------------------------------------------------------
nasty = st.lists(st.sampled_from(["@everyone", "@here", "<@123>", "<@&1>", "<#5>", "[a](https://evil.example)", "https://evil.example/`x",
                                  "steam://run/1", "discord.gg/x", "://",
                                  "```", "||", "\\", "`", "\n", "# big", "> quote", "*", "_", "<t:1>", "a", " ", "é", "😀"]) | text, max_size=12).map("".join)


def outside_code(line):
    """The line as Discord reads it, without its `code` and with each escaped character as a dot."""
    out, at = "", 0
    while at < len(line):
        if line[at] == "\\":
            out, at = out + ".", at + 2
        elif line[at] == "`":
            end = line.find("`", at + 1)
            assert end > at, "code that never ends"
            out, at = out + " ", end + 1
        else:
            out, at = out + line[at], at + 1
    return out


@given(nasty, nasty, st.sampled_from(["chat", "event"]))
def test_nothing_typed_in_chat_pings_or_links_in_discord(name, said, kind):
    line = discord_relay.line({"p": "twitch", "kind": kind, "name": name, "text": said, "system": said}, hub.NAMES)
    assert len(line) <= discord_relay.LINE_MOST
    assert not re.search(r"@(everyone|here|&?\d)", line)
    plain = outside_code(line)
    assert not re.search(r"://|\.gg/", plain) and "](" not in plain and "||" not in plain and "<" not in plain


# ---- names of files, themes and settings -------------------------------------------------------------------------------------------
ways = st.lists(st.sampled_from(["..", ".", "/", "\\", "a.html", "sub", "secret.txt", "C:", "%2e%2e", "\x00", "con", "nul.js", "~", " ",
                                 "//server/share", ":stream"]) | text, max_size=8).map("".join)


@given(ways)
def test_a_custom_overlay_never_comes_from_outside_its_folder(home, tmp_path_factory, path):
    root = str(tmp_path_factory.getbasetemp() / "overlays")
    os.makedirs(os.path.join(root, "mine", "sub"), exist_ok=True)
    for where in ("secret.txt", "a.html", "mine/a.html", "mine/sub/a.html"):
        with open(os.path.join(root, where), "w") as f:
            f.write("x")
    hub.CFG["custom_overlays"] = os.path.join(root, "mine")
    found = hub.custom_file(path)
    assert found is None or (os.path.realpath(found).startswith(os.path.realpath(os.path.join(root, "mine")) + os.sep) and found.endswith("a.html"))


@given(ways)
def test_a_theme_never_comes_from_elsewhere(name):
    found = hub.theme_path(name)
    assert found is None or os.path.dirname(found) in (hub.PRESETS, hub.themes_dir())


@given(text, st.sampled_from(["twitch", "youtube", "kick", "tiktok"]))
def test_a_channel_is_a_plain_name_or_nothing(value, platform):
    used = hub.channel(value, platform)
    assert re.fullmatch(r"[\w@.-]*", used) and hub.channel(used, platform) == used


@given(st.dictionaries(st.sampled_from([*settings_ui.FIELDS, "port", "obs.password", "kick_client_secret"]), junk, max_size=4))
def test_settings_are_saved_whole_or_not_at_all(home, tmp_path, body):
    home({"twitch": "me"})
    path = tmp_path / "config.json"
    before = path.read_text(encoding="utf-8")
    answer, changes = settings_ui.save(str(path), body, copy.deepcopy(hub.CFG), hub.channel)
    after = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(answer["ok"], bool)
    if not answer["ok"]:
        assert path.read_text(encoding="utf-8") == before and answer["why"] and not changes
    assert set(changes) <= set(settings_ui.FIELDS) and "password" not in after.get("obs", {}) and "kick_client_secret" not in after


@given(nearly({"words": ["bad"], "users": ["bo"], "hide_commands": True, "bots": True, "joins": False}))
def test_filters_are_checked_or_refused(body):
    if not isinstance(body, dict):
        return
    try:
        kept = hub.clean_filters(body)
    except ValueError:
        return
    assert set(kept) == set(hub.FILTER_DEFAULTS) and all(isinstance(w, str) and len(w) <= 50 for w in kept["words"] + kept["users"])


@given(nearly({"enabled": True, "read": "all", "command": "!tts", "max_chars": 100, "platforms": ["twitch"], "rate": 1, "volume": 1, "voice": "x"}))
def test_reading_aloud_is_checked_or_refused(body):
    if not isinstance(body, dict):
        return
    try:
        kept = hub.clean_tts(body)
    except (TypeError, ValueError):
        return
    assert 20 <= kept["max_chars"] <= 500 and 0.5 <= kept["rate"] <= 2 and 0 <= kept["volume"] <= 1 and len(kept["voice"]) <= 120


@given(junk | nearly({"tag_name": "v9.0.0", "html_url": "https://evil.example/", "draft": False, "prerelease": False}))
def test_an_odd_answer_about_updates(answer):
    reply = Answer(200)
    reply.raw, reply.close = io.BytesIO(json.dumps(answer).encode()), lambda: None
    reply.raw.read = lambda most, decode_content=True, _read=reply.raw.read: _read(most)
    try:
        found = updates.newest("1.0.0", lambda *a, **k: reply)
    except updates.UpdateError:
        return
    assert found is None or re.fullmatch(r"\d+\.\d+\.\d+", found["version"])
    assert "evil" not in json.dumps(found)


# ---- chat history with damaged lines -------------------------------------------------------------------------------------------------
LINE = '{"type": "msg", "p": "twitch", "name": "Ann", "text": "hi", "id": "tw-1", "t": 1, "kind": "chat"}'


@given(st.lists(junk.map(json.dumps) | text | st.just(LINE), max_size=6))
def test_a_damaged_history_still_gives_a_viewer_card(tmp_path, lines):
    path = tmp_path / "2026-12-27_10-00-00.jsonl"
    path.write_text("\n".join(line.replace("\n", " ") for line in lines), encoding="utf-8", errors="replace")
    rows, used, cut = viewers.read(str(path), viewers.Match("twitch", "Ann", ""), 10 ** 6)
    assert len(rows) == lines.count(LINE) and used >= 0 and not cut


# ---- requests ------------------------------------------------------------------------------------------------------------------------------
methods = st.sampled_from([b"GET", b"POST", b"PUT", b"OPTIONS", b"", b"\xff"])
paths = st.sampled_from([b"/", b"/events", b"/settings", b"/send", b"/mod", b"/tts", b"/filters", b"/pair", b"/themes/../x",
                         b"/custom/%2e%2e/a", b"/x/feed?lines=[1]", b"/viewer?p=twitch&name=a", b"//", b"/kick/callback?code=1&state=2",
                         b"*", b"http://evil/"]) | st.binary(max_size=20)
heads = st.lists(st.sampled_from([b"Host: 127.0.0.1:4466", b"Host: evil.example", b"Origin: http://127.0.0.1:4466", b"Origin: null",
                                  b"Content-Type: application/json", b"Content-Length: 5", b"Content-Length: -1", b"Content-Length: 99999999999",
                                  b"Content-Length: x", b"Cookie: cc_device=1",
                                  b"Sec-Fetch-Site: cross-site", b": ", b"\xff\xfe: \x00"]) | st.binary(max_size=30), max_size=6)


class Line:
    """The writing end of a connection: it keeps what was answered."""

    def __init__(self):
        self.out, self.closed = b"", False

    def write(self, data):
        self.out += data

    async def drain(self):
        pass

    def close(self):
        self.closed = True

    def is_closing(self):
        return self.closed

    async def wait_closed(self):
        pass

    def get_extra_info(self, name, default=None):
        return {"peername": ("127.0.0.1", 50000), "sockname": ("127.0.0.1", 4466)}.get(name, default)


bodies = st.binary(max_size=60) | nearly({"text": "hi", "to": ["twitch"], "settings": {}}).map(lambda v: json.dumps(v).encode())


@given(methods, paths, heads, bodies, st.booleans())
def test_no_request_breaks_the_hub(quiet, monkeypatch, method, path, head, body, remote):
    monkeypatch.setattr(hub, "someone_else", lambda here, there: False, raising=False)
    line = Line()

    async def go():
        reader = asyncio.StreamReader()
        reader.feed_data(b"%s %s HTTP/1.1\r\n%s\r\n\r\n%s" % (method, path, b"\r\n".join(head), body))
        reader.feed_eof()
        await asyncio.wait_for(hub.serve(reader, line, remote=remote), 10)
    run(go())
    assert line.closed
    if line.out:
        assert re.match(rb"HTTP/1\.1 (200|204|302|303|400|401|403|404|413|429|431|503) ", line.out), line.out[:80]
    assert b"\r\nAccess-Control-Allow-Credentials" not in line.out


# ---- what random input has found, by name --------------------------------------------------------------------------------------------------
def test_a_raised_digit_is_not_a_viewer_count(quiet):
    """A character can be a digit to Python and still be no number ("²"): it stopped the page's whole report."""
    said = {"viewers": "²", "page": "@Someone", "lines": '[{"id": "a1", "name": "Ann", "text": "hi"}]'}
    for chat in hub.PAGE_CHATS:
        chat.feed(lambda key: said.get(key, ""))
    assert [e["name"] for e in quiet if e["type"] == "msg"] == ["Ann"] * len(hub.PAGE_CHATS)


def test_an_odd_rant_leaves_the_rest_of_rumbles_answer(quiet):
    """One Rant without a number in its amount ended Rumble's chat, and started it over with everything shown again."""
    data = copy.deepcopy(RUMBLE)
    data["livestreams"][0]["chat"]["recent_rants"][0]["amount_cents"] = "five"
    hub.rumble_read(data, hub.collections.deque(maxlen=50), {"gifts": 5})
    assert [e.get("alert", "chat") for e in quiet if e["type"] == "msg"] == ["chat", "sub", "gift"]

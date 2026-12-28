# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""hub/listener.py: the hub keeps answering when a visitor resets the connection while it is being let in."""
import asyncio
import socket
import struct
import time

import hub
import listener
import pytest
from test_companion import http, run


def rude(port):
    """A visitor who connects and resets the connection at once, as a port scan does."""
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if hasattr(socket, "SO_EXCLUSIVEADDRUSE") else "ii", 1, 0))
        s.settimeout(1)
        try:
            s.connect(("127.0.0.1", port))
        except OSError:
            pass


@pytest.mark.parametrize("remote", [False, True])
def test_the_hub_goes_on_answering_after_connections_reset_at_the_door(home, remote):
    home({})
    problems = []

    async def go():
        def report(loop, context):
            if not listener.visitor_left(context):
                problems.append(context)
        asyncio.get_running_loop().set_exception_handler(report)
        server = await listener.start_server(lambda r, w: hub.serve(r, w, remote=remote), "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        if not remote:
            hub.PORT = port
        for _ in range(12):                      # (they come while the loop is busy, so they are gone before it lets them in)
            for _ in range(4):
                rude(port)
            await asyncio.sleep(0.01)
        status, _, body = await http(port, "GET", "/version" if not remote else "/pair")
        server.close()
        return status, body
    status, _ = run(go())
    assert status == 200 and not problems


def test_a_door_that_stays_shut_is_reported_once_and_tried_again(monkeypatch):
    monkeypatch.setattr(listener, "PAUSE", 0.001)

    async def go():
        loop, told, tries, inside = asyncio.get_running_loop(), [], [], asyncio.Event()
        loop.set_exception_handler(lambda loop, context: told.append(context["message"]))

        async def sock_accept(sock):
            tries.append(sock)
            if len(tries) in (1, 2, 3, 5):
                raise OSError("not a socket")
            if len(tries) > 5:
                inside.set()
                await asyncio.sleep(60)
            ours, theirs = socket.socketpair()
            ours.setblocking(False)
            theirs.close()
            return ours, None
        monkeypatch.setattr(loop, "sock_accept", sock_accept)
        door = asyncio.create_task(listener.let_in(None, lambda r, w: w.close()))
        await asyncio.wait_for(inside.wait(), 5)
        door.cancel()
        return told
    assert run(go()) == ["nobody can connect to CrossChat right now; it keeps trying"] * 2       # (once before a visitor got in, once after)


def test_closing_stops_listening_and_leaves_open_connections_alone():
    async def go():
        async def visitor(reader, writer):
            writer.write(await reader.readline())
            await writer.drain()
            writer.close()
        server = await listener.start_server(visitor, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        await asyncio.sleep(0.05)
        server.close()
        await asyncio.sleep(0.05)
        with pytest.raises(OSError):
            await asyncio.wait_for(asyncio.open_connection("127.0.0.1", port), 5)
        writer.write(b"still here\n")
        said = await asyncio.wait_for(reader.readline(), 5)
        writer.close()
        again = await listener.start_server(visitor, "127.0.0.1", port)      # and the port is free again
        again.close()
        return said
    assert run(go()) == b"still here\n"


def test_a_port_in_use_is_an_error_like_before():
    async def go():
        with socket.socket() as taken:
            taken.bind(("127.0.0.1", 0))
            taken.listen()
            with pytest.raises(OSError):
                await listener.start_server(lambda r, w: None, "127.0.0.1", taken.getsockname()[1])
    run(go())


def test_many_visitors_at_once_are_all_let_in():
    async def go():
        async def visitor(reader, writer):
            writer.write(await reader.readline())
            await writer.drain()
            writer.close()

        async def visit(port, n):
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(b"%d\n" % n)
            said = await reader.readline()
            writer.close()
            return int(said)
        async with await listener.start_server(visitor, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            started = time.monotonic()
            said = await asyncio.gather(*[visit(port, n) for n in range(80)])
            return said, time.monotonic() - started
    said, took = run(go())
    assert said == list(range(80)) and took < 10


def test_only_such_a_visitor_is_left_out_of_the_log():
    gone, other = OSError(22, "gone"), OSError(22, "other")
    gone.winerror, other.winerror = 64, 5
    assert listener.visitor_left({"message": "Task exception was never retrieved", "exception": gone})
    assert not listener.visitor_left({"message": "Task exception was never retrieved", "exception": other})
    assert not listener.visitor_left({"message": "Accept failed on a socket", "exception": gone})
    assert not listener.visitor_left({})

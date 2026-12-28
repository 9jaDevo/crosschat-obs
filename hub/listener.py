# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Listening for connections, without giving up when a visitor hangs up too early.

On Windows, asyncio's own server closes its listening socket for good when one connection is reset while it is being let
in (a port scan does that, or a program that stops at the wrong moment): measured on Python 3.10 and 3.14. CrossChat would
then answer nobody until it was started again. Here that one visitor is skipped and the next is let in. On macOS and Linux
asyncio's server does so by itself.
"""
import asyncio
import socket
import sys

RESET = 64                                   # Windows: "The specified network name is no longer available"
BACKLOG = 100
PAUSE = 0.5                                  # seconds before trying again when Windows can't let anyone in at all


class Server:
    """What asyncio.start_server gives, as far as CrossChat uses it: sockets and close()."""

    def __init__(self, listening, visitor):
        self.sockets = tuple(listening)
        loop = asyncio.get_running_loop()
        self.doors = [loop.create_task(let_in(sock, visitor)) for sock in listening]

    def close(self):
        """Stop listening. Connections already there go on."""
        for door in self.doors:
            door.cancel()
        for sock in self.sockets:
            sock.close()
        self.sockets = ()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *problem):
        self.close()


async def let_in(sock, visitor):
    loop = asyncio.get_running_loop()
    told = False
    while True:
        try:
            connection, _ = await loop.sock_accept(sock)
        except OSError as error:
            if not left(error) and not told:     # (once, not twice a second for as long as it lasts)
                told = True
                loop.call_exception_handler({"message": "nobody can connect to CrossChat right now; it keeps trying", "exception": error})
            await asyncio.sleep(0 if left(error) else PAUSE)
            continue
        told = False
        try:
            await loop.connect_accepted_socket(lambda: asyncio.StreamReaderProtocol(asyncio.StreamReader(), visitor), connection)
        except OSError:                      # gone again already
            connection.close()


async def start_server(visitor, host, port):
    """asyncio.start_server(visitor, host, port), for good on Windows too."""
    if sys.platform != "win32":
        return await asyncio.start_server(visitor, host, port)
    listening = []
    try:
        for family, kind, protocol, _, address in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE):
            sock = socket.socket(family, kind, protocol)
            listening.append(sock)
            sock.setblocking(False)
            sock.bind(address)
            sock.listen(BACKLOG)
    except OSError:
        for sock in listening:
            sock.close()
        raise
    return Server(listening, visitor)


def left(error):
    """Whether letting someone in failed only because they had gone again."""
    return getattr(error, "winerror", None) == RESET


def visitor_left(context):
    """Whether what the event loop reports is only such a visitor: Windows' accept leaves a note of its own about each."""
    return "Task exception was never retrieved" in str(context.get("message")) and left(context.get("exception"))

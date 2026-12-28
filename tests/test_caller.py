# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Who may talk to the hub on its own port: the person running it, not another account signed in to the same computer."""
import asyncio
import os
import shutil
import socket
import subprocess
import sys

import caller
import hub
import pytest
from test_companion import http, run, serving

HERE, THERE = ("127.0.0.1", 4466), ("127.0.0.1", 51234)


def row(local, remote, pid):
    return caller.ROW.pack(5, caller._packed(local[0]), socket.htons(local[1]), caller._packed(remote[0]), socket.htons(remote[1]), pid)


def test_windows_table_the_right_end_of_the_connection_is_found():
    table = row(HERE, THERE, 100) + row(("127.0.0.1", 51234), ("127.0.0.1", 4477), 300) + row(THERE, HERE, 200)      # the hub's end, another, theirs
    assert caller.windows_process(HERE, THERE, table) == 200
    assert caller.windows_process(HERE, ("127.0.0.1", 51235), table) == 0


@pytest.mark.parametrize("theirs, else_", [(1, False), (2, True), (caller.SERVICES, False), (None, True)])
def test_windows_another_sign_in_session_or_a_program_already_gone_is_someone_else(monkeypatch, theirs, else_):
    monkeypatch.setattr(caller, "WINDOWS", True)
    monkeypatch.setattr(caller, "windows_process", lambda here, there: 200)
    monkeypatch.setattr(caller, "session_of", lambda pid: 1 if pid == os.getpid() else theirs)
    assert caller.someone_else(HERE, THERE) is else_


def test_windows_a_connection_nobody_holds_is_turned_away_and_no_table_at_all_is_not(monkeypatch):
    monkeypatch.setattr(caller, "WINDOWS", True)
    monkeypatch.setattr(caller, "session_of", lambda pid: 1)
    for pid, else_ in ((200, False), (0, True)):
        monkeypatch.setattr(caller, "_windows_table", lambda pid=pid: row(THERE, HERE, pid))
        assert caller.someone_else(HERE, THERE) is else_
    monkeypatch.setattr(caller, "_windows_table", lambda: row(HERE, ("127.0.0.1", 9), 100))
    assert caller.someone_else(HERE, THERE) is True

    def nothing():
        raise OSError("no table")
    monkeypatch.setattr(caller, "_windows_table", nothing)
    assert caller.someone_else(HERE, THERE) is False                 # can't tell: as before


def test_linux_only_another_account_is_someone_else(monkeypatch, tmp_path):
    four, six = tmp_path / "tcp", tmp_path / "tcp6"
    head = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
    line = "   %d: %s %s 01 00000000:00000000 00:00000000 00000000 %5d        0 %d 1 0000000000000000 20 4 30 10 -1\n"
    monkeypatch.setattr(caller, "WINDOWS", False)
    monkeypatch.setattr(caller, "LINUX", True)
    monkeypatch.setattr(os, "getuid", lambda: 1000, raising=False)
    real = caller.linux_account
    tables = [(str(four), caller.LINUX_TABLES[0][1]), (str(six), caller.LINUX_TABLES[1][1])]
    monkeypatch.setattr(caller, "linux_account", lambda here, there: real(here, there, tables))
    ours = line % (0, "0100007F:1172", "0100007F:C822", 1000, 11)
    for uid, inode, else_ in ((1000, 12345, False), (0, 12345, False), (1001, 12345, True), (0, 0, True)):     # (0, 0: closed already)
        four.write_text(head + ours + line % (1, "0100007F:C822", "0100007F:1172", uid, inode))
        assert caller.someone_else(HERE, THERE) is else_             # (and no tcp6: IPv6 switched off)
    four.write_text(head + ours)
    mapped = "0000000000000000FFFF00000100007F:"                     # as a program that connects to ::ffff:127.0.0.1 is listed
    for uid, inode, else_ in ((1000, 12345, False), (1001, 12345, True), (0, 0, True)):
        six.write_text(head + line % (0, mapped + "C822", mapped + "1172", uid, inode))
        assert caller.someone_else(HERE, THERE) is else_
    six.write_text(head)
    assert caller.someone_else(HERE, THERE) is True                  # in no table: gone
    four.write_text(head)
    assert caller.someone_else(HERE, THERE) is False                 # tables that show nothing: can't tell, as before
    four.unlink()
    assert caller.someone_else(HERE, THERE) is False


@pytest.mark.skipif(sys.platform == "darwin", reason="nothing to ask on a Mac")
def test_a_real_connection_of_this_program_is_recognized():
    with socket.create_server(("127.0.0.1", 0)) as server, socket.create_connection(server.getsockname()):
        end, there = server.accept()
        with end:
            here = end.getsockname()
            if sys.platform == "win32":
                assert caller.windows_process(here, there) == os.getpid()
                assert caller.session_of(os.getpid()) is not None
                assert caller.session_of(next(p for p in processes("services.exe"))) == caller.SERVICES      # another account's
            else:
                assert caller.linux_account(here, there) == os.getuid()
            assert caller.someone_else(here, there) is False


@pytest.mark.skipif(sys.platform == "darwin", reason="nothing to ask on a Mac")
@pytest.mark.parametrize("family, address", [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::ffff:127.0.0.1")])
def test_a_real_program_that_sends_and_goes(family, address):
    """One that waits for its answer is known, whichever way it reaches 127.0.0.1. Linux no longer says whose it was once
    it has gone, so it could be anyone's; Windows still does for the hub's own session, and for no other."""
    program = ("import socket, sys; s = socket.socket(%d, socket.SOCK_STREAM)\n"
               "if %d: s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)\n"
               "s.connect((sys.argv[1], int(sys.argv[2]))); s.sendall(b'POST /send HTTP/1.1\\r\\n\\r\\n')\n"
               "sys.argv[3] == 'waits' and s.recv(1)") % (family, family == socket.AF_INET6)
    with socket.create_server(("127.0.0.1", 0)) as server:
        for how, else_ in (("waits", False), ("goes", sys.platform != "win32")):
            sender = subprocess.Popen([sys.executable, "-c", program, address, str(server.getsockname()[1]), how])
            end, there = server.accept()
            with end:
                assert end.recv(4) == b"POST"
                if how == "goes":
                    sender.wait(30)
                assert caller.someone_else(end.getsockname(), there) is else_
            sender.wait(30)


def processes(name):
    out = subprocess.run(["tasklist", "/fi", "imagename eq " + name, "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
    return [int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"')]


def test_someone_else_gets_nothing_from_the_hub(home, monkeypatch):
    home()
    asked = []
    monkeypatch.setattr(caller, "someone_else", lambda here, there: asked.append((here, there)) or True)

    async def test(port):
        for path in ("/", "/version", "/events", "/settings", "/show"):
            assert (await http(port, "GET", path))[0] == 403
        assert asked[0][0] == ("127.0.0.1", port) and asked[0][1][1] != port
    run(serving(test))


def test_the_companion_port_goes_by_pairing_instead(home, monkeypatch):
    home()
    monkeypatch.setattr(caller, "someone_else", lambda here, there: True)

    async def test(port):
        assert (await http(port, "GET", "/pair"))[0] == 200
    run(serving(test, remote=True))


@pytest.mark.skipif(not sys.platform.startswith("linux") or not shutil.which("sudo") or not shutil.which("curl")
                    or subprocess.run(["sudo", "-n", "-u", "nobody", "true"], capture_output=True).returncode != 0,
                    reason="needs Linux, curl and sudo without a password")
def test_a_real_other_account_is_turned_away(home):
    home()

    async def ask(port, *command, way="127.0.0.1"):
        done = await asyncio.create_subprocess_exec(*command, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--connect-to",
                                                    "::%s:" % way, "http://127.0.0.1:%d/version" % port, stdout=subprocess.PIPE)
        return (await done.communicate())[0].decode()

    async def test(port):
        for way in ("127.0.0.1", "[::ffff:127.0.0.1]"):
            assert await ask(port, way=way) == "200", way
            assert await ask(port, "sudo", "-n", "-u", "nobody", way=way) == "403", way
    run(serving(test))
    assert hub.PORT                                                  # (the hub's own port, not the companion's)

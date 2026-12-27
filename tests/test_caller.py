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


@pytest.mark.parametrize("theirs, else_", [(1, False), (2, True), (caller.SERVICES, False), (None, False)])
def test_windows_only_another_sign_in_session_is_someone_else(monkeypatch, theirs, else_):
    monkeypatch.setattr(caller, "WINDOWS", True)
    monkeypatch.setattr(caller, "windows_process", lambda here, there: 200)
    monkeypatch.setattr(caller, "session_of", lambda pid: 1 if pid == os.getpid() else theirs)
    assert caller.someone_else(HERE, THERE) is else_


def test_linux_only_another_account_is_someone_else(monkeypatch, tmp_path):
    table = tmp_path / "tcp"
    line = "   %d: %s %s 01 00000000:00000000 00:00000000 00000000 %5d        0 12345 1 0000000000000000 20 4 30 10 -1\n"
    monkeypatch.setattr(caller, "WINDOWS", False)
    monkeypatch.setattr(caller, "LINUX", True)
    monkeypatch.setattr(os, "getuid", lambda: 1000, raising=False)
    real = caller.linux_account
    monkeypatch.setattr(caller, "linux_account", lambda here, there: real(here, there, str(table)))
    for uid, else_ in ((1000, False), (0, False), (1001, True)):
        table.write_text("  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
                         + line % (0, "0100007F:1172", "0100007F:C822", 1000) + line % (1, "0100007F:C822", "0100007F:1172", uid))
        assert caller.someone_else(HERE, THERE) is else_
    table.write_text("nothing here\n")
    assert caller.someone_else(HERE, THERE) is False                 # can't tell: as before
    monkeypatch.setattr(caller, "linux_account", lambda here, there: open(tmp_path / "missing"))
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

    async def ask(port, *command):
        done = await asyncio.create_subprocess_exec(*command, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                                                    "http://127.0.0.1:%d/version" % port, stdout=subprocess.PIPE)
        return (await done.communicate())[0].decode()

    async def test(port):
        assert await ask(port) == "200"
        assert await ask(port, "sudo", "-n", "-u", "nobody") == "403"
    run(serving(test))
    assert hub.PORT                                                  # (the hub's own port, not the companion's)

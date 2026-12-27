# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Who is at the other end of a connection to the hub on this PC.

Every program on a PC can reach 127.0.0.1, those of another account signed in to it at the same time included (Windows'
fast user switching, a shared Linux machine). The hub answers only the person whose CrossChat it is.

- Windows: the connection's other end is looked up in the system's own table, which names its process, and that process
  has to be in the same sign-in session. The session and not the account: OBS run as administrator may be another
  account at the same desk. Services (session 0) are let in: an antivirus program may pass the browser's requests on.
- Linux: the same table (/proc/net/tcp) names the account itself. Root is let in: it can read the hub's memory anyway.
  A program may also reach 127.0.0.1 the IPv6 way (::ffff:127.0.0.1), which Linux lists in /proc/net/tcp6.
- macOS has no such table for a program without special rights, so nothing is checked there (SECURITY.md says so).

A connection whose other end nobody holds any more is turned away too: a program of another account could send its request
and be gone before the hub looks. Nobody is there to read the answer either. Only when the system has no table to show does
the hub answer as it always has; no other account can bring that about.
"""
import ctypes
import os
import socket
import struct
import sys

WINDOWS, LINUX = sys.platform == "win32", sys.platform.startswith("linux")
TABLE_OWNER_PID_CONNECTIONS = 4              # iphlpapi's TCP_TABLE_OWNER_PID_CONNECTIONS
TOO_SMALL = 122                              # ERROR_INSUFFICIENT_BUFFER
ROW = struct.Struct("<6I")                   # state, local address and port, remote address and port, process id
TRIES = 4
SERVICES = 0                                 # the session Windows' services run in
LINUX_TABLES = (("/proc/net/tcp", "%08X:%04X"), ("/proc/net/tcp6", "0000000000000000FFFF0000%08X:%04X"))


def _packed(address):
    """An IPv4 address the way both systems' tables have it: its four bytes read as one little-endian number."""
    return struct.unpack("<I", socket.inet_aton(address))[0]


def _windows_table():
    """The system's table of open IPv4 connections, as bytes (after the count of rows)."""
    table = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable     # type: ignore[attr-defined]
    size = ctypes.c_ulong(0)
    table(None, ctypes.byref(size), False, socket.AF_INET, TABLE_OWNER_PID_CONNECTIONS, 0)
    for _ in range(TRIES):                       # (it may have grown since it was measured)
        size.value += 4096
        found = ctypes.create_string_buffer(size.value)
        answer = table(found, ctypes.byref(size), False, socket.AF_INET, TABLE_OWNER_PID_CONNECTIONS, 0)
        if answer == 0:
            count = struct.unpack_from("<I", found.raw)[0]
            return found.raw[4:4 + count * ROW.size]
        if answer != TOO_SMALL:
            break
    raise OSError("Windows has no table of connections to show (%d)" % answer)


def windows_process(here, there, table=None):
    """The id of the process whose end of the connection is `there`, the hub's being `here` (address, port); 0 if nobody's."""
    wanted = (_packed(there[0]), socket.htons(there[1]), _packed(here[0]), socket.htons(here[1]))
    for _, address, port, other, other_port, pid in ROW.iter_unpack(_windows_table() if table is None else table):
        if (address, port & 0xFFFF, other, other_port & 0xFFFF) == wanted:
            return pid
    return 0


class _Process(ctypes.Structure):            # WTS_PROCESS_INFOW
    _fields_ = [("session", ctypes.c_ulong), ("pid", ctypes.c_ulong), ("name", ctypes.c_wchar_p), ("sid", ctypes.c_void_p)]


def session_of(pid):
    """The sign-in session a Windows process is in, or None when there is no such process (any more)."""
    session = ctypes.c_ulong()
    if ctypes.WinDLL("kernel32").ProcessIdToSessionId(pid, ctypes.byref(session)):     # type: ignore[attr-defined]
        return session.value
    # (Windows answers that only about your own processes; this lists everyone's)
    system = ctypes.WinDLL("wtsapi32")     # type: ignore[attr-defined]
    found, count = ctypes.POINTER(_Process)(), ctypes.c_ulong()
    if not system.WTSEnumerateProcessesW(None, 0, 1, ctypes.byref(found), ctypes.byref(count)):
        raise OSError("Windows doesn't say which session a process is in")
    try:
        return next((found[i].session for i in range(count.value) if found[i].pid == pid), None)
    finally:
        system.WTSFreeMemory(found)


def linux_account(here, there, tables=LINUX_TABLES):
    """The id of the account whose end of the connection is `there`, or None if nobody's: Linux lists what a program has
    closed already as root's, without the number (inode) every open one has."""
    rows = 0
    for table, form in tables:
        wanted = tuple(form % (_packed(address), port) for address, port in (there, here))
        try:
            with open(table, encoding="ascii") as f:
                lines = f.readlines()[1:]
        except FileNotFoundError:                # (IPv6 switched off)
            continue
        for line in lines:
            part = line.split()
            if tuple(part[1:3]) == wanted:
                return int(part[7]) if int(part[9]) else None
        rows += len(lines)
    if not rows:                                 # (the hub's own port would be in it)
        raise OSError("Linux has no table of connections to show")
    return None


def someone_else(here, there):
    """Whether the connection from `there` to the hub at `here` isn't from the person running the hub, or is nobody's any more."""
    try:
        if WINDOWS:
            pid = windows_process(here, there)
            return (session_of(pid) if pid else None) not in (SERVICES, session_of(os.getpid()))
        if LINUX:
            return linux_account(here, there) not in (0, os.getuid())     # type: ignore[attr-defined]
    except (OSError, ValueError, IndexError, struct.error, AttributeError):
        pass
    return False

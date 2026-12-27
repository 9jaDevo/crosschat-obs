# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Which windows CrossChat takes for its own, and file names Windows keeps for devices."""
import ctypes
import os
import subprocess
import sys

import config_file
import hub
import pytest

from test_companion import http, run, serving

REAL_CLOSE, REAL_CLOSE_WINDOW = hub.close_handle, hub.close_window     # (conftest swaps them for stand-ins in every test)


@pytest.mark.parametrize("title, own", [
    (hub.TITLE, True),
    (hub.TITLE + " - Google Chrome", False),                     # the chat in a tab of an ordinary window
    (hub.TITLE + " - Microsoft\u200b Edge", False),              # (Edge writes it with a zero-width space)
    (hub.TITLE + " and 2 more pages - Personal - Microsoft\u200b Edge", False),
    (hub.TITLE + " - Chromium", False),
    (hub.TITLE + " - Google Chrome Beta", False),
    ("Notes about " + hub.TITLE, False),
])
def test_only_a_bare_window_with_the_chat_is_crosschats(title, own):
    assert config_file.bare_title(title, hub.TITLE) is own


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own window list")
def test_another_programs_window_with_the_same_title_is_left_alone(monkeypatch):
    """Discord, VS Code and others are built on Chrome's code: their windows have Chrome's window class. A real window of
    this Python with that class and the chat's title is only taken when Python is the browser CrossChat uses."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateWindowExW.restype = ctypes.c_void_p
    user32.CreateWindowExW.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32, *[ctypes.c_int] * 4, *[ctypes.c_void_p] * 4]
    user32.DefWindowProcW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.DefWindowProcW.restype = ctypes.c_ssize_t
    procedure = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t)

    class WindowClass(ctypes.Structure):
        _fields_ = [("style", ctypes.c_uint), ("proc", procedure), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", ctypes.c_void_p),
                    ("icon", ctypes.c_void_p), ("cursor", ctypes.c_void_p), ("brush", ctypes.c_void_p), ("menu", ctypes.c_wchar_p), ("name", ctypes.c_wchar_p)]

    name = "Chrome_WidgetWin_1"
    kind = WindowClass(0, procedure(lambda *a: user32.DefWindowProcW(*a)), 0, 0, None, None, None, None, None, name)
    assert user32.RegisterClassW(ctypes.byref(kind)), ctypes.get_last_error()
    made = []
    try:
        for title in (hub.TITLE, hub.TITLE + " - Google Chrome"):    # visible to Windows, far off the screen, never active
            made.append(user32.CreateWindowExW(0x08000080, name, title, 0x90000000, -20000, -20000, 50, 50, None, None, None, None))
        assert all(made)
        monkeypatch.setattr(hub, "browser_exe", lambda: r"C:\Program Files\Google\Chrome\Application\chrome.exe")
        assert not set(made) & set(hub.browser_windows(hub.TITLE))
        assert not set(made) & set(hub.browser_windows())
        monkeypatch.setattr(hub, "browser_exe", lambda: os.path.join("C:\\", os.path.basename(sys.executable)))
        assert set(made) & set(hub.browser_windows(hub.TITLE)) == {made[0]}
        assert set(made) <= set(hub.browser_windows())
    finally:
        for window in made:
            user32.DestroyWindow(ctypes.c_void_p(window))
        user32.UnregisterClassW(name, None)


@pytest.mark.parametrize("name", ["con.js", "COM1.js", "web/nul.css", "aux", "lpt9.tar.gz", "a/prn.png", "CONIN$", "com\u00b9.js", "nul .js"])
def test_device_names_are_known(name):
    assert config_file.is_device(name)


@pytest.mark.parametrize("name", ["app.js", "console.js", "vendor/com10.js", "auxiliary.css", "null.js", "communication", "my-con.json"])
def test_ordinary_names_are_not_device_names(name):
    assert not config_file.is_device(name)


def test_a_device_name_in_an_address_is_never_opened(monkeypatch):
    opened = []
    real = hub.page
    monkeypatch.setattr(hub, "page", lambda *path: opened.append(path) or real(*path))

    async def test(port):
        return [(await http(port, "GET", where))[0] for where in ("/web/com1.js", "/web/vendor/con.css", "/web/app.js")]
    assert run(serving(test)) == [404, 404, 200]
    assert [os.path.basename(p[-1]) for p in opened] == ["app.js"]


class Rect(ctypes.Structure):
    _fields_ = [(side, ctypes.c_long) for side in ("left", "top", "right", "bottom")]


@pytest.fixture
def window():
    """A real window of this Python, visible to Windows but far off the screen and never active."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.CreateWindowExW.restype = ctypes.c_void_p
    user32.CreateWindowExW.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32, *[ctypes.c_int] * 4, *[ctypes.c_void_p] * 4]
    made = user32.CreateWindowExW(0x08000080, "STATIC", "A CrossChat test", 0x90CF0000, -20000, -20000, 200, 200, None, None, None, None)
    assert made, ctypes.get_last_error()
    yield made, user32
    user32.DestroyWindow(ctypes.c_void_p(made))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own windows")
def test_a_windows_visible_edges_go_exactly_where_they_should(window):
    handle, user32 = window
    front = user32.GetForegroundWindow()
    hub.place(handle, -19000, -19000, 640, 480)
    seen = Rect()
    if ctypes.WinDLL("dwmapi").DwmGetWindowAttribute(ctypes.c_void_p(handle), 9, ctypes.byref(seen), ctypes.sizeof(seen)) != 0:
        user32.GetWindowRect(ctypes.c_void_p(handle), ctypes.byref(seen))
    assert (seen.left, seen.top, seen.right - seen.left, seen.bottom - seen.top) == (-19000, -19000, 640, 480)
    assert user32.GetForegroundWindow() in (front, 0) or user32.GetForegroundWindow() != handle      # it never takes the keyboard


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own windows")
def test_closing_asks_the_window_and_only_if_it_is_still_there(window):
    handle, user32 = window
    message = (ctypes.c_byte * 64)()
    REAL_CLOSE(handle)
    user32.PeekMessageW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
    assert user32.PeekMessageW(message, handle, 0x0010, 0x0010, 1)                       # WM_CLOSE: as its close button does
    REAL_CLOSE(None)
    REAL_CLOSE(0x7FFFFFF0)                                                               # no such window: nothing happens
    assert not user32.PeekMessageW(message, handle, 0x0010, 0x0010, 1)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own windows")
def test_the_chat_windows_are_the_ones_closed(monkeypatch):
    closed = []
    monkeypatch.setattr(hub, "browser_windows", lambda title: [7, 8] if title == hub.TITLE else [1])
    monkeypatch.setattr(hub, "close_handle", closed.append)
    REAL_CLOSE_WINDOW()
    assert closed == [7, 8]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own processes")
def test_whether_obs_is_still_running():
    program = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    try:
        assert hub.obs_open(program.pid) and hub.obs_open(os.getpid())
    finally:
        program.communicate(b"\n")
    assert not hub.obs_open(program.pid) and not hub.obs_open(0x7FFFFFF0)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own screen")
def test_the_screen_and_the_browser_are_found(home, tmp_path, monkeypatch):
    home({})
    left, top, right, bottom = hub.work_area()
    assert right - left >= 640 and bottom - top >= 400
    mine = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    for name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(tmp_path / "nothing"))
    assert hub.browser_exe() is None
    mine.parent.mkdir(parents=True)
    mine.write_bytes(b"")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert hub.browser_exe() == str(mine)
    hub.CFG["browser"] = "edge"
    assert hub.browser_exe() is None
    hub.CFG["browser"] = str(mine)
    assert hub.browser_exe() == str(mine)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows' own way")
def test_a_new_browser_window_is_found_placed_and_does_not_keep_the_keyboard(monkeypatch):
    lists, did = [[1, 2], [1, 2], [1, 2, 9]], []
    monkeypatch.setattr(hub, "browser_windows", lambda: lists.pop(0) if len(lists) > 1 else lists[0])
    monkeypatch.setattr(hub, "place", lambda handle, *where: did.append((handle, where)))
    monkeypatch.setattr(hub.subprocess, "Popen", lambda command, **kw: did.append(command))
    assert run(hub.os_open("chrome.exe", "http://127.0.0.1:4466/", (1, 2, 3, 4), True)) == 9
    assert did == [["chrome.exe", "--app=http://127.0.0.1:4466/", "--window-position=1,2", "--window-size=3,4"], (9, (1, 2, 3, 4))]
    monkeypatch.setattr(hub, "WINDOW_WAIT", 0.3)
    assert run(hub.os_open("chrome.exe", "http://127.0.0.1:4466/", (1, 2, 3, 4), True)) is None      # none ever showed

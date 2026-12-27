# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""Which windows CrossChat takes for its own, and file names Windows keeps for devices."""
import ctypes
import os
import sys

import config_file
import hub
import pytest

from test_companion import http, run, serving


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

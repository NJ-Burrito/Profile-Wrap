"""The notification-area icon: closing hides, Quit stops, and a second start shows the first window (fakes only, every OS)."""
import threading
import time

import pytest

from profile_wrap.gui import tray


class Event(list):
    def __iadd__(self, fn):
        self.append(fn)
        return self


class Window:
    def __init__(self):
        self.events = type("E", (), {"shown": Event(), "closing": Event(), "closed": Event()})()
        self.calls = []

    def __getattr__(self, name):
        if name in ("hide", "show", "restore", "destroy"):
            return lambda: self.calls.append(name)
        raise AttributeError(name)


class Icon:
    made = None

    def __init__(self, window, words, on_open, on_quit):
        Icon.made, self.said, self.gone = self, [], False

    def tell(self, text):
        self.said.append(text)

    def remove(self):
        self.gone = True


class Kernel:
    """One shared table of named events, like the one Windows keeps."""

    def __init__(self):
        self.names, self.signalled, self.last = {}, set(), 0

    def CreateEventW(self, _sec, _manual, _initial, name):
        self.last = 183 if name in self.names else 0
        self.names[name] = self.names.get(name, 0) + 1
        return name

    def GetLastError(self):
        return self.last

    def SetEvent(self, h):
        self.signalled.add(h)

    def CloseHandle(self, h):
        self.names[h] -= 1
        if not self.names[h]:
            del self.names[h]

    def WaitForSingleObject(self, h, _ms):
        if h in self.signalled:
            self.signalled.discard(h)
            return 0
        time.sleep(0.005)
        return 258


WORDS = {"open": "Open", "quit": "Quit", "hidden": "Still here"}


def made(resident=None, icon=Icon):
    window, quit_event = Window(), threading.Event()
    t = tray.Tray(window, resident, quit_event, WORDS, icon=icon)
    t.attach()
    window.events.shown[0]()
    return window, quit_event, t


def until(check):
    end = time.monotonic() + 3
    while not check():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.01)


def test_closing_hides_and_says_so_once():
    window, _, t = made()
    assert window.events.closing[0]() is False and window.events.closing[0]() is False
    assert window.calls == ["hide", "hide"] and Icon.made.said == ["Still here"]
    t.quit()


def test_quit_really_closes_and_removes_the_icon():
    window, _, t = made()
    t.quit()
    assert window.calls == ["destroy"] and window.events.closing[0]() is True
    window.events.closed[0]()
    assert Icon.made.gone


def test_the_quit_button_in_settings_stops_the_app():
    window, quit_event, _ = made()
    quit_event.set()
    until(lambda: "destroy" in window.calls)


def test_without_an_icon_closing_still_closes(capsys):
    def broken(*_):
        raise RuntimeError("no shell")
    window, _, t = made(icon=broken)
    assert window.events.closing[0]() is True and "no tray icon" in capsys.readouterr().err
    t.quit()


def test_a_second_start_shows_the_first_window(tmp_path):
    k = Kernel()
    first, second = tray.Resident(tmp_path, k), tray.Resident(tmp_path, k)
    assert first.claim()
    window, _, t = made(first)
    assert second.claim() is False
    until(lambda: window.calls[:2] == ["show", "restore"])
    t.quit()
    first.release()
    assert tray.Resident(tmp_path, k).claim()


def test_two_workspaces_do_not_share_a_window(tmp_path):
    assert tray.event_name(tmp_path / "a") != tray.event_name(tmp_path / "b")


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_the_words_exist_in_both_languages(lang):
    assert all(tray.labels(lang).values())


def test_the_app_icon_holds_every_size_windows_asks_for():
    import struct
    from profile_wrap.paths import plugin_root
    raw = (plugin_root() / "gui_assets" / "app.ico").read_bytes()
    _, kind, n = struct.unpack("<HHH", raw[:6])
    sizes = {raw[6 + 16 * i] or 256 for i in range(n)}
    assert kind == 1 and {16, 20, 24, 32, 48, 256} <= sizes

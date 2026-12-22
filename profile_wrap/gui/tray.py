"""Windows: the icon in the notification area ("hidden icons"). Closing the window hides it there; Quit in its menu stops the app.

Uses the .NET that pywebview already loads on Windows, so there is no extra dependency. One window per workspace: opening
the app again shows the resident window. Other systems keep the old behaviour (closing the window stops the app).
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import sys
import threading
from pathlib import Path
from typing import Any, Callable, Optional

from ..paths import plugin_root

ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0
POLL_MS = 400


def event_name(ws: Path) -> str:
    key = hashlib.sha256(str(ws.resolve()).lower().encode("utf-8")).hexdigest()[:16]
    return f"Local\\ProfileWrap-show-{key}"


def labels(lang: str) -> dict:
    """The tray's words, from the same JSON files the window reads."""
    path = plugin_root() / "gui_assets" / "i18n" / ("ar.json" if lang == "ar" else "en.json")
    doc = json.loads(path.read_text("utf-8"))
    return {k: doc[f"tray.{k}"] for k in ("open", "quit", "hidden")}


class Resident:
    """A named event that marks "this workspace has a window". ``claim`` is False when another process holds it,
    and that process has been asked to show its window."""

    def __init__(self, ws: Path, kernel32: Any = None):
        self._k = kernel32 or _kernel32()
        self._name, self._handle = event_name(ws), None

    def claim(self) -> bool:
        handle = self._k.CreateEventW(None, False, False, self._name)
        if not handle:
            return True  # no event to share: open normally, only the "show the first one" comfort is lost
        if self._k.GetLastError() == ERROR_ALREADY_EXISTS:
            self._k.SetEvent(handle)
            self._k.CloseHandle(handle)
            return False
        self._handle = handle
        return True

    def asked(self, timeout_ms: int = POLL_MS) -> bool:
        return bool(self._handle) and self._k.WaitForSingleObject(self._handle, timeout_ms) == WAIT_OBJECT_0

    def release(self) -> None:
        if self._handle:
            self._k.CloseHandle(self._handle)
            self._handle = None


class _Kernel32:
    """The five calls above with real handle types; the last error is read from the call itself."""

    def __init__(self) -> None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.restype = ctypes.c_void_p
        k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        for fn in (k.SetEvent, k.CloseHandle):
            fn.argtypes = [ctypes.c_void_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.SetEvent, self.CloseHandle, self.WaitForSingleObject = k.SetEvent, k.CloseHandle, k.WaitForSingleObject
        self._create = k.CreateEventW

    def CreateEventW(self, *args: Any) -> Any:
        ctypes.set_last_error(0)
        return self._create(*args)

    def GetLastError(self) -> int:
        return ctypes.get_last_error()


def _kernel32() -> Any:
    return _Kernel32()


def supported() -> bool:
    return sys.platform == "win32"


class Tray:
    """Ties one pywebview window to a notification-area icon. ``icon`` is replaced in tests."""

    def __init__(self, window: Any, resident: Optional[Resident], quit_event: threading.Event, words: dict,
                 icon: Optional[Callable[..., Any]] = None):
        self._window, self._resident, self._quit, self._words = window, resident, quit_event, words
        self._make_icon, self._icon = icon or _NotifyIcon, None
        self._leaving = self._told = False

    def attach(self) -> None:
        self._window.events.shown += self._shown
        self._window.events.closing += self._closing
        self._window.events.closed += self._closed

    def _shown(self) -> None:
        if self._icon is not None or self._leaving:
            return
        try:
            self._icon = self._make_icon(self._window, self._words, self.show, self.quit)
        except Exception as exc:  # without an icon the window must still close for real
            print(f"profile-wrap gui: no tray icon ({type(exc).__name__}: {exc})", file=sys.stderr)
        threading.Thread(target=self._watch, daemon=True).start()

    def _closing(self) -> bool:
        """False keeps the window alive (pywebview cancels the close)."""
        if self._leaving or self._icon is None:
            return True
        self._window.hide()
        if not self._told:
            self._told = True
            self._icon.tell(self._words["hidden"])
        return False

    def _closed(self) -> None:
        self._leaving = True
        if self._icon is not None:
            self._icon.remove()
            self._icon = None

    def _watch(self) -> None:
        while not self._leaving:
            if self._quit.is_set():
                self.quit()
                return
            if self._resident is None:
                self._quit.wait(POLL_MS / 1000)
            elif self._resident.asked():
                self.show()

    def show(self) -> None:
        self._window.show()
        self._window.restore()

    def quit(self) -> None:
        self._leaving = True
        self._window.destroy()


class _NotifyIcon:
    """System.Windows.Forms.NotifyIcon, made and removed on the window's own thread."""

    def __init__(self, window: Any, words: dict, on_open: Callable[[], None], on_quit: Callable[[], None]):
        import clr  # pythonnet, which pywebview needs on Windows
        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        from System import Action
        from System.Drawing import Icon
        from System.Windows.Forms import ContextMenuStrip, MouseButtons, NotifyIcon, SystemInformation
        self._action, self._form = Action, window.native

        def build() -> None:
            ni, menu = NotifyIcon(), ContextMenuStrip()
            menu.Items.Add(words["open"]).Click += lambda *_: _off_thread(on_open)
            menu.Items.Add(words["quit"]).Click += lambda *_: _off_thread(on_quit)
            ni.Icon = Icon(str(plugin_root() / "gui_assets" / "app.ico"), SystemInformation.SmallIconSize)
            ni.Text, ni.ContextMenuStrip, ni.Visible = "Profile-Wrap", menu, True
            ni.MouseClick += lambda _s, e: _off_thread(on_open) if e.Button == MouseButtons.Left else None
            self._ni = ni
        self._run(build)

    def _run(self, fn: Callable[[], None]) -> None:
        if self._form.InvokeRequired:
            self._form.Invoke(self._action(fn))
        else:
            fn()

    def tell(self, text: str) -> None:
        from System.Windows.Forms import ToolTipIcon
        self._run(lambda: self._ni.ShowBalloonTip(4000, "Profile-Wrap", text, getattr(ToolTipIcon, "None")))

    def remove(self) -> None:
        self._ni.Visible = False
        self._ni.Dispose()


def _off_thread(fn: Callable[[], None]) -> None:
    """Menu clicks arrive on the window's thread; pywebview's show() and destroy() wait for that thread."""
    threading.Thread(target=fn, daemon=True).start()

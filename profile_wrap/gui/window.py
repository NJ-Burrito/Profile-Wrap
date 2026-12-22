"""Open the app: a pywebview window when pywebview and a web view are present, else the browser."""
from __future__ import annotations

import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any, Dict, Optional

from .. import config as config_mod
from .. import i18n, policy, selfupdate
from . import tray
from .server import GuiServer


def have_webview() -> bool:
    try:
        import webview  # noqa: F401  (optional dependency)
    except Exception:
        return False
    return True


class HostSwitch:
    """The hub's host switch (pywebview js_api): green serves the hub on 127.0.0.1, red stops the server and shows
    the copy on disk (data/hub), in the same window. Underscored attributes stay hidden from the page."""

    def __init__(self, ws: Path, server: Optional[GuiServer]):
        self._ws, self._server, self._window = ws, server, None
        self._lock = threading.Lock()

    def state(self) -> Dict[str, Any]:
        return {"online": self._server is not None, "port": self._server.port if self._server else 0}

    def toggle(self) -> Dict[str, Any]:
        with self._lock:
            if self._server is not None:
                from . import disk
                page = disk.write(self._server.app)   # written while the server still answers its own reads
                self._server.shutdown()
                self._server = None
                url = page.resolve().as_uri()
            else:
                self._server = _start(self._ws)
                url = self._server.launch_url
        if self._window is not None:
            self._window.load_url(url)
        return self.state()

    def close(self) -> None:
        with self._lock:
            if self._server is not None:
                self._server.shutdown()
                self._server = None


def _start(ws: Path) -> GuiServer:
    server = GuiServer(ws).start_background()
    server.app.update_enabled = True   # a real window: check GitHub for a newer release (optional, cached)
    return server


def _language(ws: Path) -> str:
    try:
        return i18n.normalize(config_mod.load(ws).get("board", {}).get("ui_language", "en"))
    except (config_mod.ConfigError, OSError, ValueError):
        return "en"


def run(ws: Path, *, force_browser: bool = False) -> int:
    resident = tray.Resident(ws) if tray.supported() and not force_browser and have_webview() else None
    if resident is not None and not resident.claim():
        print("Profile-Wrap is already open for this workspace; showing its window.", flush=True)
        return policy.EXIT_OK
    try:
        server = _start(ws)
    except (OSError, ValueError) as exc:
        if resident is not None:
            resident.release()
        print(f"profile-wrap gui: could not start the local server: {exc}", file=sys.stderr)
        return policy.EXIT_FAIL
    switch = HostSwitch(ws, server)
    try:
        if not force_browser and have_webview():
            import webview
            how = "closing the window hides it next to the clock; right-click its icon to quit" if resident else "close the window to stop it"
            print(f"Profile-Wrap app on {server.url} ({how})", flush=True)
            try:
                switch._window = webview.create_window("Profile-Wrap", server.opening_url, width=1180, height=800,
                                                       min_size=(760, 560), js_api=switch)
                switch._window.events.shown += selfupdate.report_open
                if resident is not None:
                    tray.Tray(switch._window, resident, server.app.quit, tray.labels(_language(ws))).attach()
                webview.start()
                return policy.EXIT_OK
            except Exception as exc:  # no WebView2 / WebKitGTK: fall back to the browser
                print(f"profile-wrap gui: no native window here ({type(exc).__name__}); using your browser.",
                      file=sys.stderr)
        elif not force_browser:
            print("profile-wrap gui: pywebview is not installed; using your browser. "
                  "For a native window: uv pip install pywebview", file=sys.stderr)
        print(f"Profile-Wrap app on {server.url}\nOpening your browser. Stop with Ctrl+C or the Quit button.",
              flush=True)
        webbrowser.open(server.launch_url)
        try:
            while not server.app.quit.wait(0.5):
                pass
        except KeyboardInterrupt:
            pass
        return policy.EXIT_OK
    finally:
        switch.close()
        if resident is not None:
            resident.release()

"""The hub on disk: a read-only copy of every screen, opened when the local server is switched off.

Written by the host switch just before the server stops, into ``data/hub/`` of the workspace (git-ignored).
A file:// page cannot fetch, so the answers of the read endpoints and both string tables travel inside each
page as ``window.PW_DISK``. No launch token is written: the copy cannot reach a server.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict

from ..board import security as board_security

HUB_REL = "data/hub"
READS = ("/api/home", "/api/board", "/api/providers", "/api/calendar", "/api/settings", "/api/update",
         "/api/connect")


def file_name(screen: str) -> str:
    return "index.html" if screen == "home" else f"{screen}.html"


def _fonts_css(app: Any) -> str:
    """The workspace fonts, pointed at the font files where they are (local only, never published)."""
    def local(m: "re.Match[str]") -> str:
        found = board_security.resolve_font(app.ws, m.group(1))
        return f'url("{Path(found[0]).resolve().as_uri()}")' if found else m.group(0)
    return re.sub(r'url\("/fonts/([^"/]+)"\)', local, app.fonts_css().decode("utf-8"))


def write(app: Any) -> Path:
    """Write every screen of the hub to disk and return the home page."""
    from .server import ASSET_TYPES, SCREENS, assets_dir
    out = Path(app.ws) / HUB_REL
    (out / "assets" / "i18n").mkdir(parents=True, exist_ok=True)
    for name in ASSET_TYPES:
        (out / "assets" / name).write_bytes((assets_dir() / name).read_bytes())
    (out / "assets" / "fonts.css").write_text(_fonts_css(app), encoding="utf-8")
    api: Dict[str, Any] = {}
    for path in READS:
        try:
            api[path] = {"running": False, "url": None} if path == "/api/board" else app.api_get(path)
        except Exception:  # one screen without data still opens; it shows its own error
            continue
    strings = {lang: json.loads((assets_dir() / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
               for lang in ("en", "ar")}
    data = json.dumps({"api": api, "i18n": strings}, ensure_ascii=False).replace("</", "<\\/")
    for screen in SCREENS.values():
        html = app.page(screen).decode("utf-8").replace(app.token, "")
        html = html.replace('"/assets/', '"assets/')
        for other in SCREENS.values():
            href = "/" if other == "home" else f"/{other}"
            html = html.replace(f'href="{href}?t="', f'href="{file_name(other)}"')
        html = html.replace('<script src="assets/gui.js"', f"<script>window.PW_DISK={data};</script>\n"
                                                          '<script src="assets/gui.js"', 1)
        (out / file_name(screen)).write_text(html, encoding="utf-8")
    return out / "index.html"

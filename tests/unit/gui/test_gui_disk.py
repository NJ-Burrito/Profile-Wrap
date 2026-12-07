"""The hub's copy on disk (data/hub): every screen, the reads inside the page, no launch token."""
from __future__ import annotations

import json
import re

from profile_wrap.gui import disk
from profile_wrap.gui.server import SCREENS, GuiServer
from profile_wrap.gui.window import HostSwitch


def test_disk_copy_has_every_screen_and_no_token(ws):
    server = GuiServer(ws)
    home = disk.write(server.app)
    out = home.parent
    assert home.name == "index.html" and out == ws / disk.HUB_REL
    for screen in SCREENS.values():
        html = (out / disk.file_name(screen)).read_text(encoding="utf-8")
        assert server.app.token not in html
        assert '"/assets/' not in html and "?t=" not in html
        assert 'href="board.html"' in html and 'href="index.html"' in html
        data = json.loads(re.search(r"window\.PW_DISK=(.*?);</script>", html, re.S).group(1))
        assert "/api/home" in data["api"] and data["i18n"]["ar"]
    assert (out / "assets" / "gui.js").is_file() and (out / "assets" / "i18n" / "ar.json").is_file()
    server.httpd.server_close()


def test_switch_goes_to_disk_and_back(ws):
    loaded = []

    class Win:
        def load_url(self, url):
            loaded.append(url)

    switch = HostSwitch(ws, GuiServer(ws).start_background())
    switch._window = Win()
    assert switch.toggle() == {"online": False, "port": 0}
    assert loaded[-1].startswith("file:") and loaded[-1].endswith("/data/hub/index.html")
    st = switch.toggle()
    assert st["online"] and loaded[-1].startswith(f"http://127.0.0.1:{st['port']}/?t=")
    switch.close()
    assert switch.state()["online"] is False

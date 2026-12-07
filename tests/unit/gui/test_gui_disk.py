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


def test_home_lists_this_weeks_posts_and_the_latest_comments(ws, tmp_path):
    import datetime as dt
    from profile_wrap.gui import logic
    now = dt.datetime(2026, 12, 7, 9, 0, tzinfo=dt.timezone.utc)
    for slug, when, status in (("2026-12-07-a", "2026-12-07T17:00:00+03:00", "queued"),
                               ("2026-12-08-b", "2026-12-08T15:00:00+03:00", "queued"),
                               ("2026-11-01-old", "2026-11-01T10:00:00+03:00", "queued")):
        d = ws / "drafts" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps({"slug": slug, "title": slug, "status": status, "scheduled_at": when}))
    (ws / "published").mkdir(exist_ok=True)
    (ws / "published" / "ledger.jsonl").write_text(
        json.dumps({"slug": "2026-12-07-a", "state": "posted", "url": "https://www.linkedin.com/feed/update/x"}) + "\n")
    log = tmp_path / "comments.jsonl"
    log.write_text("\n".join(json.dumps({"at": f"2026-12-0{i}T11:00:00+03:00", "author": f"P{i}", "url": "u", "text": f"t{i}"})
                             for i in range(1, 4)) + "\nnot json\n", encoding="utf-8")
    out = logic.activity(ws, {"engagement": {"comments_log": str(log)}}, now=now, max_comments=2)
    assert [(p["slug"], p["state"]) for p in out["week_posts"]] == [("2026-12-07-a", "posted"), ("2026-12-08-b", "queued")]
    assert out["week_posts"][0]["url"].startswith("https://www.linkedin.com/")
    assert [c["author"] for c in out["comments"]] == ["P3", "P2"]
    assert logic.activity(ws, {}, now=now)["comments"] == []


def test_author_falls_back_to_the_name_in_the_post_link():
    from profile_wrap.gui.logic import _author
    assert _author("Raj", "x") == "Raj"
    assert _author("18 comments", "https://www.linkedin.com/posts/zaid-omary_i-got-activity-1") == "Zaid Omary"
    assert _author(None, "https://www.linkedin.com/posts/raj-uppadhyay-13335329_scalable") == "Raj Uppadhyay"
    assert _author(None, "https://www.linkedin.com/feed/update/x") is None

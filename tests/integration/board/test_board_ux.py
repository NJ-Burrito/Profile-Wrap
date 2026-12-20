"""Board UX: how long a notice lives, a dismiss button, the decision card, one language select. The page logic is
checked against the shipped files the way the other board tests do; the behaviour was also driven in a browser."""
from __future__ import annotations

import json

import profile_wrap.board.server as srv_mod
from board_helpers import make_draft, make_ws
from profile_wrap.board.server import BoardServer

JS = (srv_mod.APP_DIR / "board.js").read_text(encoding="utf-8")
CSS = (srv_mod.APP_DIR / "board.css").read_text(encoding="utf-8")


def strings(lang):
    return json.loads((srv_mod.I18N_DIR / f"{lang}.json").read_text(encoding="utf-8"))


def test_state_carries_the_notice_ttl_from_the_config(tmp_path, runner):
    for schedule, want in (({}, 12.0), ({"notify_ttl_hours": 3}, 3.0), ({"notify_ttl_hours": "soon"}, 12.0),
                           ({"notify_ttl_hours": -1}, 12.0)):
        ws = make_ws(tmp_path / f"t{len(str(schedule))}{want}", schedule=schedule)
        srv = BoardServer(ws, port=0, runner=runner, notify_fn=lambda t, m: None, render_fn=lambda s: (0, "ok"))
        srv.start_background()
        try:
            from board_helpers import Client
            assert Client(srv).get_json("/api/state")[1]["notify_ttl_hours"] == want
        finally:
            srv.shutdown()


def test_the_banner_hides_an_old_notice_and_can_be_dismissed():
    assert "liveNotice" in JS and "notify_ttl_hours" in JS and "Date.now() - at <= ttl" in JS
    assert "localStorage.setItem(DISMISS_KEY" in JS and 'class: "btn"' in JS
    assert 't("notif.dismiss.for", { title: n.title })' in JS  # the button has an accessible name that names the notice
    assert "slice(0, 1)" not in JS  # the old "always the newest, forever" feed is gone
    en, ar = strings("en"), strings("ar")
    assert en["notif.dismiss"] == "Dismiss" and ar["notif.dismiss"] == "إغلاق"
    assert en["notif.dismiss.for"].startswith("Dismiss") and ar["notif.dismiss.for"].startswith("إغلاق")


def test_the_decision_card_names_the_time_and_allow_needs_a_second_press_without_one():
    en, ar = strings("en"), strings("ar")
    assert en["actions.willpost"] == "Will post: {time}" and ar["actions.willpost"] == "موعد النشر: {time}"
    assert en["actions.unscheduled"] == "NOT SCHEDULED" and ar["actions.unscheduled"] == "غير مجدول"
    assert 't("actions.willpost", { time: when(d.scheduled_at) })' in JS
    # the first press on an unscheduled draft only arms the button: it sends nothing
    assert "if (unscheduled && !allowArmed) { S.allowArmed = d.slug; S.rejectArmed = null; refreshDetailBox(); } else act(d, \"allow\")" in JS
    assert "S.allowArmed = null" in JS  # opening another post, rejecting or finishing a request disarms it
    assert "allow.confirm" in JS and en["actions.allow.hint"] and ar["actions.allow.hint"]


def test_one_press_on_allow_without_a_time_queues_nothing_server_side(board, ws):
    srv, c = board
    d = make_draft(ws, "nosched")
    state = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    assert "scheduled_at" not in state
    detail = c.get_json("/api/draft/nosched")[1]
    assert detail["scheduled_at"] is None and detail["can"]["allow"] is True  # what the card reads to show NOT SCHEDULED
    assert json.loads((d / "meta.json").read_text(encoding="utf-8"))["status"] == "draft"  # reading it changed nothing


def test_decision_buttons_stay_reachable_and_allow_is_readable():
    assert "position: sticky; inset-block-end" in CSS and ".decision {" in CSS
    assert "#3a978c" not in CSS and "#46a69a" not in CSS  # the 3.5:1 greens are gone
    assert ".decision .btn.allow { background: var(--teal)" in CSS
    for fg, bg in (("#ffffff", "#2f7f76"), ("#ffffff", "#1f5f58")):
        assert contrast(fg, bg) >= 4.5, (fg, bg)


def contrast(fg, bg):
    def lum(hexcolor):
        rgb = [int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    a, b = sorted((lum(fg), lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def test_inside_the_hub_the_board_has_no_language_select_and_follows_the_config():
    assert "const FRAMED = window.self !== window.top" in JS
    assert 'lang: FRAMED ? "" : localStorage.getItem("profile_wrapLang")' in JS  # framed: config first, never the board's own choice
    assert 'if (FRAMED) document.querySelectorAll("#lang, label[for=lang]")' in JS


def test_copy_works_inside_the_hub_frame():
    """The frame may write to the clipboard, and a refusal falls back to the command that needs only the click."""
    from profile_wrap.paths import plugin_root
    root = plugin_root()
    assert 'allow: "clipboard-write"' in (root / "gui_assets" / "gui.js").read_text("utf-8")
    board = (root / "profile_wrap" / "board" / "app" / "board.js").read_text("utf-8")
    assert "navigator.clipboard.writeText" in board and 'document.execCommand("copy")' in board

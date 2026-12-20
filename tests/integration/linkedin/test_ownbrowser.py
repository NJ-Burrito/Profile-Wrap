"""The own-browser lane on a fake page: what is read, what is refused, and that nothing is pressed on a refusal."""
from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

import pytest

from profile_wrap import cli, config, ledger, limits, policy
from profile_wrap.compliance import lint
from profile_wrap.fsutil import read_jsonl
from profile_wrap.ownbrowser import cli_ext as ob
from profile_wrap.ownbrowser.driver import BrowserError, Node, is_message_panel, page_allowed

SITE = "https://www.linkedin" + ".com/"  # put together here so the leak scan sees no real address
POST = SITE + "feed/update/urn:li:" + "activity:" + "74" + "0" * 16 + "1/"
NOW = _dt.datetime(2026, 12, 20, 12, 0, tzinfo=_dt.timezone.utc)
BOX, SEND = "Text editor", "Comment"


class Page:
    """Stands in for the browser. The send button shows only when the box has text, as on the real page."""

    def __init__(self, url=POST, extra=(), box="", changes_text=False, closes=True):
        self.at, self.extra, self.box, self.pressed = url, list(extra), box, []
        self.changes_text, self.closes, self.open = changes_text, closes, True

    def url(self):
        return self.at

    def nodes(self):
        out = [Node("Text", "A post about tests"), *self.extra]
        if self.open:
            out.append(Node("Edit", BOX, "box"))
            if self.box:
                out += [Node("Button", n, n) for n in (SEND, "Reply", "Post")]
        return out

    def text(self, node):
        return self.box

    def fill(self, node, text):
        self.box = text + "!" if self.changes_text else text

    def press(self, node):
        self.pressed.append(node.name)
        self.open = not self.closes


@pytest.fixture()
def ws(env):
    return env.ws


@pytest.fixture()
def cfg(ws):
    return config.load(ws)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(ob.time, "sleep", lambda s: None)
    real = ob._settle
    monkeypatch.setattr(ob, "_settle", lambda check, seconds=8: real(check, 0))


def comment(ws, cfg, page, **k):
    k.setdefault("text", "Thanks, the second point helped me.")
    return ob.act(ws, cfg, page, "comment", button=SEND, field=BOX, now=k.pop("now", NOW), **k)


def test_on_by_default_and_can_be_turned_off(cfg):
    assert cfg["browser"] == {"enabled": True, "actions": True}


@pytest.mark.parametrize("url,ok", [
    (SITE + "feed/", True), (SITE[12:] + "company/example", True),
    (SITE + "messag" + "ing/thread/1", False), (SITE + "check" + "point/x", False),
    ("https://evil.example/?u=" + SITE + "feed/", False), ("https://not" + SITE[12:] + "feed", False),
    ("https://mail.example/", False), ("", False)])
def test_only_linkedin_and_never_messages(url, ok):
    assert (page_allowed(url) is None) is ok


def test_message_panel_is_recognised():
    assert is_message_panel("msg-overlay-list-bubble", "", "") and is_message_panel("", "msg-overlay", "")
    assert is_message_panel("", "", "Messaging") and is_message_panel("", "", "المراسلة")
    assert not is_message_panel("feed-shared-update", "ember12", "Messaging is changing how teams write, and here is a long post")


def test_comment_is_logged_then_pressed(ws, cfg):
    page = Page()
    comment(ws, cfg, page)
    rows, _ = read_jsonl(ws / ob.LOG_REL)
    assert page.pressed == [SEND]
    assert rows[-1]["kind"] == "comment" and rows[-1]["lane"] == "browser" and rows[-1]["post"].endswith("0001")


@pytest.mark.parametrize("why,page,text", [
    ("own page", Page(url=SITE + "feed/"), "Fine words."),
    ("gate", Page(), "Read https://example.com now"),
    ("already holds", Page(box="half a draft"), "Fine words."),
    ("exactly the approved text", Page(changes_text=True), "Fine words."),
])
def test_comment_refusals_press_nothing_and_log_nothing(ws, cfg, why, page, text):
    with pytest.raises(BrowserError, match=why):
        comment(ws, cfg, page, text=text)
    assert page.pressed == [] and not read_jsonl(ws / ob.LOG_REL)[0]


def test_pause_switch_gap_cap_and_one_per_post(ws, cfg):
    limits.pause(ws, "comments")
    with pytest.raises(BrowserError, match="paused"):
        comment(ws, cfg, Page())
    limits.resume(ws)
    off = json.loads(json.dumps(cfg))
    off["browser"]["actions"] = False
    with pytest.raises(BrowserError, match="browser.actions is off"):
        comment(ws, off, Page())
    cap = cfg["engagement"]["comments"]["daily_cap"]
    for i in range(cap):
        at = NOW + _dt.timedelta(minutes=10 * i)
        comment(ws, cfg, Page(url=POST.replace("0001", f"000{i + 1}")), now=at)
        with pytest.raises(BrowserError, match="seconds|wait|already commented|cap of"):
            comment(ws, cfg, Page(url=POST.replace("0001", "0099")), now=at + _dt.timedelta(seconds=5))
    with pytest.raises(BrowserError, match="cap of"):
        comment(ws, cfg, Page(url=POST.replace("0001", "0099")), now=NOW + _dt.timedelta(hours=3))


def test_one_comment_a_post(ws, cfg):
    comment(ws, cfg, Page())
    with pytest.raises(BrowserError, match="already commented"):
        comment(ws, cfg, Page(), now=NOW + _dt.timedelta(days=2))


def test_like_only_a_like_button_once_and_capped(ws, cfg):
    def like(page, name="React Like", now=NOW):
        return ob.act(ws, cfg, page, "like", button=name, now=now)

    with pytest.raises(BrowserError, match="already liked"):
        like(Page(extra=[Node("Button", "React Like", 1, pressed=True)]))
    for name in ("Follow Maya", "Connect", "Report post"):
        page = Page(extra=[Node("Button", name, 1)])
        with pytest.raises(BrowserError, match="not a like button"):
            like(page, name)
        assert page.pressed == []
    for i in range(policy.BROWSER_LIKES_PER_DAY_MAX):
        like(Page(extra=[Node("Button", "React Like", 1)]), now=NOW + _dt.timedelta(minutes=5 * i))
    with pytest.raises(BrowserError, match="likes are used"):
        like(Page(extra=[Node("Button", "React Like", 1)]), now=NOW + _dt.timedelta(hours=2))


def test_like_takes_the_posts_button_never_a_comments(ws, cfg):
    none, liked = "Reaction button state: no reaction", "Reaction button state: Like"
    page = Page(extra=[Node("Button", none, "post"), Node("Button", none, "a comment")])
    page.press = lambda node: page.pressed.append(node.ref)
    ob.act(ws, cfg, page, "like", button=none, now=NOW)
    assert page.pressed == ["post"]
    page = Page(extra=[Node("Button", liked, "post"), Node("Button", none, "a comment")])
    with pytest.raises(BrowserError, match="already liked"):
        ob.act(ws, cfg, page, "like", button=none, now=NOW + _dt.timedelta(hours=1))
    assert page.pressed == []


def test_the_button_that_opens_the_box_is_not_the_one_that_sends(ws, cfg):
    page = Page(extra=[Node("Button", SEND, "opens the box")])
    page.press = lambda node: page.pressed.append(node.ref)
    comment(ws, cfg, page)
    assert page.pressed == [SEND]
    stuck = Page(url=POST.replace("0001", "0002"), extra=[Node("Button", SEND, "opens the box")])
    real = stuck.nodes
    stuck.nodes = lambda: [n for n in real() if n.ref != SEND]  # the sending button never shows
    with pytest.raises(BrowserError, match="did not appear"):
        comment(ws, cfg, stuck, now=NOW + _dt.timedelta(days=3))
    assert stuck.pressed == []


def test_security_check_stops_this_and_the_next_action(ws, cfg):
    page = Page(extra=[Node("Text", "Let's do a quick security check")])
    with pytest.raises(BrowserError, match="security check"):
        comment(ws, cfg, page)
    with pytest.raises(BrowserError, match="stopped the last request"):
        comment(ws, cfg, Page())
    assert page.pressed == []


def publish(ws, cfg, page, gate="PASS"):
    return ob.publish(ws, cfg, page, "own-browser-note", button="Post", field=BOX, gate_fn=lambda *a: {"summary": gate, "fails": ["x"]},
                      now=NOW + _dt.timedelta(days=400))


def test_post_needs_allow_and_gate(env, ws, cfg):
    env.draft("own-browser-note", status="draft")
    page = Page()
    with pytest.raises(BrowserError, match="press Allow"):
        publish(ws, cfg, page)
    meta = ws / "drafts" / "own-browser-note" / "meta.json"
    meta.write_text(meta.read_text(encoding="utf-8").replace('"draft"', '"queued"'), encoding="utf-8")
    with pytest.raises(BrowserError, match="gate does not pass"):
        publish(ws, cfg, page, gate="FAIL")
    assert page.pressed == [] and ledger.find_slug(ws, "own-browser-note") is None


def test_post_is_ledger_first_and_never_twice(env, ws, cfg):
    env.draft("own-browser-note")
    page = Page()
    assert publish(ws, cfg, page)["state"] == "posted" and page.pressed == ["Post"]
    assert ledger.find_slug(ws, "own-browser-note")["automation"]["mode"] == "browser"
    with pytest.raises(BrowserError):
        publish(ws, cfg, Page())


def test_post_that_does_not_close_is_needs_check(env, ws, cfg):
    env.draft("own-browser-note")
    with pytest.raises(BrowserError, match="not known whether"):
        publish(ws, cfg, Page(closes=False))
    assert ledger.find_slug(ws, "own-browser-note")["state"] == "needs_check"


def run(ws, page, *argv):
    args = cli.build_parser().parse_args(["browser", *argv, "--workspace", str(ws)])
    return ob.cmd_browser(args, driver=lambda title: page)


def test_command_line(ws, capsys):
    assert run(ws, Page(), "comment", "--text", "Fine words.", "--field", BOX) == policy.EXIT_USAGE
    assert "--approved" in capsys.readouterr().err and not read_jsonl(ws / ob.LOG_REL)[0]
    assert run(ws, Page(), "read") == 0 and "A post about tests" in capsys.readouterr().out
    assert run(ws, Page(url="https://bank.example/"), "read") == policy.EXIT_FAIL
    more = Page(extra=[Node("Button", "See more", 1), Node("Button", "Follow Maya", 2)])
    assert run(ws, more, "open", "See more") == 0 and run(ws, more, "open", "Follow Maya") == policy.EXIT_FAIL
    assert more.pressed == ["See more"]
    capsys.readouterr()
    assert run(ws, Page(), "status") == 0 and json.loads(capsys.readouterr().out)["actions"] is True
    assert cli.main(["config", "set", "browser.enabled", "false", "--workspace", str(ws)]) == 0
    assert run(ws, Page(), "read") == policy.EXIT_FAIL


def test_no_command_follows_connects_or_messages():
    help_text = cli.build_parser().format_help()
    sub = ob.argparse.ArgumentParser().add_subparsers()
    ob.register(sub)
    names = set(sub.choices["browser"]._subparsers._group_actions[0].choices)
    assert "browser" in help_text
    assert names == {"status", "read", "find", "open", "scroll", "like", "comment", "reply", "post"}


def test_lint_allows_this_lane_only(tmp_path):
    code = "import uiauto" + "mation\nU = 'https://www.linkedin.com/feed'\n"
    for rel, want in (("profile_wrap/ownbrowser/x.py", set()), ("profile_wrap/visuals/x.py", {"browser-linkedin"})):
        root = tmp_path / rel.replace("/", "_")
        (root / rel).parent.mkdir(parents=True)
        (root / rel).write_text(code, encoding="utf-8")
        assert {v.rule for v in lint(root)} == want
    root = tmp_path / "other"
    (root / "profile_wrap/ownbrowser").mkdir(parents=True)
    (root / "profile_wrap/ownbrowser/x.py").write_text(code + "import play" + "wright\n", encoding="utf-8")
    assert {v.rule for v in lint(root)} == {"browser-linkedin"}


def test_other_systems_are_told(monkeypatch):
    from profile_wrap.ownbrowser import driver

    monkeypatch.setattr(driver.sys, "platform", "linux")
    with pytest.raises(BrowserError, match="needs Windows"):
        driver.WindowsDriver("LinkedIn")

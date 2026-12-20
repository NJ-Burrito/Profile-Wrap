"""``profile-wrap browser``: read LinkedIn in your own open browser, and like, comment, reply or post in it.

Reading is free. Every action needs ``--approved`` (you said yes to that one action), and passes the pause
flag, the stop after a refusal, the daily caps and the gap between actions first. An action is written to
``published/comments.jsonl`` or the post ledger before the button is pressed. Following, connecting,
inviting and private messages have no command.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .. import config as config_mod
from .. import ledger, limits, policy
from ..fsutil import append_jsonl, read_jsonl
from .driver import BrowserError, Node, WindowsDriver, page_allowed

LOG_REL = Path("published") / "comments.jsonl"  # shared with the API lane, so one cap covers both
POST_PAGE = re.compile(r"linkedin\.com/(?:feed/update/|posts/)[^?#]*?(\d{10,})", re.I)
CHECKS = re.compile(
    r"captcha|i'?m not a robot|verify (?:you are|you'?re) (?:a )?human|security (?:check|verification)|unusual activity|"
    r"confirm (?:it'?s|that it'?s) you|temporarily restricted|try again later|لست (?:برنامج )?روبوت|تحقق أمني", re.I)
MOVE = re.compile(r"^(?:show|see|view|load|read) (?:more|less|all|older|newer|previous|next)\b|^…? ?(?:more|see more)$|"
                  r"^(?:next|previous|back|close|search|expand|collapse|\d* ?comments?)$|^page \d+$|"
                  r"^(?:المزيد|عرض المزيد|عرض الكل|التالي|السابق|رجوع|إغلاق|بحث)$", re.I)
LIKE = re.compile(r"^(?:react )?like\b|^أعجبني|^إعجاب", re.I)
REACTION = re.compile(r"^reaction button state:\s*(.+)$", re.I)  # LinkedIn's own name for it, read 2026-12-20
SENDS = {"comment": re.compile(r"^(?:comment|post|تعليق|نشر)$", re.I),
         "reply": re.compile(r"^(?:reply|رد)$", re.I),
         "post": re.compile(r"^(?:post|نشر)$", re.I)}
RISK = ("LinkedIn's User Agreement bars unauthorized automated methods, including for comments and likes. It may "
        "limit or close your account. Turn this off with: profile-wrap config set browser.actions false")


def _checked_nodes(drv: Any, ws: Path) -> List[Node]:
    why = page_allowed(drv.url())
    if why:
        raise BrowserError(why)
    nodes = drv.nodes()
    hit = next((n.name for n in nodes if len(n.name) < 120 and CHECKS.search(n.name)), None)
    if hit:
        from ..linkedin import post

        post.write_stop(ws, "security check in the browser", 24 * 3600)
        raise BrowserError(f"LinkedIn shows a security check ({hit}); answer it yourself. Actions stop for 24 hours.")
    return nodes


def _one(nodes: List[Node], name: str, kinds: Optional[tuple] = None) -> Node:
    hits = [n for n in nodes if n.kind != "Text" and n.name.strip().lower() == name.strip().lower()
            and (kinds is None or n.kind in kinds)]
    if len(hits) != 1:
        raise BrowserError(f"{len(hits)} controls are named {name!r}; look with 'profile-wrap browser find'")
    return hits[0]


def _send_button(nodes: List[Node], field: str, name: str, before: Optional[int] = None) -> Node:
    """The first button called ``name`` after the box. The page has others with that name: one above that only
    opens the box, and one under every comment. ``before`` is how many there were until the text was in."""
    at = max((i for i, n in enumerate(nodes) if n.kind != "Text" and n.name == field), default=-1)
    hits = [n for n in nodes[at + 1:] if n.kind == "Button" and n.name.strip().lower() == name.strip().lower()]
    if at < 0 or not hits or (before is not None and len(hits) <= before):
        raise BrowserError(f"the {name!r} button that sends did not appear after the box; nothing was sent")
    return hits[0]


def _count_after(nodes: List[Node], field: str, name: str) -> int:
    at = max((i for i, n in enumerate(nodes) if n.kind != "Text" and n.name == field), default=-1)
    return sum(1 for n in nodes[at + 1:] if n.kind == "Button" and n.name.strip().lower() == name.strip().lower())


def _like_button(nodes: List[Node], name: str) -> Node:
    state = REACTION.match(name.strip())
    if not state:
        target = _one(nodes, name)
        if not LIKE.search(target.name.strip()):
            raise BrowserError(f"{name!r} is not a like button")
    else:  # the first one on the page is the post's; the rest belong to comments
        target = next((n for n in nodes if n.kind == "Button" and REACTION.match(n.name.strip())), None)  # type: ignore[assignment]
        if target is None:
            raise BrowserError("no reaction button on this page")
        if REACTION.match(target.name.strip()).group(1).strip().lower() != "no reaction":  # type: ignore[union-attr]
            raise BrowserError("this post is already liked; pressing again would remove the like")
    if target.pressed:
        raise BrowserError("this post is already liked; pressing again would remove the like")
    return target


def rows_today(ws: Path, kinds: tuple, now: Optional[_dt.datetime] = None) -> int:
    rows, _bad = read_jsonl(Path(ws) / LOG_REL)
    today = (now or _dt.datetime.now()).date().isoformat()
    return sum(1 for r in rows if str(r.get("at", ""))[:10] == today and str(r.get("kind", "comment")) in kinds)


def action_problem(ws: Path, cfg: Dict[str, Any], kind: str, post_id: str, now: Optional[_dt.datetime] = None) -> Optional[str]:
    """Why a like, comment or reply may not happen now, or None."""
    from ..linkedin import post

    if not cfg["browser"]["actions"]:
        return "browser.actions is off in this workspace"
    if limits.is_paused(ws, "comments"):
        return "comments are paused (profile-wrap resume to continue)"
    stop = post.stop_active(ws)
    if stop:
        return stop
    now = now or _dt.datetime.now().astimezone()
    rows, _bad = read_jsonl(ws / LOG_REL)
    if kind == "like":
        if rows_today(ws, ("like",), now) >= policy.BROWSER_LIKES_PER_DAY_MAX:
            return f"today's {policy.BROWSER_LIKES_PER_DAY_MAX} likes are used"
    else:
        cap = min(int(cfg["engagement"]["comments"]["daily_cap"]), policy.COMMENTS_REPLIES_PER_DAY_MAX)
        if rows_today(ws, ("comment", "reply", "first_comment"), now) >= cap:
            return f"today's cap of {cap} comments and replies is used"
        if kind == "comment" and sum(1 for r in rows if r.get("kind") == "comment"
                                     and post_id in str(r.get("post", ""))) >= policy.COMMENTS_PER_POST:
            return "you already commented on this post; one comment a post"
    floor = max(policy.ACTION_GAP_SECONDS_FLOOR, int(cfg["engagement"]["comments"]["gap_seconds"][0]))
    for r in reversed(rows):
        try:
            age = (now - _dt.datetime.fromisoformat(str(r.get("at")))).total_seconds()
        except (TypeError, ValueError):
            continue
        return f"the last action was {age:.0f} s ago; wait {floor - age:.0f} s" if age < floor else None
    return None


def _settle(check: Callable[[], bool], seconds: float = 8) -> bool:
    end = time.time() + seconds
    while True:
        if check():
            return True
        if time.time() > end:
            return False
        time.sleep(.3)


def act(ws: Path, cfg: Dict[str, Any], drv: Any, kind: str, *, button: str, field: str = "", text: str = "",
        now: Optional[_dt.datetime] = None) -> Dict[str, Any]:
    """Like, comment or reply on the post whose own page is open. Raises ``BrowserError`` and presses nothing on a refusal."""
    found = POST_PAGE.search(drv.url())
    if not found:
        raise BrowserError("open the post's own page first (its time stamp links to it), so the action lands on that post")
    post_id = found.group(1)
    problem = action_problem(ws, cfg, kind, post_id, now)
    if problem:
        raise BrowserError(problem)
    nodes = _checked_nodes(drv, ws)
    if kind == "like":
        target = _like_button(nodes, button)
    else:
        from ..gate import check_text

        if not text.strip():
            raise BrowserError(f"give the {kind} with --text")
        fails = [f for f in check_text(text, kind, ws).get("fails", [])]
        if fails:
            raise BrowserError("the text does not pass the gate: " + "; ".join(str(f) for f in fails[:3]))
        box = _one(nodes, field, ("Edit", "Group", "Document"))
        if drv.text(box).strip() not in ("", text.strip()):
            raise BrowserError(f"{field!r} already holds other text; clear it first")
        if not SENDS[kind].search(button.strip()):
            raise BrowserError(f"{button!r} is not a {kind} button")
        had = None if drv.text(box).strip() else _count_after(nodes, field, button)
        drv.fill(box, text)
        time.sleep(.5)
        target = _send_button(_checked_nodes(drv, ws), field, button, had)  # it appears once the box has text
        if drv.text(box).strip() != text.strip():
            raise BrowserError("the box does not hold exactly the approved text; nothing was sent")
    row = {"at": (now or _dt.datetime.now().astimezone()).isoformat(timespec="seconds"), "post": f"urn:li:activity:{post_id}",
           "comment": None, "kind": kind, "lane": "browser", "text": text}
    append_jsonl(ws / LOG_REL, row)  # before the press: a crash counts as used, never as a second try
    drv.press(target)
    return row


def publish(ws: Path, cfg: Dict[str, Any], drv: Any, slug: str, *, button: str, field: str,
            gate_fn: Optional[Callable[..., Dict[str, Any]]] = None, now: Optional[_dt.datetime] = None) -> Dict[str, Any]:
    """Post one allowed text draft through the open 'Start a post' box. Ledger first, like the API lane."""
    from ..linkedin import post
    from ..locks import FileLock

    if not cfg["browser"]["actions"]:
        raise BrowserError("browser.actions is off in this workspace")
    if limits.is_paused(ws, "posting"):
        raise BrowserError("posting is paused (profile-wrap resume to continue)")
    with FileLock(ws / post.LOCK_REL, stale_after=1800):
        draft = post.load_draft(ws, slug)
        if draft.meta.get("status") != "queued":
            raise BrowserError(f"draft status is '{draft.meta.get('status')}', not 'queued': press Allow on the board first")
        if draft.kind != "text":
            raise BrowserError("the browser lane posts text only; use 'profile-wrap post' or copy mode for media")
        have = ledger.find_slug(ws, slug)
        if have is not None and have.get("state") != "failed":
            raise BrowserError(f"'{slug}' is already in the ledger ({have.get('state')}); one draft, one post")
        problem = post.gap_problem(ws, cfg, now) or post.stop_active(ws)
        if problem:
            raise BrowserError(problem)
        gate = (gate_fn or post.default_gate)(slug, ws, True)
        if gate.get("summary") != "PASS":
            raise BrowserError("the gate does not pass: " + "; ".join(str(f) for f in (gate.get("fails") or [])[:3]))
        if not SENDS["post"].search(button.strip()):
            raise BrowserError(f"{button!r} is not the Post button")
        box = _one(_checked_nodes(drv, ws), field, ("Edit", "Group", "Document"))
        if drv.text(box).strip() not in ("", draft.caption.strip()):
            raise BrowserError(f"{field!r} already holds other text; clear it first")
        drv.fill(box, draft.caption)
        time.sleep(.5)
        target = _send_button(_checked_nodes(drv, ws), field, button)
        if drv.text(box).strip() != draft.caption.strip():
            raise BrowserError("the box does not hold exactly the allowed text; nothing was posted")
        key = ledger.new_key(slug)
        row: Dict[str, Any] = {
            "slug": slug, "state": "pending", "idempotency_key": key, "started_at": ledger.now_iso(),
            "format": draft.kind, "lang": draft.meta.get("lang", "en"), "pillar": str(draft.meta.get("pillar", "")),
            "title": str(draft.meta.get("title", slug)), "automation": {"mode": "browser", "by": "user"}}
        ledger.append(ws, row)
        drv.press(target)
        if not _settle(lambda: not any(n.ref is box.ref or n.name == field for n in drv.nodes())):
            post._meta_set(ws / "drafts" / slug, status="needs_check")
            ledger.update(ws, key, state="needs_check")
            raise BrowserError("the post box did not close, so it is not known whether it went out. Look on LinkedIn, then "
                               f"run 'profile-wrap post {slug} --resolve --posted' or '--not-posted'")
        done = ledger.update(ws, key, state="posted", posted_at=ledger.now_iso())
        post._meta_set(ws / "drafts" / slug, status="posted")
        return done


def page_text(nodes: List[Node]) -> List[str]:
    out: List[str] = []
    last = None
    for n in nodes:
        name = re.sub(r"\s+", " ", n.name).strip()
        if not name or (n.kind == "Text" and name == last):
            continue
        last = name
        out.append(f"[{name}]" if n.kind == "Button" else name)
    return out


def cmd_browser(args: argparse.Namespace, driver: Callable[[str], Any] = WindowsDriver) -> int:
    from ..cli import resolve_workspace

    ws = resolve_workspace(args)
    cfg = config_mod.load(ws)
    cmd = args.browser_cmd
    if cmd == "status":
        cap = min(int(cfg["engagement"]["comments"]["daily_cap"]), policy.COMMENTS_REPLIES_PER_DAY_MAX)
        info = {"reading": cfg["browser"]["enabled"], "actions": cfg["browser"]["enabled"] and cfg["browser"]["actions"],
                "comments_today": rows_today(ws, ("comment", "reply", "first_comment")), "comments_cap": cap,
                "likes_today": rows_today(ws, ("like",)), "likes_cap": policy.BROWSER_LIKES_PER_DAY_MAX, "risk": RISK}
        print(json.dumps(info, indent=2))
        return policy.EXIT_OK
    if not cfg["browser"]["enabled"]:
        print("REFUSED browser.enabled is off in this workspace", file=sys.stderr)
        return policy.EXIT_FAIL
    acting = cmd in ("like", "comment", "reply", "post")
    if acting and not args.approved:
        print(f"REFUSED a {cmd} needs the owner's yes to this exact one. Show them the post and the text, then repeat with "
              f"--approved.\n{RISK}", file=sys.stderr)
        return policy.EXIT_USAGE
    try:
        drv = driver(args.title)
        if acting:
            if cmd == "post":
                publish(ws, cfg, drv, args.slug, button=args.button, field=args.field)
            else:
                act(ws, cfg, drv, cmd, button=args.button, field=getattr(args, "field", ""), text=getattr(args, "text", ""))
            print(f"{cmd}: pressed {args.button!r}. Read the page again to see that it shows.")
        elif cmd == "read":
            lines = page_text(_checked_nodes(drv, ws))
            print("\n".join(lines[:args.max]))
            if len(lines) > args.max:
                print(f"... {len(lines) - args.max} more lines; use --max")
        elif cmd == "find":
            hits = [f"{n.kind}: {n.name[:160]}" for n in _checked_nodes(drv, ws) if args.words.lower() in n.name.lower()]
            print("\n".join(dict.fromkeys(hits)) or "nothing")
        elif cmd == "open":
            node = _one(_checked_nodes(drv, ws), args.name)
            if not (MOVE.search(node.name.strip()) or node.kind in ("TabItem",)):
                raise BrowserError(f"{args.name!r} may do more than move around the page; only the owner presses it")
            drv.press(node)
            print(f"opened {args.name!r}")
        elif cmd == "scroll":
            _checked_nodes(drv, ws)
            print(f"at {drv.scroll(args.pages):.0f}%")
    except (BrowserError, ledger.LedgerError, OSError, ValueError) as exc:
        print(f"REFUSED {exc}", file=sys.stderr)
        return policy.EXIT_FAIL
    return policy.EXIT_OK


def register(subparsers: Any) -> None:
    p = subparsers.add_parser("browser", help="read LinkedIn in your own open browser; like, comment, reply or post on your yes")
    sub = p.add_subparsers(dest="browser_cmd", required=True)

    def add(name: str, text: str, *, act_button: Optional[str] = None, field: Optional[str] = None) -> argparse.ArgumentParser:
        q = sub.add_parser(name, help=text)
        q.add_argument("--workspace", help="workspace folder")
        q.add_argument("--title", default="LinkedIn", help="part of the tab's title (default: LinkedIn)")
        if act_button is not None:
            q.add_argument("--approved", action="store_true", help="the owner said yes to this exact action")
            q.add_argument("--button", default=act_button, help="exact name of the button, from 'browser find'")
        if field is not None:
            q.add_argument("--field", default=field, help="exact name of the text box, from 'browser find'")
        q.set_defaults(func=cmd_browser)
        return q

    add("status", "what is on, and today's counts")
    add("read", "the open LinkedIn page as text").add_argument("--max", type=int, default=200)
    add("find", "controls whose name contains the words").add_argument("words")
    add("open", "press a control that only moves around (more, next, a tab)").add_argument("name")
    add("scroll", "scroll by pages; negative goes up").add_argument("pages", type=int, nargs="?", default=1)
    add("like", "like the open post", act_button="Reaction button state: no reaction")
    add("comment", "comment on the open post", act_button="Comment", field="Text editor for creating comment").add_argument("--text", required=True)
    add("reply", "reply in the open box on the open post", act_button="Reply", field="Text editor for creating comment").add_argument("--text", required=True)
    add("post", "post an allowed text draft through the open post box", act_button="Post", field="Text editor for creating content").add_argument("slug")

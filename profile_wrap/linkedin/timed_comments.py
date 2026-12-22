"""``profile-wrap comments``: post the comments you approved, each at its own time (the ``comments_due`` job).

Part of the experimental comments extra: every condition of ``social_extra.enabled`` applies, so nothing is sent
without your typed ``comments_api`` acknowledgement. A comment is sent only when its row in ``engage/pending.json`` has
``approved: true`` and a ``scheduled_at``, and nobody pressed Done or Skip on it.

* One comment per run, oldest slot first, one comment per post, the shared daily cap and the configured gap.
* The text gate runs again right before sending.
* The row is written as ``sending`` first. A crash, a timeout or a server error leaves it ``needs_check``; it is never sent twice.
* More than ``posting.missed_after_hours`` late: ``missed``, never sent at a random hour.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import config as config_mod
from .. import limits, paths, policy
from ..atomic import atomic_write_json
from ..fsutil import append_jsonl, read_json, read_jsonl
from ..locks import FileLock, LockHeld
from ..notify import notify_once
from . import api, auth, post, social_extra, versions

PENDING_REL = Path("engage") / "pending.json"
POST_ID = re.compile(r"(activity|ugcPost|share)[-:](\d{15,25})")


def logs(ws: Path, cfg: Dict[str, Any]) -> List[Path]:
    """The workspace log, and the one another tool of yours shares (``engagement.comments_log``)."""
    own, other = Path(ws) / social_extra.LOG_REL, cfg["engagement"].get("comments_log")
    shared = (Path(ws) / other) if other else own
    return [own] if shared.resolve() == own.resolve() else [own, shared]


def history(ws: Path, cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    seen: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for path in logs(ws, cfg):
        for r in read_jsonl(path)[0]:
            if isinstance(r, dict):
                seen[(str(r.get("at")), str(r.get("text") or r.get("comment") or r.get("comment_urn")))] = r
    return list(seen.values())


def when(value: Any) -> Optional[_dt.datetime]:
    try:
        moment = _dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def target_of(row: Dict[str, Any]) -> Optional[str]:
    m = POST_ID.search(str(row.get("urn") or "")) or POST_ID.search(str(row.get("url") or ""))
    return f"urn:li:{m.group(1)}:{m.group(2)}" if m else None


def problem(ws: Path, cfg: Dict[str, Any], past: List[Dict[str, Any]], now: _dt.datetime) -> Optional[str]:
    """Why no comment may go out now, or None."""
    on, why = social_extra.enabled(ws, cfg)
    if not on:
        return why
    stop = post.stop_active(ws)
    if stop:
        return stop
    times = [t for t in (when(r.get("at")) for r in past) if t]
    cap = min(int(cfg["engagement"]["comments"]["daily_cap"]), policy.COMMENTS_REPLIES_PER_DAY_MAX)
    if sum(1 for t in times if t.astimezone().date() == now.astimezone().date()) >= cap:
        return f"today's cap of {cap} comments and replies is used"
    floor = max(policy.ACTION_GAP_SECONDS_FLOOR, int(cfg["engagement"]["comments"]["gap_seconds"][0]))
    if times and (now - max(times)).total_seconds() < floor:
        return f"the last comment is less than {floor} s old"
    return None


def _load(ws: Path) -> Tuple[Any, List[Dict[str, Any]]]:
    data = read_json(Path(ws) / PENDING_REL, default=[])
    rows = data.get("items", []) if isinstance(data, dict) else data
    return data, [r for r in rows if isinstance(r, dict)]


def run_due(ws: Path, cfg: Dict[str, Any], *, now: Optional[_dt.datetime] = None, client: Any = None) -> Dict[str, str]:
    """Send at most one approved comment whose time has come."""
    ws, now = Path(ws), now or _dt.datetime.now(_dt.timezone.utc)
    lock = FileLock(ws / post.LOCK_REL, stale_after=1800)
    try:
        lock.acquire()
    except LockHeld:
        return {"status": "skipped", "reason": "another write holds the lock"}
    try:
        return _run(ws, cfg, now, client)
    finally:
        lock.release()


def _run(ws: Path, cfg: Dict[str, Any], now: _dt.datetime, client: Any) -> Dict[str, str]:
    from ..gate.textgate import check_text

    data, rows = _load(ws)

    def close(row: Dict[str, Any], status: str, note: str = "") -> None:
        row.update(status=status, closed_at=_dt.datetime.now().astimezone().isoformat(timespec="seconds"))
        if note:
            row["note"] = note[:300]
        atomic_write_json(ws / PENDING_REL, data)

    def tell(row: Dict[str, Any], what: str) -> None:
        notify_once(f"comment:{what}:{row.get('author')}:{row.get('scheduled_at')}", f"Profile-Wrap: comment {what}",
                    f"The comment for {row.get('author', 'a post')}: {row.get('note', '')}", ws, ttl_hours=24 * 365)

    for row in rows:  # an earlier run stopped between "sending" and the answer: a person looks, nothing is repeated
        if row.get("status") == "sending":
            close(row, "needs_check", "a run stopped while sending; look at the post before anything else")
            tell(row, "needs a check")
    late = _dt.timedelta(hours=float(cfg["posting"].get("missed_after_hours", 6)))
    due = []
    for row in rows:
        slot = when(row.get("scheduled_at"))
        if row.get("status") != "pending" or row.get("approved") is not True or slot is None or slot > now:
            continue
        if now - slot > late:
            close(row, "missed", f"more than {late} late")
            tell(row, "missed")
            continue
        due.append((slot, row))
    if not due:
        return {"status": "skipped", "reason": "nothing due"}
    past = history(ws, cfg)
    why = problem(ws, cfg, past, now)
    if why:
        return {"status": "skipped", "reason": why}
    row = min(due, key=lambda d: d[0])[1]
    target, text = target_of(row), str(row.get("text", "")).strip()
    if target is None:
        close(row, "hold", "the link holds no post id")
        return {"status": "refused", "reason": row["note"]}
    number = target.rsplit(":", 1)[1]
    if any(number in f"{r.get('post')} {r.get('url')} {r.get('search_urn')}" for r in past):
        close(row, "hold", "you already commented on this post; one comment a post")
        return {"status": "refused", "reason": row["note"]}
    gate = check_text(text, "comment", ws, cfg=cfg)
    if not gate["ok"]:
        close(row, "hold", "the text gate does not pass: " + "; ".join(gate["fails"][:3]))
        tell(row, "held")
        return {"status": "refused", "reason": row["note"]}
    try:
        tok = auth.require_token(auth.secrets_dir(cfg))
        if client is None:
            client = api.Client(tok["access_token"], versions.resolve(cfg)[0], hp=api.host_policy(cfg),
                                timeout=float(cfg["linkedin"].get("timeout_s", 30)))
    except (auth.AuthError, versions.VersionError) as exc:
        return {"status": "refused", "reason": str(exc)}
    close(row, "sending")
    try:
        cid = social_extra.create_comment(client, target, tok["author"], text)
    except api.ApiError as exc:
        if exc.status in (403, 429):
            post.write_stop(ws, str(exc.status), 24 * 3600 if exc.status == 403 else 3600)
        if exc.status == 403:
            social_extra.write_record(ws, "disabled", 403, "closed to this app; comments are back to draft")
        refused = exc.status is not None and 400 <= exc.status < 500
        close(row, "failed" if refused else "needs_check", str(exc))
        tell(row, "failed" if refused else "needs a check")
        return {"status": "failed", "reason": row["note"]}
    at = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    entry = {"at": at, "kind": "comment", "post": target, "url": row.get("url"), "author": row.get("author"),
             "comment_urn": cid, "text": text, "mode": "api", "by": "comments_due"}
    for path in logs(ws, cfg):
        path.parent.mkdir(parents=True, exist_ok=True)
        append_jsonl(path, entry)
    close(row, "posted")
    return {"status": "posted", "reason": f"commented on {row.get('author')}'s post"}


def set_slot(ws: Path, wanted: str, at: Optional[str]) -> Dict[str, Any]:
    """Approve one waiting comment for a time, or take its time away (``at`` is None)."""
    from ..board.store import item_id

    if at is not None and when(at) is None:
        raise ValueError("give a time with an offset, for example 2027-01-05T11:00+03:00")
    lock = FileLock(Path(ws) / post.LOCK_REL, stale_after=1800)
    lock.acquire()
    try:
        data, rows = _load(ws)
        row = next((r for r in rows if item_id(r) == wanted and r.get("status") == "pending"), None)
        if row is None:
            raise ValueError(f"no waiting comment has the id {wanted}")
        if at is None:
            row.pop("scheduled_at", None)
            row.pop("approved", None)
        elif target_of(row) is None:
            raise ValueError("the link of this comment holds no post id, so it cannot be sent; post it by hand")
        else:
            row.update(scheduled_at=at, approved=True)
        atomic_write_json(Path(ws) / PENDING_REL, data)
        return row
    finally:
        lock.release()


def cmd_comments(args: argparse.Namespace) -> int:
    from ..board.store import item_id

    ws = Path(args.workspace or ".") if args.workspace or args.sub == "install" else paths.find_workspace()
    if ws is None:
        print("profile-wrap: no workspace here; pass --workspace", file=sys.stderr)
        return policy.EXIT_USAGE
    cfg = {} if args.sub == "install" else config_mod.load(ws)
    if args.sub == "due":
        out = run_due(ws, cfg)
        print(f"{out['status']}: {out['reason']}")
        return policy.EXIT_OK if out["status"] in ("posted", "skipped") else policy.EXIT_FAIL
    if args.sub == "list":
        on, why = social_extra.enabled(ws, cfg)
        print(f"timed comments: {'on' if on else 'off, ' + why}{'; paused' if limits.is_paused(ws, 'comments') else ''}")
        for r in sorted(_load(ws)[1], key=lambda r: str(r.get("scheduled_at") or "9")):
            if r.get("status") in ("pending", "sending", "needs_check", "hold", "missed", "failed"):
                print(f"{item_id(r)}  {r.get('scheduled_at') or 'no time':26} {r['status']:11} {r.get('author', '')}  {r.get('note', '')}")
        return policy.EXIT_OK
    if os.environ.get(policy.WORKER_ENV) == "1":
        print("profile-wrap: a worker cannot approve a comment or install the extra", file=sys.stderr)
        return policy.EXIT_FAIL
    if args.sub == "install":
        social_extra.marker_path().parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(social_extra.marker_path(), {"at": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")})
        print("installed. Still needed: read docs/TERMS-AND-RISK.md, then 'profile-wrap config ack comments_api', "
              "'profile-wrap config set engagement.comments.mode api', 'profile-wrap selftest comments'")
        return policy.EXIT_OK
    try:
        row = set_slot(ws, args.id, args.at if args.sub == "schedule" else None)
    except (ValueError, LockHeld) as exc:
        print(f"profile-wrap: {exc}", file=sys.stderr)
        return policy.EXIT_FAIL
    print(f"{row.get('author')}: {row.get('scheduled_at', 'no time')}")
    return policy.EXIT_OK


def register(subparsers: Any) -> None:
    p = subparsers.add_parser("comments", help="comments you approved, each posted at its time (experimental, off by default)")
    sub = p.add_subparsers(dest="sub", required=True)
    for name, text in (("list", "waiting comments with their ids and times"),
                       ("due", "send the one comment whose time has come (scheduled job)"),
                       ("schedule", "approve one waiting comment for a time"),
                       ("unschedule", "take the time away again"),
                       ("install", "install the comments extra; it stays off until you accept the risk")):
        q = sub.add_parser(name, help=text)
        q.add_argument("--workspace", help="workspace folder")
        if name in ("schedule", "unschedule"):
            q.add_argument("id", help="the id from 'comments list'")
        if name == "schedule":
            q.add_argument("--at", required=True, help="for example 2027-01-05T11:00+03:00")
        q.set_defaults(func=cmd_comments)

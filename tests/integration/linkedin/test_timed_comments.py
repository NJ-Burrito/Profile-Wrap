"""Approved comments go out at their time, once, and only when every condition holds. The server is the fake one."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from profile_wrap import config as config_mod
from profile_wrap import limits, policy
from profile_wrap.http import HttpError
from profile_wrap.linkedin import api, social_extra, timed_comments as tc

NOW = dt.datetime.now(dt.timezone.utc)
FAKE = 10**18  # not a real post id; built here so the leak scan sees no literal one
URL = "https://www.linkedin.com/posts/someone_topic-activity-{}-abcd"


@pytest.fixture
def ready(env, monkeypatch, tmp_path):
    monkeypatch.setattr(social_extra, "marker_path", lambda: tmp_path / "installed.json")
    (tmp_path / "installed.json").write_text("{}", encoding="utf-8")
    env.set_config(engagement={"comments": {**env.cfg()["engagement"]["comments"], "mode": "api"}})
    config_mod.ack(env.ws, "comments_api", policy.ACK_PHRASE, config_dir=env.cfg_dir)
    social_extra.write_record(env.ws, "reachable", 400, "test")
    return env


class Client:
    def __init__(self, error=None):
        self.sent, self.error = [], error


@pytest.fixture(autouse=True)
def fake_send(monkeypatch):
    def send(client, target, actor, text, parent=None):
        client.sent.append((target, text))
        if client.error:
            raise client.error
        return "urn:li:comment:1"
    monkeypatch.setattr(social_extra, "create_comment", send)


def rows(env, *items):
    out = [{"kind": "comment", "author": f"P{i}", "url": URL.format(FAKE + i), "text": f"A plain remark about testing, part {'abc'[i]}.",
            "status": "pending", "approved": True, "scheduled_at": (NOW - dt.timedelta(minutes=9 - i)).isoformat(), **r}
           for i, r in enumerate(items)]
    path = env.ws / tc.PENDING_REL
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out), encoding="utf-8")


def states(env):
    return [r["status"] for r in json.loads((env.ws / tc.PENDING_REL).read_text(encoding="utf-8"))]


def test_one_comment_per_run_then_the_gap_holds(ready):
    rows(ready, {}, {})
    c = Client()
    assert tc.run_due(ready.ws, ready.cfg(), client=c)["status"] == "posted"
    assert "old" in tc.run_due(ready.ws, ready.cfg(), client=c)["reason"]
    assert states(ready) == ["posted", "pending"] and c.sent[0][0] == f"urn:li:activity:{FAKE}"


@pytest.mark.parametrize("change", [{"approved": False}, {"approved": "yes"}, {"scheduled_at": None}, {"status": "skipped"},
                                    {"scheduled_at": (NOW + dt.timedelta(hours=1)).isoformat()}])
def test_nothing_goes_out_without_approval_and_a_time_that_has_come(ready, change):
    rows(ready, change)
    c = Client()
    assert tc.run_due(ready.ws, ready.cfg(), client=c)["reason"] == "nothing due" and c.sent == []


def test_every_switch_keeps_it_off(ready, tmp_path):
    rows(ready, {})
    c = Client()
    limits.pause(ready.ws, "comments", reason="test")
    assert "paused" in tc.run_due(ready.ws, ready.cfg(), client=c)["reason"]
    limits.resume(ready.ws, "comments")
    ready.set_config(engagement={"comments": {**ready.cfg()["engagement"]["comments"], "api_ack": None}})
    assert "acknowledgement" in tc.run_due(ready.ws, ready.cfg(), client=c)["reason"]
    assert c.sent == [] and states(ready) == ["pending"]


def test_an_interrupted_or_unclear_send_is_never_repeated(ready):
    rows(ready, {"status": "sending"}, {})
    c = Client(api.ApiError("timed out", None))
    assert tc.run_due(ready.ws, ready.cfg(), client=c)["status"] == "failed"
    assert states(ready) == ["needs_check", "needs_check"] and len(c.sent) == 1
    assert tc.run_due(ready.ws, ready.cfg(), client=c)["reason"] == "nothing due" and len(c.sent) == 1


def test_a_403_stops_the_day_and_the_extra(ready):
    rows(ready, {}, {})
    c = Client(api.ApiError("closed", 403))
    tc.run_due(ready.ws, ready.cfg(), client=c)
    assert states(ready) == ["failed", "pending"] and social_extra.read_record(ready.ws)["result"] == "disabled"
    assert tc.run_due(ready.ws, ready.cfg(), client=c)["status"] == "skipped" and len(c.sent) == 1


def test_late_repeated_and_gated_comments_are_held(ready):
    log = ready.ws / social_extra.LOG_REL
    log.parent.mkdir(exist_ok=True)
    log.write_text(json.dumps({"at": (NOW - dt.timedelta(days=2)).isoformat(), "post": f"urn:li:activity:{FAKE + 1}"}) + "\n", encoding="utf-8")
    rows(ready, {"scheduled_at": (NOW - dt.timedelta(days=1)).isoformat()}, {}, {"text": "Read https://example.com now"})
    c = Client()
    tc.run_due(ready.ws, ready.cfg(), client=c)
    tc.run_due(ready.ws, ready.cfg(), client=c)
    assert states(ready) == ["missed", "hold", "hold"] and c.sent == []


def test_the_shared_log_counts_toward_the_cap(ready, tmp_path):
    shared = tmp_path / "other.jsonl"
    cap = ready.cfg()["engagement"]["comments"]["daily_cap"]
    old = dt.datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    shared.write_text("".join(json.dumps({"at": old.isoformat(), "text": str(i)}) + "\n" for i in range(cap)), encoding="utf-8")
    ready.set_config(engagement={"comments_log": str(shared)})
    rows(ready, {})
    c = Client()
    assert "cap" in tc.run_due(ready.ws, ready.cfg(), client=c)["reason"] and c.sent == []


@pytest.mark.parametrize("days, status, result", [(3, 500, "reachable"), (40, 500, "unknown"), (None, 500, "unknown")])
def test_a_probe_server_error_needs_a_recent_accepted_comment(ready, days, status, result):
    class Broken:
        def call(self, *a, **k):
            raise HttpError("client_error", "server error", status)
    if days is not None:
        log = ready.ws / social_extra.LOG_REL
        log.parent.mkdir(exist_ok=True)
        log.write_text(json.dumps({"at": (NOW - dt.timedelta(days=days)).isoformat(), "comment_urn": "1"}) + "\n", encoding="utf-8")
    assert social_extra.probe(Broken(), ready.ws, ready.cfg())["result"] == result


def test_a_probe_refusal_is_still_raised(ready):
    class Limited:
        def call(self, *a, **k):
            raise HttpError("stop", "slow down", 429)
    with pytest.raises(HttpError):
        social_extra.probe(Limited(), ready.ws, ready.cfg())


def test_schedule_and_unschedule(ready):
    from profile_wrap.board.store import item_id
    rows(ready, {"approved": False, "scheduled_at": None})
    row = json.loads((ready.ws / tc.PENDING_REL).read_text(encoding="utf-8"))[0]
    assert tc.set_slot(ready.ws, item_id(row), "2030-01-05T11:00+03:00")["approved"] is True
    assert "approved" not in tc.set_slot(ready.ws, item_id(row), None)
    with pytest.raises(ValueError):
        tc.set_slot(ready.ws, item_id(row), "tomorrow")

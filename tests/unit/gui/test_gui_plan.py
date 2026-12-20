"""Plan this week (the function behind `calendar fill`) and the Build list: what is refused, what is idempotent."""
from __future__ import annotations

import datetime as dt
import json

import pytest

from gui_helpers import FakeProvider
from profile_wrap import tzutil
from profile_wrap.gui import logic
from profile_wrap.gui.logic import GuiError
from profile_wrap.locks import LockHeld
from profile_wrap.plan import calendar as cal_mod

MONDAY = dt.datetime(2030, 3, 4, 9, 0, tzinfo=dt.timezone.utc)  # a Monday far from the fixture's days


@pytest.fixture()
def monday(monkeypatch):
    monkeypatch.setattr(logic.tzutil, "now", lambda tz: MONDAY)


def test_plan_week_adds_open_days_without_a_provider_and_twice_adds_nothing(ws, monday):
    assert logic.open_slots(ws) == 0
    first = logic.plan_week(ws)  # no provider chosen, no key: it is only the calendar
    assert first["added"] and all(a["date"] >= "2030-03-04" and a["date"] <= "2030-03-10" for a in first["added"])
    assert first["open_slots"] == len(first["added"])
    again = logic.plan_week(ws)
    assert again["added"] == [] and again["open_slots"] == first["open_slots"]
    assert (ws / "strategy" / "calendar.md").is_file()


def test_open_days_stay_out_of_home_and_build_until_they_have_a_topic(ws, monday):
    logic.plan_week(ws)
    assert {r["slug"] for r in logic.calendar_rows(ws)} == {"plain-day", "gif-day"}
    assert logic.next_post(ws)["slug"] == "plain-day"
    open_slug = next(e["slug"] for e in cal_mod.load(ws)["entries"] if cal_mod.is_open(e))
    with pytest.raises(GuiError) as e:  # the app will not draft a placeholder
        logic.generate_draft(ws, open_slug, factory=FakeProvider())
    assert e.value.status == 404


def test_plan_week_over_http_needs_the_token_and_reports_the_count(client, monday):
    status, out = client.post("/api/calendar/plan-week", {})
    assert status == 200 and out["open_slots"] == len(out["added"]) > 0
    assert client.get("/api/calendar")[1]["open_slots"] == out["open_slots"]
    assert client.get("/api/home")[1]["open_slots"] == out["open_slots"]
    status = client.call("POST", "/api/calendar/plan-week", {}, headers={"X-PW-Token": None})[0]
    assert status == 403


def test_plan_week_refusals_say_what_is_wrong(ws, monday, monkeypatch):
    def no_zone(_tz):
        raise tzutil.TimezoneUnavailable("tzdata is not installed")
    monkeypatch.setattr(logic.tzutil, "now", no_zone)
    with pytest.raises(GuiError) as e:
        logic.plan_week(ws)
    assert e.value.status == 409 and e.value.code == "plan.err.time"

    monkeypatch.setattr(logic.tzutil, "now", lambda tz: MONDAY)
    (ws / "strategy" / "calendar.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(GuiError) as e:
        logic.plan_week(ws)
    assert e.value.code == "plan.err.calendar" and "calendar.json" in e.value.params["detail"]
    assert (ws / "strategy" / "calendar.json").read_text(encoding="utf-8") == "{not json"  # nothing was overwritten

    def busy(*_a, **_k):
        raise LockHeld(ws / "data" / "locks" / "calendar.lock", {"pid": 1})
    monkeypatch.setattr(logic.cal_mod, "update", busy)
    (ws / "strategy" / "calendar.json").write_text(json.dumps(cal_mod.empty()), encoding="utf-8")
    with pytest.raises(GuiError) as e:
        logic.plan_week(ws)
    assert e.value.code == "plan.err.busy"


def test_plan_week_without_a_workspace_config_is_refused(tmp_path):
    with pytest.raises(GuiError) as e:
        logic.plan_week(tmp_path)
    assert e.value.status == 409 and "init" in str(e.value)


def test_build_lists_only_days_that_can_still_be_drafted_and_flags_media(ws):
    rows = {r["slug"]: r for r in logic.calendar_rows(ws)}
    assert rows["plain-day"]["needs_media"] is False and rows["gif-day"]["needs_media"] is True
    d = ws / "drafts" / "plain-day"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"slug": "plain-day", "status": "posted"}), encoding="utf-8")
    assert [r["slug"] for r in logic.calendar_rows(ws)] == ["gif-day"]  # posted: nothing left to do
    (d / "meta.json").write_text(json.dumps({"slug": "plain-day", "status": "rejected"}), encoding="utf-8")
    assert [r["slug"] for r in logic.calendar_rows(ws)] == ["gif-day"]
    (d / "meta.json").write_text(json.dumps({"slug": "plain-day", "status": "queued"}), encoding="utf-8")
    assert "plain-day" in {r["slug"] for r in logic.calendar_rows(ws)}  # queued still has a gate and a copy block
    (d / "meta.json").write_text(json.dumps({"slug": "plain-day", "status": "draft"}), encoding="utf-8")
    assert "plain-day" in {r["slug"] for r in logic.calendar_rows(ws)}


def test_the_screens_carry_the_strings_in_both_languages():
    import profile_wrap.gui.server as srv
    root = srv.assets_dir() / "i18n"
    en = json.loads((root / "en.json").read_text(encoding="utf-8"))
    ar = json.loads((root / "ar.json").read_text(encoding="utf-8"))
    keys = ["plan.button", "plan.hint", "plan.added", "plan.none", "plan.open", "plan.err.time", "plan.err.busy",
            "plan.err.calendar", "build.needs_media", "build.empty"]
    assert all(en[k] and ar[k] for k in keys)
    assert en["plan.button"] == "Plan this week" and en["build.needs_media"] == "This format needs media"
    assert ar["build.needs_media"] == "هذا التنسيق يحتاج إلى وسائط" and ar["plan.button"] == "خطط لهذا الأسبوع"
    js = (srv.assets_dir() / "gui.js").read_text(encoding="utf-8")
    assert "gen.disabled = need" in js and "/api/calendar/plan-week" in js and 't("plan.button")' in js
    assert set(ar) == set(en)

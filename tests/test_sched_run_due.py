"""``run-due``: one process runs every job that is due, and no child process may open a console window."""
from __future__ import annotations

import ast
import datetime as dt
import json
import threading
from pathlib import Path

import profile_wrap
from profile_wrap import cli
from profile_wrap.locks import named_lock
from profile_wrap.schedule import runner
from profile_wrap.schedule.runner import Outcome, due_jobs, heartbeat, run_due
from test_sched_common import cfg_of, make_ws

UTC = dt.timezone.utc
JOBS = {"post_due": {"enabled": True, "every_min": 15}, "token_check": {"enabled": True, "when": "DAILY 09:30"},
        "doctor_weekly": {"enabled": True, "when": "MON 08:00"}, "board": {"enabled": True, "at_login": True}}


def setup(tmp_path, installed="2026-12-21T00:00:00+00:00"):
    ws = make_ws(tmp_path)
    cfg = cfg_of(ws)
    cfg["schedule"]["jobs"] = {k: dict(v) for k, v in JOBS.items()}
    state = ws / ".njl" / "workspace.json"
    data = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    data["created_schedule"] = [{"backend": "windows", "job": j, "name": "t", "installed_at": installed} for j in JOBS]
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps(data), encoding="utf-8")
    return ws, cfg


def names(ws, cfg, now, only=()):
    return {j.name for j in due_jobs(ws, cfg, only, now)}


def test_a_job_is_due_once_per_slot(tmp_path):
    ws, cfg = setup(tmp_path)
    t = dt.datetime(2026, 12, 21, 9, 30, 1, tzinfo=UTC)          # a Monday
    assert names(ws, cfg, t) == {"post_due", "token_check", "doctor_weekly"}, "never the board: it is a server"
    assert names(ws, cfg, t, ["post_due"]) == {"post_due"}
    for j in ("post_due", "token_check", "doctor_weekly"):
        heartbeat(ws, j, last_start=t.isoformat(), last_end=t.isoformat())
    assert names(ws, cfg, t + dt.timedelta(minutes=10)) == set()
    assert names(ws, cfg, t + dt.timedelta(minutes=15)) == {"post_due"}
    assert names(ws, cfg, t + dt.timedelta(days=1, hours=5)) == {"post_due", "token_check"}, "missed while off: runs once later"


def test_a_slot_before_the_install_is_not_owed(tmp_path):
    ws, cfg = setup(tmp_path, installed="2026-12-22T12:01:00+00:00")
    assert names(ws, cfg, dt.datetime(2026, 12, 22, 12, 5, tzinfo=UTC)) == set()


def test_all_due_jobs_run_from_one_process_and_a_long_one_does_not_delay_the_next_slot(tmp_path):
    ws, cfg = setup(tmp_path)
    clock = [dt.datetime(2026, 12, 21, 9, 30, 1, tzinfo=UTC)]
    release, ran = threading.Event(), []

    def fake(w, c, name):
        heartbeat(ws, name, last_start=clock[0].isoformat(), last_end=clock[0].isoformat())
        ran.append(name)
        if name == "doctor_weekly":
            clock[0] += dt.timedelta(minutes=15)                 # while it runs, the next post slot comes
            release.wait(10)
        elif ran.count("post_due") == 2:
            release.set()
        return Outcome(name, 0, "ok")

    outs = run_due(ws, cfg, now=lambda: clock[0], run=fake, tick_s=0.05)
    assert sorted(o.job for o in outs) == ["doctor_weekly", "post_due", "post_due", "token_check"]


def test_a_job_that_leaves_no_trace_is_tried_once_not_in_a_loop(tmp_path):
    ws, cfg = setup(tmp_path)
    calls = []
    run_due(ws, cfg, now=lambda: dt.datetime(2026, 12, 21, 9, 30, 1, tzinfo=UTC), tick_s=0.01,
            run=lambda w, c, n: calls.append(n) or Outcome(n, 0, "busy"))
    assert sorted(calls) == ["doctor_weekly", "post_due", "token_check"]


def test_a_second_process_leaves_while_the_first_holds_the_lock(tmp_path):
    ws, cfg = setup(tmp_path)
    with named_lock(ws, "scheduler"):
        assert run_due(ws, cfg, now=lambda: dt.datetime(2026, 12, 21, 9, 30, 1, tzinfo=UTC), lock_wait=0,
                       run=lambda *a: 1 / 0) == []


def test_a_trigger_a_moment_early_waits_for_the_minute(tmp_path):
    ws, cfg = setup(tmp_path)
    clock = [dt.datetime(2026, 12, 21, 9, 29, 58, tzinfo=UTC)]
    heartbeat(ws, "post_due", last_start="2026-12-21T09:15:01+00:00")
    slept = []

    def sleep(s):
        slept.append(s)
        clock[0] += dt.timedelta(seconds=s)

    outs = run_due(ws, cfg, ["token_check"], now=lambda: clock[0], sleep=sleep, run=lambda w, c, n: Outcome(n, 0, "ok"))
    assert slept == [2] and [o.job for o in outs] == ["token_check"]


def test_cli_run_due_reports_and_never_fails_the_shared_task_for_one_job(tmp_path, monkeypatch, capsys):
    ws, _cfg = setup(tmp_path)
    monkeypatch.setattr(runner, "run_due", lambda w, c, n: [Outcome("token_check", 1, "failed")])
    assert cli.main(["run-due", "token_check", "--workspace", str(ws)]) == 0
    assert "token_check: failed (exit 1)" in capsys.readouterr().out
    assert cli.main(["run-due", "nope", "--workspace", str(ws)]) == 2


# ``update`` runs the installer in the terminal the person typed it in; the other two never run on Windows.
MAY_SHOW = {("updates.py", "cmd_update"), ("notify.py", "_mac_notice"), ("notify.py", "_linux_notice")}


def test_no_child_process_can_open_a_console_window():
    """Under pythonw a console child without CREATE_NO_WINDOW opens a terminal on top and takes the focus."""
    root = Path(profile_wrap.__file__).parent
    bad = []
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for call in [n for n in ast.walk(fn) if isinstance(n, ast.Call)]:
                f = call.func
                if not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess"
                        and f.attr in ("run", "Popen", "call", "check_call", "check_output")):
                    continue
                if any(k.arg in (None, "creationflags") for k in call.keywords) or (path.name, fn.name) in MAY_SHOW:
                    continue
                bad.append(f"{path.relative_to(root)}:{call.lineno} in {fn.name}")
    assert bad == []

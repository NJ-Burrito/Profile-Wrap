"""The feature-label hook warning: an emoji and 2 to 6 words with no sentence ending. A warning, never a fail."""
from __future__ import annotations

import pytest
from gate_helpers import make_draft, write_config

from profile_wrap.gate import run_gate
from profile_wrap.gate.rules import LABEL_HOOK_MESSAGE, _label_like, hook_findings


def _label_warned(res) -> bool:
    return any(LABEL_HOOK_MESSAGE in w for w in res["warnings"])


@pytest.mark.parametrize("hook", [
    "\U0001f680 New dashboard",                 # emoji and two words
    "\U0001f680\ufe0f New dashboard is live",    # variation selector
    "\U0001f469\u200d\U0001f4bb Launch notes for v two",  # joiner cluster, six words
    "\U0001f680 \U0001f525 Faster review queue",  # two emoji
    "\U0001f680 New dashboard \U0001f680",       # trailing emoji is not a word
    "\U0001f680 \u0625\u0637\u0644\u0627\u0642 \u0644\u0648\u062d\u0629 \u062c\u062f\u064a\u062f\u0629",  # Arabic label
])
def test_labels_warn(hook):
    assert _label_like(hook)


@pytest.mark.parametrize("hook", [
    "\U0001f680 Dashboard",                       # one word
    "\U0001f680 One two three four five six seven",  # seven words
    "\U0001f680 New dashboard.",                  # sentence endings
    "\U0001f680 Is it live?",
    "\U0001f680 It shipped!",
    "\U0001f680 Why did it take so long:",
    "\U0001f680 \u0647\u0644 \u0647\u0630\u0627 \u062c\u062f\u064a\u062f\u061f",
    "\U0001f680 New dashboard. \U0001f389",       # ending found past a trailing emoji
    "New dashboard",                              # no emoji first
    "",
])
def test_not_labels(hook):
    assert not _label_like(hook)


def test_warns_through_the_gate_and_never_fails(ws):
    make_draft(ws, "d1", "\U0001f680 New dashboard\n")
    res = run_gate("d1", ws)
    assert res["summary"] == "PASS" and _label_warned(res)
    assert all(f["severity"] == "warn" for f in res["findings"] if f["message"] == LABEL_HOOK_MESSAGE)


def test_a_real_sentence_after_the_emoji_is_quiet(ws):
    make_draft(ws, "d1", "\U0001f680 Maya shipped the queue on a Friday.\n", meta={"style": "adhd_emoji"})
    res = run_gate("d1", ws)
    assert not _label_warned(res) and not any("emoji" in w for w in res["warnings"])


def test_never_both_warnings_on_one_hook(ws):
    cases = ["\U0001f680 New dashboard", "Plain start", "\U0001f680 A real sentence here.", "New dashboard"]
    for i, caption in enumerate(cases):
        make_draft(ws, f"d{i}", caption + "\n", meta={"style": "adhd_emoji"})
        res = run_gate(f"d{i}", ws)
        no_emoji = any("should start with an emoji" in w for w in res["warnings"])
        assert not (no_emoji and _label_warned(res)), caption
    # the two together: no emoji gives only the old one, a label gives only the new one
    make_draft(ws, "a", "New dashboard\n", meta={"style": "adhd_emoji"})
    make_draft(ws, "b", "\U0001f680 New dashboard\n", meta={"style": "adhd_emoji"})
    ra, rb = run_gate("a", ws), run_gate("b", ws)
    assert any("should start with an emoji" in w for w in ra["warnings"]) and not _label_warned(ra)
    assert _label_warned(rb) and not any("should start with an emoji" in w for w in rb["warnings"])


def test_can_be_switched_off(ws):
    write_config(ws, gate={"hook_label": "off"})
    make_draft(ws, "d1", "\U0001f680 New dashboard\n")
    assert not _label_warned(run_gate("d1", ws))
    assert hook_findings("\U0001f680 New dashboard", 210, 40, "", "off") == []


def test_the_config_value_is_checked_by_the_schema():
    from profile_wrap import config as config_mod
    cfg = config_mod.defaults()
    assert cfg["gate"]["hook_label"] == "warn" and config_mod.validate(cfg).ok
    for good in ("warn", "off"):
        cfg["gate"]["hook_label"] = good
        assert config_mod.validate(cfg).ok
    cfg["gate"]["hook_label"] = "fail"  # a style hint never blocks a post
    assert not config_mod.validate(cfg).ok

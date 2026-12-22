"""First start of the desktop app on a computer with no workspace."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from profile_wrap import cli, config

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def launcher(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("pw_launcher", ROOT / "release" / "desktop" / "launcher.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setenv("PROFILE_WRAP_WORKSPACE", str(tmp_path / "home" / "default"))
    monkeypatch.setattr(sys, "argv", ["Profile-Wrap"])
    return mod


def test_first_run_creates_the_demo_where_the_app_looks(launcher, tmp_path):
    launcher._ensure_workspace()
    assert config.load(tmp_path / "home" / "default")["persona"]["name"] == "Maya Rivera"


def test_init_demo_honours_the_workspace_flag(tmp_path):
    assert cli.main(["init", "--demo", "--yes", "--workspace", str(tmp_path / "ws")]) == 0
    assert config.config_path(tmp_path / "ws").is_file()


def test_a_failed_first_run_is_reported_not_silent(launcher, monkeypatch, capsys):
    monkeypatch.setattr(cli, "main", lambda argv: 1)
    assert launcher.main() == 1
    assert "could not prepare a workspace" in capsys.readouterr().err

"""Entry point of the frozen Profile-Wrap desktop app.

No arguments: open the app (``profile-wrap gui``). A first run with no workspace creates the demo
workspace in ~/profile-wrap/default so the window has something to show. Any arguments are passed
through to the normal CLI, so ``Profile-Wrap --selftest`` and ``Profile-Wrap demo run`` both work.
"""
from __future__ import annotations

import multiprocessing
import sys


def _argv(argv: list[str]) -> list[str]:
    if not argv:
        return ["gui"]
    if argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
        return ["gui", *argv]  # e.g. --selftest, --browser
    return argv


def _ensure_workspace() -> None:
    from profile_wrap import cli, config, paths
    import argparse
    ws = cli.resolve_workspace(argparse.Namespace(workspace=None, profile=None))
    if not config.config_path(ws).is_file():
        cli.main(["init", "--demo", "--yes", "--workspace", str(ws)])
    if not config.config_path(ws).is_file():
        raise RuntimeError(f"no workspace could be created in {ws}")


def _report(message: str) -> None:
    print(message, file=sys.stderr)
    if sys.platform == "win32" and sys.stderr is None:  # the windowed exe has no console: say it on screen
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "Profile-Wrap", 0x10)


def main() -> int:
    multiprocessing.freeze_support()
    from profile_wrap import selfupdate
    if sys.argv[1:2] == [selfupdate.FLAG]:  # this copy finishes an update for the app that just closed
        return selfupdate.finish(sys.argv[2:])
    argv = _argv(sys.argv[1:])
    if argv == ["gui"]:
        try:
            _ensure_workspace()
        except Exception as exc:  # noqa: BLE001 - without a workspace there is no window to explain it
            _report(f"Profile-Wrap could not prepare a workspace: {exc}")
            return 1
    from profile_wrap.cli import main as cli_main
    return cli_main(argv)


if __name__ == "__main__":
    sys.exit(main())

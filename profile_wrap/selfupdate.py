"""The Windows desktop app replaces itself with a newer release, only after the user pressed Update.

Steps: download the release zip from GitHub, compare its size and SHA-256 with the values GitHub publishes for that
file, unpack it beside the cache, run the new version's own ``--selftest``, then close. A helper (the new version,
still in the cache folder) waits for the app to exit, renames the old folder to ``<name>-previous``, copies the new one
in and starts it. The new window must report itself within ``HEALTH_S``; if it does not, the old folder comes back.

The workspace is never touched: it lives outside the app folder. What the hash proves: the file is the one GitHub lists
for this release. It does not prove who built it; releases are not signed.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Mapping, Optional
from urllib.parse import urljoin

from . import __version__, http, updates

FLAG = "--finish-update"
EXE, WINDOW_EXE = "Profile-Wrap.exe", "Profile-Wrap-App.exe"
ASSET_END = "-windows-x64.zip"
HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
MAX_BYTES = 300 * 1024 * 1024
DOWNLOAD_S, SELFTEST_S, EXIT_S, RENAME_S, HEALTH_S = 300.0, 300.0, 60.0, 20.0, 60.0
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DETACHED = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
BUSY = ("download", "verify", "selftest", "install")


class UpdateError(Exception):
    """``code`` is a key the window can translate: net, match, selftest, replace, none."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


def job_file() -> Path:
    return updates.cache_dir() / "update-job.json"


def read_job() -> Dict[str, Any]:
    return updates._read(job_file())


def write_job(**values: Any) -> Dict[str, Any]:
    doc = {**read_job(), **values, "at": time.time()}
    updates._write(job_file(), doc)
    return doc


# ---------------------------------------------------------------- what can be installed

def app_dir() -> Optional[Path]:
    """The folder of the running desktop app, or None for every other way to run Profile-Wrap."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return None
    here = Path(sys.executable).resolve().parent
    return here if (here / EXE).is_file() and (here / "_internal").is_dir() else None


def asset_of(release: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    for a in release.get("assets") or []:
        if str(a.get("name", "")).endswith(ASSET_END) and str(a.get("digest", "")).startswith("sha256:") \
                and 0 < int(a.get("size") or 0) <= MAX_BYTES:
            return dict(a)
    return None


def installable(st: Mapping[str, Any], folder: Optional[Path] = None) -> bool:
    folder = folder or app_dir()
    return bool(folder and st.get("available") and st.get("news") and asset_of(st["news"][0]))


# ---------------------------------------------------------------- download and check

def _fetch(url: str) -> bytes:
    """GitHub answers a download with a redirect to its file host; every hop must be on the list."""
    hp = http.HostPolicy(extra_hosts=HOSTS)
    for _ in range(4):
        try:
            r = http.request("GET", url, headers={"Accept": "application/octet-stream"}, timeout=DOWNLOAD_S, hp=hp, stop_on=())
        except http.HttpError as exc:
            raise UpdateError("net", str(exc)) from None
        if r.status in (301, 302, 303, 307, 308) and r.headers.get("location"):
            url = urljoin(url, r.headers["location"])
            continue
        if r.status != 200:
            raise UpdateError("net", f"the download answered {r.status}")
        return r.body
    raise UpdateError("net", "too many redirects")


def verify(data: bytes, asset: Mapping[str, Any]) -> None:
    if len(data) != int(asset["size"]) or "sha256:" + hashlib.sha256(data).hexdigest() != str(asset["digest"]).lower():
        raise UpdateError("match", "size or SHA-256 differs from the release")


def unpack(data: bytes, target: Path) -> Path:
    """Unpack into an empty folder and return the app folder in it. A name that leaves the folder refuses the file."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            p = PurePosixPath(info.filename.replace("\\", "/"))
            if p.is_absolute() or ".." in p.parts or ":" in info.filename or p.parts[:1] != ("Profile-Wrap",):
                raise UpdateError("match", f"unexpected name in the archive: {info.filename[:80]}")
        if target.exists():
            shutil.rmtree(target)
        z.extractall(target)
    app = target / "Profile-Wrap"
    if not (app / EXE).is_file() or not (app / WINDOW_EXE).is_file():
        raise UpdateError("match", "the archive holds no app")
    return app


def _clean_env() -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI_") and k != "_MEIPASS2"}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def selftest(app: Path) -> None:
    try:
        code = subprocess.run([str(app / EXE), "--selftest"], cwd=str(app), env=_clean_env(), timeout=SELFTEST_S,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW).returncode
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UpdateError("selftest", str(exc)) from None
    if code != 0:
        raise UpdateError("selftest", f"the new version's self-test ended with {code}")


# ---------------------------------------------------------------- the job behind the button

class Installer:
    """One update at a time. ``on_ready`` closes the app once the helper is waiting for it."""

    def __init__(self, on_ready: Callable[[], None], folder: Optional[Path] = None):
        self._on_ready, self._folder, self._lock = on_ready, folder, threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def start(self, st: Mapping[str, Any]) -> Dict[str, Any]:
        folder = self._folder or app_dir()
        if not folder or not installable(st, folder):
            raise UpdateError("none", "there is nothing this copy can install by itself")
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return read_job()
            job = write_job(state="download", version=st["latest"], previous=__version__, error=None, detail="", seen=False)
            self._thread = threading.Thread(target=self._work, args=(st["latest"], asset_of(st["news"][0]), folder),
                                            name="profile-wrap-self-update", daemon=True)
            self._thread.start()
            return job

    def _work(self, version: str, asset: Dict[str, Any], folder: Path) -> None:
        try:
            data = _fetch(str(asset["url"]))
            write_job(state="verify")
            verify(data, asset)
            new = unpack(data, updates.cache_dir() / "updates" / "new")
            write_job(state="selftest")
            selftest(new)
            write_job(state="install", healthy=None)
            launch([str(new / WINDOW_EXE), FLAG, str(os.getpid()), str(folder), Path(sys.executable).name, *sys.argv[1:]], new)
        except UpdateError as exc:
            write_job(state="failed", error=exc.code, detail=str(exc)[:300])
        except (OSError, zipfile.BadZipFile) as exc:
            write_job(state="failed", error="replace" if isinstance(exc, OSError) else "match", detail=str(exc)[:300])
        else:
            self._on_ready()


def launch(argv: List[str], cwd: Path) -> "subprocess.Popen[bytes]":
    return subprocess.Popen(argv, cwd=str(cwd), env=_clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=DETACHED, close_fds=True)


# ---------------------------------------------------------------- the helper, after the app has closed

def wait_exit(pid: int, seconds: float = EXIT_S) -> bool:
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = k.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return True  # already gone
    try:
        return k.WaitForSingleObject(handle, int(seconds * 1000)) == 0
    finally:
        k.CloseHandle(handle)


def _rename(src: Path, dst: Path, seconds: float = RENAME_S) -> None:
    """Windows keeps files busy for a moment after a program ends (and while a virus scanner reads them)."""
    end = time.monotonic() + seconds
    while True:
        try:
            src.rename(dst)
            return
        except OSError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.25)


def swap(new: Path, folder: Path) -> Path:
    """Put ``new`` in the place of ``folder`` and return the backup. On any error the old folder is back."""
    backup = folder.with_name(folder.name + "-previous")
    if backup.exists():
        if not (backup / EXE).is_file():
            raise OSError(f"{backup} is not a Profile-Wrap backup; move it away first")
        shutil.rmtree(backup)
    _rename(folder, backup)
    try:
        shutil.copytree(new, folder)
    except OSError:
        shutil.rmtree(folder, ignore_errors=True)
        _rename(backup, folder)
        raise
    return backup


def finish(argv: List[str], *, wait: Callable[[int], bool] = wait_exit, start: Callable[..., Any] = launch,
           new: Optional[Path] = None, health_s: float = HEALTH_S) -> int:
    """``--finish-update <pid> <app folder> <exe name> [arguments of the closed app]``"""
    pid, folder, exe, rest = int(argv[0]), Path(argv[1]), Path(argv[2]).name, argv[3:]
    new = new or Path(sys.executable).resolve().parent
    if not wait(pid):
        write_job(state="failed", error="replace", detail="the app did not close")
        return 1
    home = Path.home()
    try:
        backup = swap(new, folder)
    except OSError as exc:
        write_job(state="failed", error="replace", detail=str(exc)[:300])
        start([str(folder / exe), *rest], home)
        return 1
    child = start([str(folder / exe), *rest], home)
    end = time.monotonic() + health_s
    while time.monotonic() < end and read_job().get("healthy") != read_job().get("version") and child.poll() is None:
        time.sleep(0.2)
    if read_job().get("healthy") == read_job().get("version"):
        write_job(state="done")
        return 0
    # the new window never came up: put the old version back
    if child.poll() is None:
        child.kill()
        child.wait(10)
    broken = folder.with_name(folder.name + "-broken")
    shutil.rmtree(broken, ignore_errors=True)
    _rename(folder, broken)
    _rename(backup, folder)
    shutil.rmtree(broken, ignore_errors=True)
    write_job(state="failed", error="rollback", detail="the new version did not open; the old one is back")
    start([str(folder / exe), *rest], home)
    return 1


def report_open() -> None:
    """The window is up. Called by every start of the app; it only matters while an update waits for it."""
    job = read_job()
    if job.get("state") == "install":
        write_job(healthy=__version__)
    elif job.get("state") in ("done", "failed"):
        shutil.rmtree(updates.cache_dir() / "updates", ignore_errors=True)

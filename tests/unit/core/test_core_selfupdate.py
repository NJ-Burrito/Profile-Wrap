"""The desktop app's own updater: what it refuses, and that a failed swap always leaves a working app."""
from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from profile_wrap import http, selfupdate as su, updates


def app(folder, text):
    (folder / "_internal").mkdir(parents=True)
    for n in (su.EXE, su.WINDOW_EXE):
        (folder / n).write_text(text)
    return folder


def archive(names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n in names:
            z.writestr(n, "x")
    return buf.getvalue()


GOOD = [f"Profile-Wrap/{su.EXE}", f"Profile-Wrap/{su.WINDOW_EXE}", "Profile-Wrap/_internal/a.txt"]


def asset(data, **kw):
    return {"name": "profile-wrap-9.9.9-windows-x64.zip", "size": len(data), "url": "https://github.com/x",
            "digest": "sha256:" + hashlib.sha256(data).hexdigest(), **kw}


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv(updates.CACHE_ENV, str(tmp_path / "cache"))


def status(a):
    return {"available": True, "latest": "9.9.9", "news": [{"tag": "v9.9.9", "assets": [a]}]}


def test_a_changed_file_is_refused():
    data = archive(GOOD)
    su.verify(data, asset(data))
    for wrong in (data + b"!", data[:-1] + b"!"):
        with pytest.raises(su.UpdateError) as e:
            su.verify(wrong, asset(data))
        assert e.value.code == "match"


@pytest.mark.parametrize("name", ["../evil.exe", "/evil.exe", "C:/evil.exe", "Profile-Wrap/../../evil", "Other/a", "Profile-Wrap\\..\\..\\evil"])
def test_a_name_that_leaves_the_folder_is_refused(tmp_path, name):
    with pytest.raises(su.UpdateError):
        su.unpack(archive(GOOD + [name]), tmp_path / "t")
    assert not (tmp_path / "t").exists()


def test_an_archive_without_the_app_is_refused(tmp_path):
    with pytest.raises(su.UpdateError):
        su.unpack(archive(["Profile-Wrap/readme.txt"]), tmp_path / "t")


def test_only_files_of_this_repository_with_a_published_hash_can_be_installed(tmp_path):
    folder = app(tmp_path / "a", "old")
    good = {"name": "p-9.9.9-windows-x64.zip", "size": 5, "digest": "sha256:ab",
            "browser_download_url": updates.URL_PREFIX + "releases/download/v9.9.9/p.zip"}
    rel = {"tag_name": "v9.9.9", "assets": [good, {**good, "browser_download_url": "https://evil.example/p.zip"}]}
    slim = updates.parse_releases([rel])[0]
    assert len(slim["assets"]) == 1 and su.installable(status(slim["assets"][0]), folder)
    assert not su.installable(status({**slim["assets"][0], "digest": ""}), folder)
    assert not su.installable(status(slim["assets"][0]))  # not the desktop app: nothing to replace


def test_a_redirect_to_another_host_is_refused(monkeypatch):
    real, seen = http.request, []

    def fake(method, url, **kw):
        seen.append(url)
        if len(seen) == 1:
            return http.Response(302, {"location": "https://evil.example/p.zip"}, b"")
        return real(method, url, **kw)
    monkeypatch.setattr(su.http, "request", fake)
    with pytest.raises(su.UpdateError) as e:
        su._fetch("https://github.com/a")
    assert e.value.code == "net" and "allowlist" in str(e.value)


def test_swap_keeps_one_backup(tmp_path):
    old, new = app(tmp_path / "App", "old"), app(tmp_path / "new", "new")
    app(tmp_path / "App-previous", "older")
    backup = su.swap(new, old)
    assert (old / su.EXE).read_text() == "new" and (backup / su.EXE).read_text() == "old"


def test_swap_never_deletes_a_folder_that_is_not_its_backup(tmp_path):
    old, new = app(tmp_path / "App", "old"), app(tmp_path / "new", "new")
    (tmp_path / "App-previous").mkdir()
    (tmp_path / "App-previous" / "mine.txt").write_text("keep")
    with pytest.raises(OSError):
        su.swap(new, old)
    assert (old / su.EXE).read_text() == "old" and (tmp_path / "App-previous" / "mine.txt").read_text() == "keep"


def test_a_copy_that_fails_halfway_brings_the_old_app_back(tmp_path, monkeypatch):
    old, new = app(tmp_path / "App", "old"), app(tmp_path / "new", "new")

    def half(src, dst):
        dst.mkdir()
        raise OSError("disk full")
    monkeypatch.setattr(su.shutil, "copytree", half)
    with pytest.raises(OSError):
        su.swap(new, old)
    assert (old / su.EXE).read_text() == "old"


class Child:
    def __init__(self, code=None):
        self.code, self.killed = code, False

    def poll(self):
        return self.code

    def kill(self):
        self.killed, self.code = True, 1

    def wait(self, _s):
        return self.code


def run_finish(tmp_path, child, healthy, wait=True):
    old, new, started = app(tmp_path / "App", "old"), app(tmp_path / "new", "new"), []
    su.write_job(state="install", version="9.9.9", healthy=None)

    def start(argv, cwd):
        started.append((argv, (old / su.EXE).read_text()))
        if healthy and len(started) == 1:
            su.write_job(healthy="9.9.9")
        return child
    rc = su.finish(["1", str(old), su.WINDOW_EXE, "gui"], wait=lambda pid: wait, start=start, new=new, health_s=0.5)
    return rc, (old / su.EXE).read_text(), started, su.read_job()


def test_finish_installs_and_reopens_with_the_same_arguments(tmp_path):
    rc, text, started, job = run_finish(tmp_path, Child(), True)
    assert rc == 0 and text == "new" and job["state"] == "done"
    assert started[0][0][1:] == ["gui"] and started[0][1] == "new"


@pytest.mark.parametrize("child", [Child(), Child(3)])
def test_a_new_version_that_does_not_open_is_rolled_back(tmp_path, child):
    rc, text, started, job = run_finish(tmp_path, child, False)
    assert rc == 1 and text == "old" and job["error"] == "rollback"
    assert [s[1] for s in started] == ["new", "old"]


def test_nothing_is_touched_while_the_app_is_still_running(tmp_path):
    rc, text, started, job = run_finish(tmp_path, Child(), True, wait=False)
    assert rc == 1 and text == "old" and not started and job["error"] == "replace"


def test_the_button_runs_every_step_and_then_closes_the_app(tmp_path, monkeypatch):
    data, closed, order = archive(GOOD), [], []
    monkeypatch.setattr(su, "_fetch", lambda url: data)
    monkeypatch.setattr(su, "selftest", lambda a: order.append("selftest"))
    monkeypatch.setattr(su, "launch", lambda argv, cwd: order.append(argv[1]))
    inst = su.Installer(lambda: closed.append(1), app(tmp_path / "App", "old"))
    inst.start(status(asset(data)))
    inst._thread.join(5)
    assert order == ["selftest", su.FLAG] and closed == [1] and su.read_job()["state"] == "install"


def test_a_bad_download_never_closes_the_app(tmp_path, monkeypatch):
    data, closed = archive(GOOD), []
    monkeypatch.setattr(su, "_fetch", lambda url: data + b"!")
    inst = su.Installer(lambda: closed.append(1), app(tmp_path / "App", "old"))
    inst.start(status(asset(data)))
    inst._thread.join(5)
    assert not closed and su.read_job()["error"] == "match"


def test_the_window_reports_itself_only_while_an_update_waits():
    su.report_open()
    assert su.read_job() == {}
    su.write_job(state="install", version="9.9.9")
    su.report_open()
    assert su.read_job()["healthy"] == su.__version__

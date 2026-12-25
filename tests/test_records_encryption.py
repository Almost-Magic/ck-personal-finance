import os
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _start(data_dir, port):
    env = dict(os.environ, CKPF_DATA_DIR=str(data_dir), PORT=str(port), PF_DEMO_MODE="1")
    kwargs = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs,
    )
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1).read()
            return proc
        except Exception:
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError("server did not start")


def _req(port, path, body=None, method=None):
    import json
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method or ("POST" if data is not None else "GET"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _stop(proc):
    if os.name == "nt":
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
            proc.wait(timeout=20)
            return
        except Exception:
            pass
    proc.terminate()
    proc.wait(timeout=20)


def test_records_encryption_round_trip(tmp_path):
    data = tmp_path / "data"
    port = 5191
    p = _start(data, port)
    try:
        st, _ = _req(port, "/api/personal-finance/vault")
        assert st == 200
        st, _ = _req(port, "/api/personal-finance/vault/records/enable", {"password": "correct horse"})
        assert st == 200, _
    finally:
        _stop(p)
    assert (data / "personal-finance.sqlite3.enc").exists()
    assert not (data / "personal-finance.sqlite3").exists()
    raw = (data / "personal-finance.sqlite3.enc").read_bytes()
    assert raw.startswith(b"CKPFDB1") and b"SQLite format 3" not in raw

    p = _start(data, port)
    try:
        st, body = _req(port, "/api/personal-finance/vault")
        assert st == 423, (st, body)
        st, _ = _req(port, "/api/personal-finance/unlock-records", {"password": "wrong password"})
        assert st in (401, 403)
        st, _ = _req(port, "/api/personal-finance/unlock-records", {"password": "correct horse"})
        assert st == 200, _
        st, _ = _req(port, "/api/personal-finance/vault")
        assert st == 200
        conn = sqlite3.connect(data / "personal-finance.sqlite3")
        tables = [r[0] for r in conn.execute("select name from sqlite_master where type='table'")]
        conn.close()
        assert tables
        st, _ = _req(port, "/api/personal-finance/vault/records/disable", {"password": "correct horse"})
        assert st == 200
    finally:
        _stop(p)
    assert not (data / "personal-finance.sqlite3.enc").exists()
    assert (data / "personal-finance.sqlite3").exists()


def test_session_only_discards_changes(tmp_path):
    data = tmp_path / "data"
    port = 5192
    p = _start(data, port)
    try:
        assert _req(port, "/api/personal-finance/session-only?enabled=true", method="POST")[0] == 200
    finally:
        _stop(p)
    before = (data / "personal-finance.sqlite3").read_bytes()
    p = _start(data, port)
    try:
        assert (data / "session-only.snapshot.sqlite3").exists()
        conn = sqlite3.connect(data / "personal-finance.sqlite3")
        conn.execute("create table if not exists ck_test_marker(x)")
        conn.execute("insert into ck_test_marker values (1)")
        conn.commit()
        conn.close()
    finally:
        _stop(p)
    conn = sqlite3.connect(data / "personal-finance.sqlite3")
    names = [r[0] for r in conn.execute("select name from sqlite_master where name='ck_test_marker'")]
    conn.close()
    assert not names
    assert not (data / "session-only.snapshot.sqlite3").exists()
    assert before[:16] == (data / "personal-finance.sqlite3").read_bytes()[:16]

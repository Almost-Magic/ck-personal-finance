import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("CKPF_DATA_DIR", str(data))
    monkeypatch.setenv("PORT", "5002")
    for name in list(sys.modules):
        if name == "server" or name.startswith("app"):
            del sys.modules[name]
    import importlib
    import app.config as config
    importlib.reload(config)
    from fastapi.testclient import TestClient
    import server
    importlib.reload(server)
    with TestClient(server.app) as test_client:
        yield test_client

import asyncio
import json
import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from app import app
from cli import cli
from core import approve, scan

run = asyncio.run
runner = CliRunner()


@pytest.fixture
def release(tmp_path):
    root = tmp_path / "input"
    root.mkdir()
    (root / "requirements.txt").write_bytes(b"alpha==1.2\n")
    (root / "config").write_bytes(b"debug=false")
    ref = tmp_path / "baseline.json"
    run(approve(root, ref))
    return root, ref


def test_simulation():
    result = runner.invoke(cli, ["verify", "--simulate", "--json"])
    assert result.exit_code == 1
    assert json.loads(result.stdout)["counts"] == dict(added=1, changed=1, pin=1, secret=1)
    assert "SYNTHETIC" not in result.stdout


def test_cli(release):
    root, ref = release
    args = ["verify", "--root", str(root), "--baseline", str(ref)]
    assert runner.invoke(cli, args).exit_code == 0
    assert runner.invoke(cli, ["snapshot", str(root), str(ref)]).exit_code == 2
    assert runner.invoke(cli, args + ["--simulate"]).exit_code == 2


def test_drift(release):
    root, ref = release
    (root / "config").unlink()
    (root / "requirements.txt").write_bytes(b"Foo_Bar==1\nfoo-bar==2\n")
    (root / "extra").write_bytes(b'{"password":"FAKE_ONLY"}')
    first = run(scan(root, ref, workers=1))
    assert first == run(scan(root, ref, workers=16))
    assert first["counts"] == dict(added=1, removed=1, changed=1, duplicate=1, secret=1)


@pytest.mark.parametrize("data", [b"\xff", b"\x00", b"x"*1048577])
def test_unsupported(release, data):
    root, ref = release
    (root / "config").write_bytes(data)
    with pytest.raises(ValueError):
        run(scan(root, ref))


def test_link(release):
    root, ref = release
    try:
        (root / "alias").symlink_to(ref)
    except OSError:
        pytest.skip("Symlinks unavailable")
    with pytest.raises(ValueError):
        run(scan(root, ref))


def test_bad_policy(release):
    root, ref = release
    ref.write_text('{"a":"1","a":"2"}')
    with pytest.raises(ValueError):
        run(scan(root, ref))
    with pytest.raises(ValueError):
        run(approve(root, root / "bad"))


def test_limit(release):
    root, ref = release
    (root / "requirements.txt").write_bytes(b"alpha>=1\n"*250)
    r = run(scan(root, ref))
    assert r["total"] == 251 and len(r["findings"]) == 200
    with pytest.raises(ValueError):
        run(approve(root, ref.parent / "new"))


def test_ui(monkeypatch):
    monkeypatch.setenv("MODE", "simulate")
    with TestClient(app) as c:
        assert "hx-trigger" in c.get("/").text
        assert "BLOCK" in c.get("/panel").text
        r = c.get("/api/report")
        assert r.json()["total"] == 4
        assert "settings.ini" not in r.text
        assert c.post("/api/report").status_code == 405
        assert c.get("/", headers={"Host": "invalid.example"}).status_code == 400


def test_live(release, monkeypatch):
    root, ref = release
    for k, v in dict(MODE="live", INPUT=root, BASELINE=ref).items():
        monkeypatch.setenv(k, str(v))
    with TestClient(app) as c:
        assert c.get("/api/report").json()["status"] == "pass"
        ref.unlink()
        from app import refresh
        c.portal.call(refresh, app)
        assert c.get("/api/report").json()["status"] == "error"

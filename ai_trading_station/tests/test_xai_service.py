"""Local service: token, localhost binding, command shape checks, static path traversal."""
import json
import urllib.request
from urllib.error import HTTPError

import pytest

from xai import commands as C, service as S

TOKEN = "t" * 32


@pytest.fixture
def srv(tmp_path):
    (tmp_path / "files").mkdir()
    st = tmp_path / "dist"
    st.mkdir()
    (st / "index.html").write_text("<html>ok</html>")
    (tmp_path / "secret.txt").write_text("nope")
    (tmp_path / "files" / "brain_state.json").write_text(json.dumps({"robot": "WAIT"}))
    (tmp_path / "files" / "exec_state.json").write_text(json.dumps({"status": "READY", "executed": "a,b"}))
    s = S.serve(tmp_path / "files", TOKEN, 0, st)
    yield s, tmp_path
    s.shutdown()


def req(s, path, data=None, token=TOKEN):
    r = urllib.request.Request(f"http://127.0.0.1:{s.server_address[1]}{path}", data=data,
                               headers={"X-XAI-Token": token} if token else {})
    try:
        with urllib.request.urlopen(r, timeout=5) as f:
            return f.status, f.read()
    except HTTPError as e:
        return e.code, e.read()


def test_binds_localhost_only(srv):
    assert srv[0].server_address[0] == "127.0.0.1"
    with pytest.raises(ValueError):
        S.serve(srv[1], "short", 0)


def test_state_requires_token(srv):
    s, _ = srv
    assert req(s, "/api/state", token="wrong")[0] == 401
    code, body = req(s, "/api/state")
    d = json.loads(body)
    assert code == 200 and d["brain"]["robot"] == "WAIT" and "executed" not in d["executor"]


def test_command_queued_and_duplicate(srv):
    s, tmp = srv
    wire = C.make("PAUSE", {}, "cmd123456", 1_800_000_000, b"user-secret").encode()
    code, body = req(s, "/api/command", wire)
    assert code == 202 and (tmp / "files" / "cmd_cmd123456.json").read_bytes() == wire
    assert req(s, "/api/command", wire)[0] == 409


@pytest.mark.parametrize("body", [b"{}", b"not json", json.dumps({"hmac": "x", "payload": "{}"}).encode(),
                                  json.dumps({"hmac": "a" * 64, "payload": json.dumps(
                                      {"schema": "xai.command", "source": "dashboard_user", "command_id": "../../x"})}).encode(),
                                  json.dumps({"hmac": "a" * 64, "payload": json.dumps(
                                      {"schema": "xai.command", "source": "ai", "command_id": "abcdef1"})}).encode(),
                                  b"x" * 5000])
def test_command_rejected(srv, body):
    s, tmp = srv
    assert req(s, "/api/command", body)[0] == 400
    assert not list((tmp / "files").glob("cmd_*"))


def test_static_and_traversal(srv):
    s, _ = srv
    assert req(s, "/", token=None)[1] == b"<html>ok</html>"
    assert req(s, "/../secret.txt", token=None)[0] == 404
    assert req(s, "/%2e%2e/secret.txt", token=None)[0] == 404

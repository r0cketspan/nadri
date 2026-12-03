"""WebSocket 접속과 메시지 (v02 U1~U6)."""

import json
import struct

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from nadri.voice.main import build_app
from nadri.voice.session import audio_frames
from tests.conftest import make_settings
from tests.voice.fakes import RATE, SPEECH, FakeModels

ORIGIN = {"origin": "http://localhost:8080"}


@pytest.fixture
def models():
    """가짜 모델."""
    return FakeModels()


@pytest.fixture
def client(models):
    """켜진 서버."""
    with TestClient(build_app(make_settings(), models)) as c:
        yield c


def ready(ws):
    """ready가 올 때까지 받는다(준비 중 안내는 올 수도 있다)."""
    while (msg := ws.receive_json())["type"] == "loading":
        pass
    assert msg == {"type": "ready", "sample_rate": RATE}


@pytest.mark.parametrize("headers", [{}, {"origin": "http://evil.example"}, {"origin": "null"}])
def test_wrong_origin_is_refused(client, headers):
    """U1: Origin이 없거나 다르면 받기 전에 닫는다(uvicorn에서 403)."""
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws", headers=headers):
        pass


@pytest.mark.parametrize("origin", ["http://localhost:8080", "http://127.0.0.1:8080"])
def test_allowed_origin(client, origin):
    """U2: 허용한 주소는 연결된다."""
    with client.websocket_connect("/ws", headers={"origin": origin}) as ws:
        ready(ws)


def test_loading_then_ready(client, models):
    """U3: 준비 전이면 loading 다음 ready."""
    models.gate.clear()
    with TestClient(build_app(make_settings(), models)) as c:
        with c.websocket_connect("/ws", headers=ORIGIN) as ws:
            assert ws.receive_json() == {"type": "loading"}
            models.gate.set()
            assert ws.receive_json()["type"] == "ready"


def test_new_connection_replaces_old(client):
    """U4: 새 접속이 옛 접속을 대신한다."""
    with client.websocket_connect("/ws", headers=ORIGIN) as old:
        ready(old)
        with client.websocket_connect("/ws", headers=ORIGIN) as new:
            assert old.receive_json() == {"type": "end", "reason": "replaced"}
            ready(new)
            new.send_json({"type": "start"})
            new.send_json({"type": "ptt_down"})
            assert new.receive_json() == {"type": "state", "value": "listening"}


def test_bad_messages_are_dropped(client, models):
    """U5: 큰 JSON, 모르는 메시지, 크기가 다른 소리를 버리고 통화를 유지한다."""
    with client.websocket_connect("/ws", headers=ORIGIN) as ws:
        ready(ws)
        ws.send_json({"type": "start"})
        ws.send_text(json.dumps({"type": "ptt_down", "pad": "가" * 4096}, ensure_ascii=False))
        for text in ("{", "[1]", "[" * 4000, '"x"', '{"type":"unknown"}', '{"type":["start"]}', '{"type":"played"}'):
            ws.send_text(text)
        ws.send_bytes(SPEECH[:-1])
        ws.send_bytes(SPEECH)
        ws.send_json({"type": "ptt_down"})
        assert ws.receive_json() == {"type": "state", "value": "listening"}
        assert ws.receive_json()["type"] == "transcript"
        assert models.stt.streams[0].pcm == SPEECH


def test_stop_closes(client):
    """종료하면 연결을 닫는다."""
    with client.websocket_connect("/ws", headers=ORIGIN) as ws:
        ready(ws)
        ws.send_json({"type": "stop"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_audio_header_and_end_mark():
    """U6: 머리글은 빅엔디언 8바이트, 0.2초씩, 끝에는 머리글만."""
    pcm = bytes(range(250)) * 20  # 2500샘플 = 0.25초
    frames = list(audio_frames(1, 258, pcm, RATE))
    head = b"\x00\x00\x00\x01\x00\x00\x01\x02"
    assert head == struct.pack(">II", 1, 258)
    assert [f[:8] for f in frames] == [head] * 3
    assert [len(f) - 8 for f in frames] == [4000, 1000, 0]
    assert b"".join(f[8:] for f in frames) == pcm

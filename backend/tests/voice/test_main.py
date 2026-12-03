"""서버 준비 상태 (v02 U17)."""

import time

import pytest
from fastapi.testclient import TestClient

from nadri.voice import main
from tests.conftest import make_settings
from tests.voice.fakes import FakeModels


def test_health_before_and_after_ready():
    """U17: 준비 전 503, 뒤 200."""
    models = FakeModels()
    models.gate.clear()
    with TestClient(main.build_app(make_settings(), models)) as client:
        assert client.get("/health").status_code == 503
        models.gate.set()
        for _ in range(100):
            if client.get("/health").status_code == 200:
                return
            time.sleep(0.02)
        pytest.fail("준비되지 않음")


async def test_load_failure_ends_process(monkeypatch):
    """모델을 못 올리면 오류 코드로 끝낸다."""
    models, codes = FakeModels(), []

    def fail():
        """모델 준비 실패."""
        raise RuntimeError("GPU 없음")

    def fake_exit(code):
        """끝내는 대신 기록하고 멈춘다."""
        codes.append(code)
        raise SystemExit

    models.load = fail
    monkeypatch.setattr(main.os, "_exit", fake_exit)
    with pytest.raises(SystemExit):
        await main.load_models(main.VoiceState(make_settings(), models))
    assert codes == [1]

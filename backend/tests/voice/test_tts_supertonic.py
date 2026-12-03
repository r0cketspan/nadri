"""Supertonic 합성 단위 테스트 (v01 U9~U12). 가짜 패키지를 끼워 넣는다."""

import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

from nadri.voice.tts.supertonic import SupertonicTts, to_pcm16
from tests.conftest import make_settings

GPU, CPU = "CUDAExecutionProvider", "CPUExecutionProvider"
SESSIONS = ("dp_ort", "text_enc_ort", "vector_est_ort", "vocoder_ort")


@pytest.fixture
def fake(monkeypatch):
    """가짜 torch·onnxruntime·supertonic. providers를 바꿔 세션 장치를 정한다."""
    state = SimpleNamespace(providers={n: [GPU, CPU] for n in SESSIONS}, preloaded=0, calls=[])

    class FakeTTS:
        """가짜 TTS."""

        sample_rate = 44100

        def __init__(self):
            """세션 4개를 만든다."""
            self.model = SimpleNamespace(
                **{n: SimpleNamespace(get_providers=lambda n=n: state.providers[n]) for n in SESSIONS}
            )

        def get_voice_style(self, name):
            """목소리 이름을 그대로 돌려준다."""
            return f"style:{name}"

        def synthesize(self, text, **kwargs):
            """인자를 기록하고 무음을 돌려준다."""
            state.calls.append((text, kwargs))
            return np.zeros((1, 10), dtype=np.float32), np.array([0.1])

    def preload():
        """불린 횟수를 센다."""
        state.preloaded += 1

    ort = ModuleType("onnxruntime")
    ort.preload_dlls = preload
    pkg, loader = ModuleType("supertonic"), ModuleType("supertonic.loader")
    loader.DEFAULT_ONNX_PROVIDERS = [CPU]
    pkg.TTS, pkg.loader = FakeTTS, loader
    for name, module in {
        "torch": ModuleType("torch"), "onnxruntime": ort, "supertonic": pkg, "supertonic.loader": loader,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    state.loader = loader
    return state


def test_gpu_load(fake):
    """GPU 우선으로 바꾸고 올린다."""
    tts = SupertonicTts(make_settings())
    tts.load()
    assert fake.preloaded == 1 and fake.loader.DEFAULT_ONNX_PROVIDERS == [GPU, CPU]
    assert tts.sample_rate == 44100


@pytest.mark.parametrize("name", SESSIONS)
def test_one_cpu_session_fails(fake, name):
    """U9: 세션 하나라도 CPU면 오류."""
    fake.providers[name] = [CPU]
    with pytest.raises(RuntimeError, match=name):
        SupertonicTts(make_settings()).load()


def test_cpu_leaves_gpu_settings(fake):
    """U10: CPU면 GPU 설정을 건드리지 않는다."""
    fake.providers = {n: [CPU] for n in SESSIONS}
    SupertonicTts(make_settings(tts_device="cpu")).load()
    assert fake.preloaded == 0 and fake.loader.DEFAULT_ONNX_PROVIDERS == [CPU]


def test_synthesize_options(fake):
    """한국어, 정한 목소리와 단계 수로 합성한다."""
    tts = SupertonicTts(make_settings(tts_voice="M2", tts_steps=5))
    tts.load()
    assert tts.synthesize("안녕") == bytes(20)
    assert fake.calls == [("안녕", {"voice_style": "style:M2", "total_steps": 5, "lang": "ko"})]


def test_pcm_is_clipped():
    """U11: 범위를 넘는 값은 잘라 16비트로 바꾼다."""
    pcm = to_pcm16(np.array([[0.0, 2.0, -2.0, 0.5]], dtype=np.float32))
    assert np.frombuffer(pcm, dtype="<i2").tolist() == [0, 32767, -32767, 16383]


@pytest.mark.parametrize("text", ["", "  \n"])
def test_empty_text(text):
    """U12: 빈 글은 ValueError."""
    with pytest.raises(ValueError):
        SupertonicTts(make_settings()).synthesize(text)

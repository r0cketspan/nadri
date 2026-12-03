"""Nemotron 전사 단위 테스트 (v01 U3~U8). 진짜 모델 대신 가짜 generate를 쓴다."""

import threading

import pytest

from nadri.voice.stt import nemotron
from nadri.voice.stt.base import SttError
from nadri.voice.stt.nemotron import ChunkPlan, NemotronStt
from tests.conftest import make_settings

# 실제 모델(0.32초 단위)과 같은 값
PLAN = ChunkPlan(first_samples=4040, samples=5472, first_frames=25, frames=32, hop_length=160, n_fft=512)
# 첫 조각 다음 조각들의 시작 위치
SECOND, THIRD = 25 * 160 - 256, 57 * 160 - 256


class FakeTokens(list):
    """텐서처럼 flatten().tolist()가 되는 목록."""

    def flatten(self):
        """자기 자신."""
        return self

    def tolist(self):
        """보통 목록."""
        return list(self)


class FakeStt(NemotronStt):
    """조각을 받을 때마다 토큰 하나를 내는 가짜 모델."""

    plan = PLAN

    def __init__(self):
        """받은 조각과 실행 순서를 기록한다."""
        super().__init__(make_settings())
        self.chunks: list[tuple[bytes, bool]] = []
        self.log: list[str] = []
        self.gate = threading.Event()  # 닫혀 있으면 토큰을 내기 전에 멈춰 있다
        self.gate.set()
        self.entered = threading.Event()
        self.error: Exception | None = None

    def encode(self, pcm, first):
        """조각을 기록한다."""
        self.chunks.append((pcm, first))
        return pcm

    def generate(self, first, rest, sink):
        """조각마다 토큰 1개. 실제처럼 rest가 끝나면 끝난다."""
        self.log.append("start")
        self.entered.set()
        if self.error:
            raise self.error
        sink.put(FakeTokens([0]))
        self.gate.wait(5)
        sink.put(FakeTokens([1]))
        for _ in rest:
            sink.put(FakeTokens([1]))
        self.log.append("end")

    def decode(self, ids):
        """토큰 1의 개수만큼 '가'."""
        return "가" * sum(ids)


def samples(n):
    """위치를 알아볼 수 있는 PCM n샘플 (샘플 값 = 위치+1)."""
    return b"".join((i + 1).to_bytes(2, "little") for i in range(n))


def part(pcm, start, end):
    """샘플 start~end 구간."""
    return pcm[start * 2 : end * 2]


def test_chunks_are_cut_at_model_positions():
    """U3: 작은 소리를 여러 번 넣어도 조각의 크기와 시작 위치가 맞다."""
    stt, pcm = FakeStt(), samples(THIRD + 5472)
    stream = stt.open(lambda _: None)
    for i in range(0, len(pcm), 1024):
        stream.feed(pcm[i : i + 1024])
    stream.finish()
    assert stt.chunks[:3] == [
        (part(pcm, 0, 4040), True),
        (part(pcm, SECOND, SECOND + 5472), False),
        (part(pcm, THIRD, THIRD + 5472), False),
    ]


def test_finish_pads_last_chunk_with_silence():
    """U4: 덜 찬 마지막 조각은 무음으로 채워 들어간다."""
    stt, pcm = FakeStt(), samples(5000)
    stream = stt.open(lambda _: None)
    stream.feed(pcm)
    assert stream.finish() == "가가"
    last, first = stt.chunks[-1]
    assert not first and len(last) == 5472 * 2
    assert last == part(pcm, SECOND, 5000) + bytes((SECOND + 5472 - 5000) * 2)


def test_finish_shorter_than_first_chunk():
    """U4: 첫 조각보다 짧아도 무음으로 채운다."""
    stt = FakeStt()
    stream = stt.open(lambda _: None)
    stream.feed(samples(10))
    stream.finish()
    assert [(len(c), f) for c, f in stt.chunks] == [(4040 * 2, True)]


def test_partial_is_whole_text():
    """on_partial은 지금까지의 전체 글로, 바뀔 때만 불린다."""
    stt, got = FakeStt(), []
    stream = stt.open(got.append)
    stream.feed(samples(THIRD + 5472))
    stream.finish()
    assert got == ["가", "가가", "가가가", "가가가가"]


def test_cancel_drops_late_text():
    """U5: cancel 뒤 늦게 나온 글은 알리지 않는다."""
    stt, got = FakeStt(), []
    stt.gate.clear()
    stream = stt.open(got.append)
    stream.feed(samples(4040))
    assert stt.entered.wait(5)
    stream.cancel()
    stt.gate.set()
    stream._join()
    assert got == []


def test_cancel_before_first_chunk_skips_model():
    """U5: 소리가 들어오기 전에 끊으면 모델을 부르지 않는다."""
    stt = FakeStt()
    stream = stt.open(lambda _: None)
    stream.cancel()
    stream._join()
    assert stt.log == [] and stream._error is None


def test_open_waits_for_cancelled_stream():
    """U6: cancel 뒤 바로 open하면 앞 스레드가 끝난 다음 시작한다."""
    stt = FakeStt()
    stt.gate.clear()
    first = stt.open(lambda _: None)
    first.feed(samples(4040))
    assert stt.entered.wait(5)
    first.cancel()
    threading.Timer(0.1, stt.gate.set).start()
    second = stt.open(lambda _: None)
    assert not first._thread.is_alive()
    second.feed(samples(4040))
    second.finish()
    assert stt.log == ["start", "end", "start", "end"]


def test_model_error_becomes_stt_error():
    """U7: 모델 스레드 오류는 finish가 SttError로 알린다."""
    stt = FakeStt()
    stt.error = ValueError("모델 오류")
    stream = stt.open(lambda _: None)
    stream.feed(samples(4040))
    with pytest.raises(SttError) as e:
        stream.finish()
    assert isinstance(e.value.__cause__, ValueError)


def test_timeout_becomes_stt_error(monkeypatch):
    """U8: 모델이 제한 시간 안에 안 끝나면 SttError."""
    monkeypatch.setattr(nemotron, "FINISH_TIMEOUT_S", 0.05)
    stt = FakeStt()
    stt.gate.clear()
    stream = stt.open(lambda _: None)
    stream.feed(samples(4040))
    with pytest.raises(SttError):
        stream.finish()
    stt.gate.set()

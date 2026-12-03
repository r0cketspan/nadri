"""통화 상태와 턴 (v02 U7~U15)."""

import asyncio
import logging
import struct

import pytest

from nadri.voice import session as session_mod
from nadri.voice.session import CallSession, split_sentences
from tests.conftest import make_settings
from tests.voice.fakes import QUIET, SPEECH, FakeModels


class Call:
    """시작된 통화와 브라우저로 나간 것들."""

    def __init__(self, text="안녕하세요.", **settings):
        """가짜 모델로 통화를 시작한다."""
        self.models = FakeModels(text)
        self.sent = []
        self.session = CallSession(self.models, make_settings(**settings), self.sent.append)
        self.session.on_message({"type": "start"})

    @property
    def json(self):
        """나간 JSON 메시지."""
        return [m for m in self.sent if isinstance(m, dict)]

    @property
    def states(self):
        """나간 상태 순서."""
        return [m["value"] for m in self.json if m["type"] == "state"]

    def of(self, kind):
        """종류가 kind인 메시지."""
        return [m for m in self.json if m["type"] == kind]

    def send(self, kind, **rest):
        """브라우저 메시지를 보낸다."""
        self.session.on_message({"type": kind, **rest})

    def talk(self, frames=3, pcm=SPEECH):
        """누르고 말한 뒤 뗀다."""
        self.send("ptt_down")
        for _ in range(frames):
            self.session.on_audio(pcm)
        self.send("ptt_up")

    async def until(self, check):
        """조건이 될 때까지 최대 2초 기다린다."""
        for _ in range(400):
            if check():
                return
            await asyncio.sleep(0.005)
        pytest.fail(f"조건이 되지 않음: {self.json}")

    async def finish(self, seq=1):
        """마지막 문장의 소리가 나간 뒤 재생 끝을 알리고 대기를 기다린다."""
        await self.until(lambda: struct.pack(">II", 1, seq) in self.sent)
        self.send("played", turn=1, seq=seq, event="end")
        await self.until(lambda: self.states[-1] == "idle")


async def test_turn_flow():
    """U7: 누름 → 소리 → 뗌 → 읽기 → 대기."""
    call = Call("안녕하세요. 반가워요!")
    call.talk()
    await call.finish(seq=2)
    assert call.states == ["listening", "thinking", "speaking", "idle"]
    assert [(m["seq"], m["text"]) for m in call.of("say")] == [(1, "안녕하세요."), (2, "반가워요!")]
    transcripts = call.of("transcript")
    assert transcripts[-1] == {"type": "transcript", "turn": 1, "text": "안녕하세요. 반가워요!", "final": True}
    assert transcripts[0]["text"] == "중간" and not transcripts[0]["final"]


async def test_preroll_is_transcribed():
    """U8: 누르기 전 0.5초(16조각)까지 전사에 들어간다."""
    call = Call()
    for _ in range(30):
        call.session.on_audio(SPEECH)
    call.talk(frames=2)
    await call.finish()
    assert len(call.models.stt.streams[0].pcm) == (16 + 2) * 1024


async def test_audio_before_start_is_ignored():
    """시작 전 소리와 버튼은 버린다."""
    call = Call()
    call.session._started = False
    call.talk()
    assert call.json == []


async def test_no_speech_goes_idle():
    """U9: 말소리가 없으면 전사를 버리고 대기."""
    call = Call()
    call.talk(pcm=QUIET)
    await call.until(lambda: call.states == ["listening", "thinking", "idle"])
    await call.until(lambda: call.models.stt.streams[0].cancelled.is_set())
    assert call.of("say") == []


async def test_empty_transcript_goes_idle():
    """U9: 전사가 비면 합성 없이 대기."""
    call = Call(text="  ")
    call.talk()
    await call.until(lambda: call.states == ["listening", "thinking", "idle"])
    assert call.models.tts.texts == []


async def test_ptt_ignored_while_speaking():
    """U10: 말하는 중에는 버튼을 무시한다."""
    call = Call()
    call.talk()
    await call.until(lambda: call.states[-1] == "speaking")
    call.send("ptt_down")
    await call.finish()
    assert call.states == ["listening", "thinking", "speaking", "idle"]


async def test_long_press_ends_itself():
    """U11: 최대 시간이 지나면 떼지 않아도 끝난다."""
    call = Call(ptt_max_s=0.1)
    call.send("ptt_down")
    for _ in range(4):  # 128ms
        call.session.on_audio(SPEECH)
    assert call.states == ["listening", "thinking"]
    await call.finish()


async def test_missing_played_times_out(monkeypatch):
    """U12: 재생 알림이 없으면 소리 길이 + 3초 뒤 대기. 시간은 가짜."""
    waits = []

    async def fake_wait_for(coro, timeout):
        """기다리지 않고 시간 초과."""
        waits.append(timeout)
        coro.close()
        raise TimeoutError

    monkeypatch.setattr(session_mod.asyncio, "wait_for", fake_wait_for)
    call = Call("하나. 둘.")
    call.talk()
    await call.until(lambda: call.states[-1] == "idle")
    assert waits == [pytest.approx(0.5 * 2 + 3)]


async def test_played_of_other_sentence_is_ignored():
    """앞 문장의 재생 끝으로는 대기로 가지 않는다."""
    call = Call("하나. 둘.")
    call.talk()
    await call.until(lambda: struct.pack(">II", 1, 2) in call.sent)
    for wrong in ({"seq": 1, "event": "end"}, {"seq": 2, "event": "start"}):
        call.send("played", turn=1, **wrong)
    await asyncio.sleep(0.02)
    assert call.states[-1] == "speaking"
    await call.finish(seq=2)


async def test_tts_failure_still_shows_text():
    """U13: 합성이 실패해도 글은 모두 보내고 대기."""
    call = Call("하나. 둘.")
    call.models.tts.error = RuntimeError("합성 오류")
    call.talk()
    await call.until(lambda: call.states[-1] == "idle")
    assert [m["text"] for m in call.of("say")] == ["하나.", "둘."]
    assert len(call.of("error")) == 1
    assert not any(isinstance(m, bytes) for m in call.sent)


async def test_stt_failure_is_reported():
    """전사가 실패하면 안내하고 대기. 다음 턴은 된다."""
    call = Call()

    def fail(on_partial):
        """열기 실패."""
        raise RuntimeError("전사 오류")

    real, call.models.stt.open = call.models.stt.open, fail
    call.talk()
    await call.until(lambda: call.states[-1] == "idle")
    assert len(call.of("error")) == 1
    call.models.stt.open = real
    call.talk()
    await call.until(lambda: call.states[-1] == "speaking")
    await call.session.close()


async def test_close_cancels_everything():
    """U14: 끊기면 전사를 취소하고 남은 작업이 없다."""
    call = Call()
    call.models.stt.gate.clear()
    call.talk()
    await asyncio.sleep(0.02)
    await call.session.close()
    assert call.models.stt.streams[0].cancelled.is_set()
    assert asyncio.all_tasks() == {asyncio.current_task()}


async def test_close_while_listening():
    """U14: 듣는 중에 끊겨도 전사를 취소한다."""
    call = Call()
    call.send("ptt_down")
    await call.session.close()
    assert call.models.stt.streams[0].cancelled.is_set()


async def test_audio_flows_while_transcribing():
    """U15: 전사가 오래 걸려도 소리를 계속 받는다."""
    call = Call()
    call.models.stt.gate.clear()
    call.talk()
    await asyncio.sleep(0.02)
    for _ in range(16):
        call.session.on_audio(QUIET)
    assert call.states == ["listening", "thinking"]
    assert [p for p, _ in call.session._preroll] == [QUIET] * 16
    call.models.stt.gate.set()
    await call.finish()


async def test_self_hear_is_logged(caplog):
    """A3: 말하는 중 0.3초 이상 이어진 말소리만 센다."""
    caplog.set_level(logging.INFO)
    call = Call()
    call.talk()
    await call.until(lambda: call.states[-1] == "speaking")
    for pcm in [SPEECH] * 12 + [QUIET] + [SPEECH] * 9:  # 384ms 한 번, 288ms 한 번
        call.session.on_audio(pcm)
    await call.finish()
    assert "self_hear count=1 max_ms=384" in caplog.text


def test_split_sentences():
    """공백이 이어질 때만 나눈다(3.5는 그대로)."""
    assert split_sentences(" 3.5km예요. 가 볼까요?  네 ") == ["3.5km예요.", "가 볼까요?", "네"]

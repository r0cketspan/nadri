"""통화 하나의 상태와 턴 — 누르고 말하면 전사하고, 그 글을 그대로 읽어 준다."""

import asyncio
import logging
import re
import struct
from collections import deque
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

from nadri.core.config import Settings
from nadri.voice.stt.base import SttProvider, SttStream
from nadri.voice.tts.base import TtsProvider
from nadri.voice.vad import FRAME_MS, SileroVad, SpeechRun

log = logging.getLogger(__name__)

# 문장 소리를 나눠 보내는 단위(초). 큰 덩어리 때문에 다른 메시지가 늦지 않게 한다
AUDIO_CHUNK_S = 0.2
# 재생이 끝났다는 알림을 소리 길이보다 이만큼 더 기다린다(초)
PLAYED_GRACE_S = 3.0
# AI가 말하는 동안 이만큼 이어진 말소리를 "자기 목소리에 반응함"으로 센다(A3)
SELF_HEAR_MS = 300
ERROR_TEXT = "문제가 생겼어요. 다시 말해 주세요."


def _one_thread(name: str) -> Callable[[], ThreadPoolExecutor]:
    """이름 붙은 1개짜리 스레드를 만드는 함수를 돌려준다."""
    return lambda: ThreadPoolExecutor(1, thread_name_prefix=name)


@dataclass
class Models:
    """통화가 함께 쓰는 모델과, 모델 계산용 스레드 1개씩."""

    stt: SttProvider
    tts: TtsProvider
    vad: SileroVad
    stt_thread: ThreadPoolExecutor = field(default_factory=_one_thread("stt"))
    tts_thread: ThreadPoolExecutor = field(default_factory=_one_thread("tts"))

    def load(self) -> None:
        """모델 세 개를 올린다(블로킹)."""
        self.stt.load()
        self.tts.load()
        self.vad.load()


def split_sentences(text: str) -> list[str]:
    """글을 문장으로 나눈다. 마침표·물음표·느낌표 뒤에 공백이 있을 때만 끊는다."""
    return [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]


def audio_frames(turn: int, seq: int, pcm: bytes, rate: int) -> Iterator[bytes]:
    """
    문장 하나의 소리를 보낼 조각으로 나눈다.

    Args:
        turn: 턴 번호
        seq: 문장 번호
        pcm: 16비트 모노 PCM
        rate: 샘플레이트

    Yields:
        머리글 8바이트(턴·문장 번호, 빅엔디언) + PCM. 마지막은 머리글만 있는 조각(문장 끝 표시)
    """
    head = struct.pack(">II", turn, seq)
    size = int(rate * AUDIO_CHUNK_S) * 2
    for i in range(0, len(pcm), size):
        yield head + pcm[i : i + size]
    yield head


class CallSession:
    """통화 하나. 모든 메서드는 서버의 이벤트 루프에서 부른다."""

    def __init__(self, models: Models, settings: Settings, emit: Callable[[dict | bytes], None]) -> None:
        """
        Args:
            models: 준비가 끝난 모델
            settings: 설정
            emit: 브라우저로 보낼 것을 순서대로 쌓는 함수(기다리지 않음)
        """
        self._m = models
        self._settings = settings
        self._emit = emit
        self._loop = asyncio.get_running_loop()
        self._started = False
        self._state = "idle"
        self._turn = 0
        # 최근 소리와 그 조각이 말소리였는지
        self._preroll: deque[tuple[bytes, bool]] = deque(maxlen=-(-settings.preroll_ms // FRAME_MS))
        self._speech = SpeechRun(settings.vad_threshold)
        self._heard = False
        self._listen_ms = 0
        self._stream: Future[SttStream] | None = None
        self._task: asyncio.Task[None] | None = None
        self._last_seq = 0
        self._self_hear = 0
        self._played = asyncio.Event()

    def on_message(self, msg: dict[str, Any]) -> None:
        """
        브라우저의 JSON 메시지를 처리한다(`stop`은 ws.py가 처리). 모르는 것은 버린다.

        Args:
            msg: JSON 객체
        """
        kind = msg.get("type")
        if kind == "start" and not self._started:
            self._m.vad.reset()
            self._started = True
        elif kind == "ptt_down":
            self._begin_listening()
        elif kind == "ptt_up":
            self._end_listening()
        elif kind == "played":
            # 지금 턴의 마지막 문장이 끝났을 때만 의미가 있다
            if (msg.get("turn"), msg.get("seq"), msg.get("event")) == (self._turn, self._last_seq, "end"):
                self._played.set()

    def on_audio(self, pcm: bytes) -> None:
        """
        소리 조각 하나를 받는다.

        Args:
            pcm: 16kHz 16비트 모노 PCM 512샘플
        """
        if not self._started:
            return
        # 1) 말소리인지 보고, 최근 소리로 보관한다
        is_speech = self._speech.push(self._m.vad.prob(pcm))
        self._preroll.append((pcm, is_speech))
        # 2) AI가 말하는 중의 말소리는 세기만 한다(끼어들기는 v07)
        if self._state == "speaking" and self._speech.ms - FRAME_MS < SELF_HEAR_MS <= self._speech.ms:
            self._self_hear += 1
        # 3) 듣는 중이면 전사에 넣고, 너무 길면 스스로 끝낸다
        if self._state == "listening":
            self._heard |= is_speech
            self._feed(pcm)
            self._listen_ms += FRAME_MS
            if self._listen_ms >= self._settings.ptt_max_s * 1000:
                self._end_listening()

    async def close(self) -> None:
        """통화를 버린다. 전사를 멈추고, 돌던 모델 계산이 끝날 때까지 기다린다."""
        self._started = False
        self._cancel_stream()
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        # 새 통화가 앞 통화의 계산과 섞이지 않게 두 스레드가 빌 때까지 기다린다
        await self._loop.run_in_executor(self._m.stt_thread, lambda: None)
        await self._loop.run_in_executor(self._m.tts_thread, lambda: None)

    def _set_state(self, value: str) -> None:
        """상태를 바꾸고 화면에 알린다."""
        self._state = value
        self._emit({"type": "state", "value": value})

    def _begin_listening(self) -> None:
        """대기 중일 때만 새 턴을 열고, 보관한 소리부터 전사에 넣는다."""
        if not self._started or self._state != "idle":
            return
        # 1) 새 턴
        self._turn += 1
        turn = self._turn
        self._heard, self._listen_ms = False, 0
        self._set_state("listening")
        # 2) 전사를 연다. 앞 전사를 기다릴 수 있어 전사 스레드에서 한다
        self._stream = self._m.stt_thread.submit(
            self._m.stt.open,
            lambda text: self._loop.call_soon_threadsafe(self._on_partial, turn, text),
        )
        # 3) 버튼보다 먼저 시작한 말이 잘리지 않게 최근 소리를 넣는다
        for pcm, is_speech in self._preroll:
            self._heard |= is_speech
            self._feed(pcm)

    def _feed(self, pcm: bytes) -> None:
        """소리를 전사에 넣는다. 같은 스레드라 open 다음에 차례대로 실행된다."""
        stream = self._stream
        self._m.stt_thread.submit(lambda: stream.result().feed(pcm))

    def _on_partial(self, turn: int, text: str) -> None:
        """중간 전사를 화면에 보낸다. 늦게 온 것은 버린다."""
        if turn == self._turn and self._state in ("listening", "thinking"):
            self._emit({"type": "transcript", "turn": turn, "text": text, "final": False})

    def _cancel_stream(self) -> None:
        """진행 중인 전사를 버린다."""
        stream, self._stream = self._stream, None
        if stream is None:
            return
        # 열린 전사는 바로 멈춘다(finish가 기다리는 중이어도 풀린다). 아직 여는 중이면 열린 뒤에 멈춘다
        stream.add_done_callback(lambda f: f.exception() or f.result().cancel())

    def _end_listening(self) -> None:
        """듣기를 끝내고 답할 준비를 한다."""
        if self._state == "listening":
            self._set_state("thinking")
            self._task = asyncio.create_task(self._answer(self._turn))

    async def _answer(self, turn: int) -> None:
        """전사를 마치고 그 글을 읽어 준다. 어떤 오류가 나도 대기로 돌아간다."""
        try:
            text = await self._final_text()
            if text:
                self._emit({"type": "transcript", "turn": turn, "text": text, "final": True})
                await self._speak(turn, split_sentences(text))
        except Exception:
            log.exception("턴 처리 실패")
            self._emit({"type": "error", "message": ERROR_TEXT})
        self._stream = None
        self._set_state("idle")

    async def _final_text(self) -> str:
        """최종 전사문을 받는다. 말소리가 한 번도 없었으면 전사를 버리고 빈 글."""
        if not self._heard:
            self._cancel_stream()
            return ""
        stream = self._stream
        text = await self._loop.run_in_executor(self._m.stt_thread, lambda: stream.result().finish())
        return text.strip()

    async def _speak(self, turn: int, sentences: list[str]) -> None:
        """
        문장을 차례로 합성해 보내고, 재생이 끝날 때까지 기다린다.
        합성이 실패하면 안내하고 남은 문장은 글만 보낸다.

        Args:
            turn: 턴 번호
            sentences: 읽을 문장들
        """
        self._self_hear = 0
        self._speech = SpeechRun(self._settings.vad_threshold)
        self._played.clear()
        self._last_seq = 0
        self._set_state("speaking")
        # 1) 글을 먼저 보내고 소리를 보낸다
        rate = self._m.tts.sample_rate
        audio_s, last_seq, failed = 0.0, 0, False
        for seq, sentence in enumerate(sentences, 1):
            self._emit({"type": "say", "turn": turn, "seq": seq, "text": sentence})
            if failed:
                continue
            try:
                pcm = await self._loop.run_in_executor(self._m.tts_thread, self._m.tts.synthesize, sentence)
            except Exception:
                log.exception("합성 실패")
                self._emit({"type": "error", "message": ERROR_TEXT})
                failed = True
                continue
            # 짧은 문장은 다음 합성 전에 재생이 끝날 수 있다. 마지막 번호를 먼저 적어 알림을 놓치지 않는다
            last_seq = self._last_seq = seq
            self._played.clear()
            audio_s += len(pcm) / 2 / rate
            for frame in audio_frames(turn, seq, pcm, rate):
                self._emit(frame)
        # 2) 마지막 문장의 재생이 끝나기를 기다린다. 알림이 없으면 소리 길이 + 3초 뒤 넘어간다
        if last_seq:
            try:
                await asyncio.wait_for(self._played.wait(), audio_s + PLAYED_GRACE_S)
            except TimeoutError:
                log.warning("재생 끝 알림이 오지 않음 turn=%d", turn)
        # 3) A3: AI 목소리를 사람 말로 착각했는지 남긴다
        log.info("self_hear count=%d max_ms=%d", self._self_hear, self._speech.max_ms)

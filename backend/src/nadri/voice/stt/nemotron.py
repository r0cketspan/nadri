"""Nemotron 3.5 ASR 스트리밍 전사 (모델 카드의 스트리밍 예제를 따른다)."""

import queue
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from nadri.core.config import Settings
from nadri.voice.stt.base import SttError

MODEL_ID = "nvidia/nemotron-3.5-asr-streaming-0.6b"
SAMPLE_RATE = 16000
LANGUAGE = "ko-KR"
# 남은 글자를 기다리는 최대 시간(초)
FINISH_TIMEOUT_S = 5.0


@dataclass(frozen=True)
class ChunkPlan:
    """모델에 넣는 소리 조각의 크기(샘플 수, 멜 프레임 수). 모델의 처리기에서 읽는다."""

    first_samples: int
    samples: int
    first_frames: int
    frames: int
    hop_length: int
    n_fft: int


class _TokenSink:
    """generate()가 만드는 토큰을 받아 stream에 넘긴다(transformers streamer 모양)."""

    def __init__(self, stream: "NemotronStream") -> None:
        """토큰을 넘길 stream을 기억한다."""
        self._stream = stream

    def put(self, tokens: Any) -> None:
        """새 토큰(텐서)을 넘긴다."""
        self._stream._on_tokens(tokens.flatten().tolist())

    def end(self) -> None:
        """generate()가 끝날 때 불린다. 할 일 없음."""


class NemotronStream:
    """말 한 번의 전사. 전용 스레드에서 generate()를 돌리고 소리 조각을 대기열로 넘긴다."""

    def __init__(self, stt: "NemotronStt", on_partial: Callable[[str], None]) -> None:
        """스레드를 바로 시작한다. 첫 조각이 올 때까지 스레드는 기다린다."""
        self._stt = stt
        self._on_partial = on_partial
        self._pcm = bytearray()
        self._next_frame = 0  # 다음 조각이 시작할 멜 프레임. 0이면 첫 조각
        self._chunks: queue.Queue[tuple[bytes, bool] | None] = queue.Queue()  # None = 끝
        self._ids: list[int] = []
        self._text = ""
        self._error: Exception | None = None
        self._cancelled = False
        self._lock = threading.RLock()  # cancel()이 돌아온 뒤 on_partial이 불리지 않게
        self._thread = threading.Thread(target=self._run, name="nemotron", daemon=True)
        self._thread.start()

    def feed(self, pcm: bytes) -> None:
        """
        소리를 모으고, 조각이 차면 모델 스레드로 넘긴다.

        Args:
            pcm: 16kHz 16비트 모노 PCM (길이는 자유)
        """
        self._pcm += pcm
        while len(self._pcm) >= self._chunk_range()[1] * 2:
            self._push_chunk()

    def finish(self) -> str:
        """
        남은 소리를 무음으로 채워 넣고 마지막 글자까지 받는다.

        Returns:
            최종 글 (말이 없었으면 빈 글)

        Raises:
            SttError: 모델 오류 또는 5초 안에 끝나지 않음
        """
        # 1) 마지막 조각까지 무음으로 채운다. 모델은 크기가 정확히 맞는 조각만 받는다
        missing = self._chunk_range()[1] * 2 - len(self._pcm)
        self._pcm += bytes(missing)
        self._push_chunk()
        # 2) 끝 표시를 넣고 스레드를 기다린다
        self._chunks.put(None)
        self._join()
        # 3) 모델 스레드의 오류를 전한다
        if self._error is not None:
            raise SttError("전사에 실패했습니다") from self._error
        return self._text

    def cancel(self) -> None:
        """결과를 버리고 멈추게 한다. 스레드가 끝나기를 기다리지는 않는다(다음 open이 기다린다)."""
        with self._lock:
            self._cancelled = True
        self._chunks.put(None)

    def _join(self) -> None:
        """모델 스레드가 끝나기를 기다린다. 5초가 넘으면 SttError."""
        self._thread.join(FINISH_TIMEOUT_S)
        if self._thread.is_alive():
            raise SttError("전사가 제한 시간 안에 끝나지 않았습니다")

    def _chunk_range(self) -> tuple[int, int]:
        """다음 조각의 (시작, 끝) 샘플 위치. 이웃 조각끼리 조금 겹친다."""
        plan = self._stt.plan
        if self._next_frame == 0:
            return 0, plan.first_samples
        start = self._next_frame * plan.hop_length - plan.n_fft // 2
        return start, start + plan.samples

    def _push_chunk(self) -> None:
        """다음 조각을 잘라 대기열에 넣는다."""
        start, end = self._chunk_range()
        first = self._next_frame == 0
        self._chunks.put((bytes(self._pcm[start * 2 : end * 2]), first))
        self._next_frame += self._stt.plan.first_frames if first else self._stt.plan.frames

    def _inputs(self) -> Iterator[Any]:
        """대기열에서 조각을 꺼내 모델 입력으로 바꾼다. 끝 표시나 취소면 멈춘다."""
        while (chunk := self._chunks.get()) is not None and not self._cancelled:
            yield self._stt.encode(*chunk)

    def _run(self) -> None:
        """모델 스레드 본문. 오류는 finish()가 알리도록 보관한다."""
        try:
            inputs = self._inputs()
            # 첫 조각이 오기 전에 끝나면 모델을 부르지 않는다(빈 입력은 generate()가 오류를 낸다)
            first = next(inputs, None)
            if first is not None:
                self._stt.generate(first, inputs, _TokenSink(self))
        except Exception as e:
            self._error = e

    def _on_tokens(self, ids: list[int]) -> None:
        """새 토큰을 더해 글을 만들고, 글이 바뀌었으면 알린다. 취소된 뒤에는 버린다."""
        with self._lock:
            if self._cancelled:
                return
            self._ids += ids
            text = self._stt.decode(self._ids)
            if text != self._text:
                self._text = text
                self._on_partial(text)


class NemotronStt:
    """Nemotron 전사 모델. 모델은 하나이고 전사는 한 번에 하나만 돈다."""

    plan: ChunkPlan

    def __init__(self, settings: Settings) -> None:
        """설정만 기억한다. 모델은 load()에서 올린다."""
        self._settings = settings
        self._current: NemotronStream | None = None

    def load(self) -> None:
        """모델을 GPU에 올리고 조각 크기를 읽은 뒤, 무음 1초로 한 번 돌려 둔다."""
        # 음성 패키지가 없는 개발 환경에서도 이 모듈을 import할 수 있게 여기서 import한다
        from transformers import AutoModelForRNNT, AutoProcessor

        # 1) 모델과 처리기를 올린다
        revision = self._settings.stt_model_revision
        self._processor = AutoProcessor.from_pretrained(MODEL_ID, revision=revision)
        self._model = AutoModelForRNNT.from_pretrained(MODEL_ID, revision=revision).to("cuda").eval()
        # 2) 조각 길이를 정하고 크기를 읽는다
        p = self._processor
        p.set_num_lookahead_tokens(self._settings.stt_lookahead_tokens)
        self.plan = ChunkPlan(
            first_samples=p.num_samples_first_audio_chunk,
            samples=p.num_samples_per_audio_chunk,
            first_frames=p.num_mel_frames_first_audio_chunk,
            frames=p.num_mel_frames_per_audio_chunk,
            hop_length=p.feature_extractor.hop_length,
            n_fft=p.feature_extractor.n_fft,
        )
        # 3) 첫 질문이 느려지지 않게 한 번 돌린다
        stream = self.open(lambda _: None)
        stream.feed(bytes(SAMPLE_RATE * 2))
        stream.finish()

    def open(self, on_partial: Callable[[str], None]) -> NemotronStream:
        """
        새 전사를 시작한다. 앞 전사의 스레드가 끝날 때까지 기다린다.

        Args:
            on_partial: 글이 늘 때마다 지금까지의 전체 글로 불린다(모델 스레드에서)

        Returns:
            소리를 넣을 stream

        Raises:
            SttError: 앞 전사가 5초 안에 끝나지 않음
        """
        if self._current is not None:
            self._current._join()
        self._current = NemotronStream(self, on_partial)
        return self._current

    def encode(self, pcm: bytes, first: bool) -> Any:
        """소리 조각 하나를 모델 입력(멜 등)으로 바꾼다. 조각 앞뒤 처리가 달라 첫 조각인지 알려 준다."""
        import numpy as np

        audio = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
        inputs = self._processor(
            audio,
            sampling_rate=SAMPLE_RATE,
            is_streaming=True,
            is_first_audio_chunk=first,
            language=LANGUAGE,
            return_tensors="pt",
        )
        return inputs.to(self._model.device, dtype=self._model.dtype)

    def generate(self, first: Any, rest: Iterator[Any], sink: _TokenSink) -> None:
        """
        스트리밍 전사를 끝까지 돌린다(블로킹).

        Args:
            first: 첫 조각의 모델 입력 (언어·조각 길이 설정이 함께 들어 있다)
            rest: 나머지 조각의 모델 입력. 다음 조각이 없으면 여기서 기다린다
            sink: 토큰을 받을 곳
        """
        def features() -> Iterator[Any]:
            """멜만 차례로 낸다(generate()는 제너레이터여야 스트리밍으로 돈다)."""
            yield first.input_features[:, : self.plan.first_frames, :]
            for inputs in rest:
                yield inputs.input_features

        self._model.generate(**{**first, "input_features": features(), "streamer": sink})

    def decode(self, ids: list[int]) -> str:
        """토큰을 글로 바꾼다. 같은 글자가 이어져도 합치지 않는다."""
        return self._processor.decode(ids, skip_special_tokens=True).strip()

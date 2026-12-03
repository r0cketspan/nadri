"""음성 테스트용 가짜 모델."""

import threading

from nadri.voice.session import Models
from nadri.voice.stt.base import SttError

SPEECH = b"\x01\x00" * 512  # 말소리로 보는 조각
QUIET = bytes(1024)
RATE = 10000


class FakeStream:
    """받은 소리를 기억하고 정해진 글을 돌려주는 전사."""

    def __init__(self, stt, on_partial):
        """on_partial은 첫 소리에서 한 번 부른다."""
        self.stt, self.on_partial = stt, on_partial
        self.pcm = b""
        self.cancelled = threading.Event()

    def feed(self, pcm):
        """소리를 모은다."""
        if not self.pcm:
            self.on_partial("중간")
        self.pcm += pcm

    def finish(self):
        """gate가 열리거나 취소될 때까지 기다린 뒤 글을 준다."""
        while not self.stt.gate.wait(0.01):
            if self.cancelled.is_set():
                raise SttError("취소됨")
        return self.stt.text

    def cancel(self):
        """취소를 기억한다."""
        self.cancelled.set()


class FakeStt:
    """가짜 전사 모델."""

    def __init__(self, text="안녕하세요."):
        """text는 최종 전사문."""
        self.text = text
        self.streams = []
        self.gate = threading.Event()
        self.gate.set()

    def load(self):
        """할 일 없음."""

    def open(self, on_partial):
        """새 전사."""
        self.streams.append(FakeStream(self, on_partial))
        return self.streams[-1]


class FakeTts:
    """글과 상관없이 0.5초 소리를 내는 합성."""

    sample_rate = RATE

    def __init__(self):
        """error를 넣으면 합성이 실패한다."""
        self.error = None
        self.texts = []

    def load(self):
        """할 일 없음."""

    def synthesize(self, text):
        """0.5초 소리."""
        self.texts.append(text)
        if self.error:
            raise self.error
        return b"\x05\x00" * (RATE // 2)


class FakeVad:
    """SPEECH 조각이면 1, 아니면 0."""

    def load(self):
        """할 일 없음."""

    def reset(self):
        """할 일 없음."""

    def prob(self, pcm):
        """말소리 확률."""
        return 1.0 if pcm == SPEECH else 0.0


class FakeModels(Models):
    """가짜 모델 묶음. load는 gate가 열릴 때까지 기다린다."""

    def __init__(self, text="안녕하세요."):
        """기본은 바로 준비됨."""
        super().__init__(FakeStt(text), FakeTts(), FakeVad())
        self.gate = threading.Event()
        self.gate.set()

    def load(self):
        """준비를 기다린다."""
        self.gate.wait(5)

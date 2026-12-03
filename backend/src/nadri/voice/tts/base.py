"""합성 규격 — 모델이 바뀌어도 이 모양은 같다."""

from typing import Protocol


class TtsProvider(Protocol):
    """합성 모델 하나."""

    sample_rate: int  # load() 뒤에 정해진다

    def load(self) -> None:
        """모델을 메모리에 올린다(켤 때 한 번). 실패하면 RuntimeError."""
        ...

    def synthesize(self, text: str) -> bytes:
        """글을 16비트 모노 PCM으로 바꾼다. 빈 글이면 ValueError."""
        ...

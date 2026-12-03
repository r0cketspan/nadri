"""전사 규격 — 모델이 바뀌어도 이 모양은 같다."""

from collections.abc import Callable
from typing import Protocol


class SttError(RuntimeError):
    """전사가 실패했거나 제한 시간 안에 끝나지 않음."""


class SttStream(Protocol):
    """말 한 번의 전사. 말마다 새로 만든다."""

    def feed(self, pcm: bytes) -> None:
        """16kHz 16비트 모노 PCM을 더한다."""
        ...

    def finish(self) -> str:
        """남은 글자까지 받아 최종 글을 돌려준다. 실패하면 SttError."""
        ...

    def cancel(self) -> None:
        """결과를 버리고 멈춘다."""
        ...


class SttProvider(Protocol):
    """전사 모델 하나."""

    def load(self) -> None:
        """모델을 메모리에 올린다(켤 때 한 번)."""
        ...

    def open(self, on_partial: Callable[[str], None]) -> SttStream:
        """
        새 전사를 시작한다.

        Args:
            on_partial: 글이 늘 때마다 **지금까지의 전체 글**로 불린다(모델 스레드에서)
        """
        ...

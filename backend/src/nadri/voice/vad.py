"""Silero 말소리 감지 (CPU). 소리 조각 512샘플(32ms)마다 말소리일 확률을 낸다."""

from typing import Any

FRAME_MS = 32
FRAME_BYTES = 512 * 2  # 16kHz 16비트 모노


class SileroVad:
    """Silero 모델. 앞 소리를 기억하므로 조각을 빠뜨리지 않고 순서대로 넣는다."""

    _model: Any

    def load(self) -> None:
        """모델을 올리고 한 번 돌려 둔다(처음 몇 번은 느리다)."""
        # 음성 패키지가 없는 개발 환경에서도 이 모듈을 import할 수 있게 여기서 import한다
        from silero_vad import load_silero_vad

        self._model = load_silero_vad()
        for _ in range(5):
            self.prob(bytes(FRAME_BYTES))
        self.reset()

    def reset(self) -> None:
        """기억한 앞 소리를 지운다(통화를 새로 시작할 때)."""
        self._model.reset_states()

    def prob(self, pcm: bytes) -> float:
        """
        말소리일 확률을 낸다. 1ms 안팎이라 서버 흐름 안에서 바로 부른다.

        Args:
            pcm: 16kHz 16비트 모노 PCM 512샘플

        Returns:
            0~1
        """
        import torch

        x = torch.frombuffer(bytearray(pcm), dtype=torch.int16).float() / 32768
        with torch.inference_mode():
            return self._model(x, 16000).item()


class SpeechRun:
    """말소리가 끊기지 않고 이어진 길이를 잰다. 시간은 시계가 아니라 받은 소리의 길이로 센다."""

    def __init__(self, threshold: float) -> None:
        """
        Args:
            threshold: 이 값 이상이면 말소리로 본다
        """
        self._threshold = threshold
        self.ms = 0  # 지금 이어지는 말소리 길이. 0이면 말소리가 아님
        self.max_ms = 0

    def push(self, prob: float) -> bool:
        """
        조각 하나의 확률을 더한다.

        Args:
            prob: 말소리일 확률

        Returns:
            이 조각이 말소리인지
        """
        self.ms = self.ms + FRAME_MS if prob >= self._threshold else 0
        self.max_ms = max(self.max_ms, self.ms)
        return self.ms > 0

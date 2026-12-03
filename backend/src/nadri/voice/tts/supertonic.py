"""Supertonic 3 음성 합성 (ONNX Runtime, GPU 또는 CPU)."""

from typing import Any

from nadri.core.config import Settings

GPU_PROVIDER = "CUDAExecutionProvider"


def to_pcm16(wav: Any) -> bytes:
    """
    -1~1 실수 소리를 16비트 PCM으로 바꾼다. 범위를 넘는 값은 자른다.

    Args:
        wav: 실수 배열 (모양은 상관없음)

    Returns:
        16비트 모노 PCM
    """
    import numpy as np

    return (np.clip(wav, -1.0, 1.0) * 32767).astype("<i2").tobytes()


class SupertonicTts:
    """Supertonic 합성 모델."""

    sample_rate: int

    def __init__(self, settings: Settings) -> None:
        """설정만 기억한다. 모델은 load()에서 올린다."""
        self._settings = settings

    def load(self) -> None:
        """
        모델과 목소리를 올린다.

        Raises:
            RuntimeError: GPU로 정했는데 세션 하나라도 CPU에 올라감
        """
        use_gpu = self._settings.tts_device == "cuda"
        # 1) GPU면 torch가 가져온 CUDA 라이브러리를 onnxruntime이 쓰게 하고, 실행 장치를 GPU 우선으로 바꾼다
        if use_gpu:
            import torch  # noqa: F401  preload_dlls보다 먼저 import해야 한다
            import onnxruntime
            import supertonic.loader

            onnxruntime.preload_dlls()
            supertonic.loader.DEFAULT_ONNX_PROVIDERS = [GPU_PROVIDER, "CPUExecutionProvider"]
        # 2) 모델을 올린다(없으면 SUPERTONIC_CACHE_DIR에 내려받는다)
        from supertonic import TTS

        self._tts = TTS()
        # 3) 조용히 CPU로 바뀌지 않았는지 세션 4개를 모두 본다
        if use_gpu:
            model = self._tts.model
            for name in ("dp_ort", "text_enc_ort", "vector_est_ort", "vocoder_ort"):
                if GPU_PROVIDER not in getattr(model, name).get_providers():
                    raise RuntimeError(f"Supertonic {name} 세션이 GPU에 올라가지 않았습니다")
        # 4) 목소리와 샘플레이트를 정한다
        self._style = self._tts.get_voice_style(self._settings.tts_voice)
        self.sample_rate = self._tts.sample_rate

    def synthesize(self, text: str) -> bytes:
        """
        한국어 글을 소리로 만든다(블로킹).

        Args:
            text: 읽을 글

        Returns:
            sample_rate의 16비트 모노 PCM

        Raises:
            ValueError: 빈 글
        """
        if not text.strip():
            raise ValueError("빈 글은 합성할 수 없습니다")
        wav, _ = self._tts.synthesize(
            text, voice_style=self._style, total_steps=self._settings.tts_steps, lang="ko"
        )
        return to_pcm16(wav)

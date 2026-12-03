"""점검 명령의 계산 함수."""

import numpy as np

from nadri.voice.check import char_error_rate, resample


def test_char_error_rate_ignores_spaces_and_punctuation():
    """띄어쓰기·문장 부호는 세지 않고, 틀린 글자만 센다."""
    assert char_error_rate("문을 여나요?", "문을여나요") == 0
    assert char_error_rate("가나다라", "가나라") == 0.25
    assert char_error_rate("가나", "") == 1


def test_resample_keeps_tone_and_length():
    """44.1kHz의 440Hz 소리가 16kHz에서도 440Hz, 같은 크기."""
    t = np.arange(44100) / 44100
    pcm = (np.sin(2 * np.pi * 440 * t) * 16000).astype(np.int16).tobytes()
    out = np.frombuffer(resample(pcm, 44100), dtype=np.int16)
    assert len(out) == 16000
    spectrum = np.abs(np.fft.rfft(out))
    assert spectrum.argmax() == 440
    assert abs(out.max() - 16000) < 50

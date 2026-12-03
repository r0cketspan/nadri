"""말소리 이어짐 재기 (v02 U16)."""

from nadri.voice.vad import SpeechRun


def test_run_starts_and_ends_at_threshold():
    """U16: 기준 이상이면 길이가 늘고, 아래면 끝난다. 최고 길이는 남는다."""
    run = SpeechRun(0.5)
    assert [run.push(p) for p in (0.49, 0.5, 0.9, 0.49)] == [False, True, True, False]
    assert (run.ms, run.max_ms) == (0, 64)

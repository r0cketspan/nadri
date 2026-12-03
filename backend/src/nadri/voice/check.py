"""음성 모델 점검 — 전사와 합성을 GPU에 함께 올려 실제로 돌려 본다 (`nadri voice check`)."""

import re
import subprocess
import threading
import time
import wave
from pathlib import Path

from nadri.core.config import Settings
from nadri.voice.stt.nemotron import SAMPLE_RATE, NemotronStt
from nadri.voice.tts.supertonic import SupertonicTts

SENTENCES = [
    "안녕하세요. 관광 안내를 도와드릴게요.",
    "경복궁은 몇 시에 문을 여나요?",
    "제주도에서 아이와 가기 좋은 곳을 알려 주세요.",
    "이번 주말 서울에서 열리는 축제가 있나요?",
    "성산일출봉 입장료는 얼마인가요?",
    "남산타워 근처에 맛있는 식당이 있을까요?",
    "내일 제주 날씨는 어때요?",
    "북촌한옥마을은 지금 사람이 많은가요?",
]
CANCEL_REPEAT = 20
FRAME = 512 * 2  # 32ms, 브라우저가 보내는 크기


class GpuMeter:
    """nvidia-smi로 GPU 전체 사용 메모리를 0.2초마다 읽어 최고값을 남긴다."""

    def __init__(self) -> None:
        """지금 값을 시작값으로 적고 측정을 시작한다."""
        self.start_mb = self.peak_mb = self._read()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @staticmethod
    def _read() -> int:
        """지금 쓰는 GPU 메모리(MB)."""
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"])
        return int(out.split()[0])

    def _run(self) -> None:
        """멈출 때까지 최고값을 고쳐 적는다."""
        while not self._stop.wait(0.2):
            self.peak_mb = max(self.peak_mb, self._read())

    def stop(self) -> None:
        """측정을 멈춘다."""
        self._stop.set()
        self._thread.join()


def char_error_rate(expected: str, actual: str) -> float:
    """
    글자 오류율. 띄어쓰기와 문장 부호는 빼고 비교한다.

    Args:
        expected: 정답
        actual: 전사문

    Returns:
        고쳐야 할 글자 수 / 정답 글자 수
    """
    a, b = (re.sub(r"[\W_]", "", s) for s in (expected, actual))
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1] / len(a)


def resample(pcm: bytes, rate: int) -> bytes:
    """
    소리를 전사용 16kHz로 바꾼다(주파수 영역에서 자름).

    Args:
        pcm: 16비트 모노 PCM
        rate: 원래 샘플레이트

    Returns:
        16kHz 16비트 모노 PCM
    """
    import numpy as np

    from nadri.voice.tts.supertonic import to_pcm16

    x = np.frombuffer(pcm, dtype=np.int16) / 32768
    n = len(x) * SAMPLE_RATE // rate
    return to_pcm16(np.fft.irfft(np.fft.rfft(x)[: n // 2 + 1], n) * n / len(x))


def save_wav(path: Path, pcm: bytes, rate: int) -> None:
    """16비트 모노 PCM을 WAV 파일로 저장한다."""
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(pcm)


def transcribe(stt: NemotronStt, pcm: bytes, realtime: bool) -> tuple[str, float]:
    """
    소리 하나를 전사한다.

    Args:
        stt: 전사 모델
        pcm: 16kHz PCM
        realtime: True면 32ms마다 32ms씩 넣는다(실제 말하는 속도)

    Returns:
        (전사문, 말이 끝난 뒤 마지막 글자까지 걸린 초)
    """
    stream = stt.open(lambda _: None)
    begin = time.monotonic()
    for i in range(0, len(pcm), FRAME):
        # 앞 조각이 조금 늦어도 밀리지 않게 시작 시각을 기준으로 기다린다
        if realtime:
            time.sleep(max(0.0, begin + (i + FRAME) / 2 / SAMPLE_RATE - time.monotonic()))
        stream.feed(pcm[i : i + FRAME])
    ended = time.monotonic()
    text = stream.finish()
    return text, time.monotonic() - ended


def run_check(settings: Settings, out: Path) -> bool:
    """
    점검 6단계를 차례로 하고 결과를 출력한다.

    Args:
        settings: 설정
        out: 합성한 WAV를 둘 폴더

    Returns:
        모두 통과했는지
    """
    ok = True
    # 1) 두 모델을 올린다
    meter = GpuMeter()
    t0 = time.monotonic()
    stt, tts = NemotronStt(settings), SupertonicTts(settings)
    stt.load()
    tts.load()
    print(f"1) 두 모델 준비 {time.monotonic() - t0:.1f}초, 합성 장치 {settings.tts_device}, 목소리 {settings.tts_voice}")

    # 2) 합성해 WAV로 저장한다
    tts.synthesize(SENTENCES[0])  # 첫 합성은 느리므로 시간에서 뺀다
    out.mkdir(parents=True, exist_ok=True)
    clips, synth_s = [], []
    for i, text in enumerate(SENTENCES, 1):
        t0 = time.monotonic()
        pcm = tts.synthesize(text)
        synth_s.append(time.monotonic() - t0)
        ok &= len(pcm) > 0
        save_wav(out / f"{settings.tts_voice}-{i}.wav", pcm, tts.sample_rate)
        clips.append(resample(pcm, tts.sample_rate))
    print(f"2) 문장 {len(clips)}개 합성, {out}에 저장")

    # 3) 그 소리를 실제 속도로 전사한다
    texts, rows = [], []
    for sentence, clip, s in zip(SENTENCES, clips, synth_s, strict=True):
        text, tail_s = transcribe(stt, clip, realtime=True)
        texts.append(text)
        ok &= bool(text)
        rows.append((s, len(clip) / 2 / SAMPLE_RATE, tail_s, char_error_rate(sentence, text), text))
    print("3) 실제 속도 전사 완료")

    # 4) 중간에 끊고 바로 새로 전사한다. 끊지 않았을 때와 같은 글이 나와야 한다
    clean = 0
    for i in range(CANCEL_REPEAT):
        late: list[str] = []
        cancelled = stt.open(late.append)
        cancelled.feed(clips[i % len(clips)][: SAMPLE_RATE * 3])  # 앞 1.5초
        time.sleep(0.1)
        cancelled.cancel()
        before = len(late)
        target = (i + 1) % len(clips)
        text, _ = transcribe(stt, clips[target], realtime=False)
        if text == texts[target] and len(late) == before:
            clean += 1
        else:
            print(f"   {i + 1}번째 다름: 기대 {texts[target]!r}, 실제 {text!r}, 늦은 글 {len(late) - before}개")
    ok &= clean == CANCEL_REPEAT
    print(f"4) 끊고 다시 시작 {clean}/{CANCEL_REPEAT}")

    # 5) 합성과 전사를 동시에 돌린다
    stop = threading.Event()
    busy_s: list[float] = []
    errors: list[Exception] = []

    def keep_synthesizing() -> None:
        """전사가 끝날 때까지 합성을 되풀이한다."""
        try:
            while not stop.is_set():
                t0 = time.monotonic()
                tts.synthesize(SENTENCES[len(busy_s) % len(SENTENCES)])
                busy_s.append(time.monotonic() - t0)
        except Exception as e:
            errors.append(e)

    worker = threading.Thread(target=keep_synthesizing)
    worker.start()
    busy_tail = []
    try:
        for clip in clips:
            text, tail_s = transcribe(stt, clip, realtime=True)
            busy_tail.append(tail_s)
            ok &= bool(text)
    finally:
        stop.set()
        worker.join()
    ok &= not errors
    print(f"5) 동시 실행: 합성 {len(busy_s)}번, 오류 {errors or '없음'}")

    # 6) 표를 출력한다
    meter.stop()
    print("6) 결과\n| 합성(초) | 소리 길이(초) | 말 끝→마지막 글자(초) | 글자 오류율 | 전사문 |\n|---|---|---|---|---|")
    for s, length, tail_s, cer, text in rows:
        print(f"| {s:.2f} | {length:.1f} | {tail_s:.2f} | {cer:.1%} | {text} |")
    print(f"동시 실행 때 최댓값: 합성 {max(busy_s, default=0):.2f}초, 말 끝→마지막 글자 {max(busy_tail):.2f}초")
    print(f"GPU 메모리: 시작 {meter.start_mb}MB, 최고 {meter.peak_mb}MB (다른 프로그램 포함)")
    print("통과" if ok else "실패")
    return ok

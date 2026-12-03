# v01-gpu 상세 설계 — 음성 모델을 컨테이너에서 켜기

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v01-gpu`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
소리를 글로 바꾸는 모델(Nemotron)과 글을 소리로 바꾸는 모델(Supertonic)을 한 컨테이너에서 GPU로 함께 켠다.
화면과 서버는 없다. 명령 하나로 확인한다.

이 작업이 답해야 할 질문(architecture.md §15):

| # | 질문 | 안 되면 |
|---|---|---|
| A1 | 두 모델이 함께 GPU에서 도는가 | Supertonic을 CPU로 옮긴다. 먼저 사용자에게 알린다 |
| A2 | 전사를 중간에 끊고 바로 다시 시작할 수 있는가 | 말이 끝난 뒤 한 번에 전사한다. 먼저 사용자에게 알린다 |
| A4 | GPU로 만든 목소리가 괜찮은가 | Supertonic을 CPU로 옮긴다 |

## 2. 파일

| 파일 | 내용 |
|---|---|
| `backend/pyproject.toml`, `uv.lock` | `voice` 패키지 묶음 추가 |
| `backend/Dockerfile` | `voice` 이미지 추가 |
| `compose.yaml`, `compose.dev.yaml` | `voice` 컨테이너, `model-data` 볼륨, 개발용 소스 연결 |
| `core/config.py` | 아래 §5 설정 |
| `voice/stt/base.py`, `voice/stt/nemotron.py` | 전사 규격과 Nemotron |
| `voice/tts/base.py`, `voice/tts/supertonic.py` | 합성 규격과 Supertonic |
| `voice/check.py`, `cli.py` | 점검 명령 `nadri voice check` |

## 3. 패키지와 이미지

**확인된 사실**
- Nemotron은 `transformers` 5.13 이상에서 돈다(모델 카드). 레포에 이미 쓰는 5.24.1로 맞춘다.
- `supertonic` 1.3.1은 CPU 전용 `onnxruntime`을 함께 설치하려 한다. GPU판과 같은 폴더를 써서 **둘을 같이 설치하면 깨진다.**
- `supertonic` 1.3.1은 CPU만 쓰도록 코드에 고정돼 있다(`loader.DEFAULT_ONNX_PROVIDERS`).

**정한 것**
1. `voice` 묶음: `torch==2.15.0`(CUDA판), `transformers==5.24.1`, `onnxruntime-gpu==1.32.0`, `numpy==2.5.5`, `soundfile`, `huggingface-hub==2.5.0`. 버전을 적지 않은 것은 구현 때 최신으로 고정한다.
2. `supertonic==1.3.1`은 이미지 빌드에서 `uv pip install --no-deps`로 따로 설치한다. 그래야 CPU판이 따라오지 않는다.
3. 기존 `reranker`·`reranker-export` 묶음은 CPU판을 쓴다. `[tool.uv] conflicts`로 `voice`와 함께 설치하지 못하게 한다.
4. torch CUDA판 주소(`cu1xx`)는 torch와 onnxruntime-gpu가 **같은 CUDA 버전**을 쓰는 것으로 고른다. [미확인 — 구현 첫 단계]
5. 이미지는 `python:3.12-slim` 기반, 기존 비루트 사용자 `nadri`. 모델 폴더 `/data/models`를 `nadri` 소유로 만든다.
6. WSL 단위 테스트에서는 이 묶음을 설치하지 않는다. 그래서 `torch`, `transformers`, `supertonic`, `onnxruntime`은 **함수 안에서** import한다.

## 4. 컨테이너

```yaml
voice:
  <<: *hardening
  build: {context: ./backend, target: voice}
  image: nadri-voice:dev
  profiles: [voice]          # 서버가 없으므로 자동으로 켜지지 않게. v02에서 지운다
  gpus: all
  environment:
    HF_HOME: /data/models/hf
    SUPERTONIC_CACHE_DIR: /data/models/supertonic
  volumes: [model-data:/data/models]
  command: ["nadri", "voice", "check"]
```

- 이 작업의 `voice`에는 비밀값과 포트가 없다.
- 첫 실행 때 모델을 내려받는다. 다음부터는 볼륨에서 읽는다.

## 5. 설정 (`core/config.py`)

| 환경변수 | 기본값 | 뜻 |
|---|---|---|
| `STT_PROVIDER` | `nemotron` | 전사 모델 |
| `STT_MODEL_REVISION` | `ea30d66debe3740a08b573244286791d423d6b3e` | 2026-12-03 확인한 모델 버전 |
| `STT_LOOKAHEAD_TOKENS` | `3` | 0.32초 단위(모델 카드 표) |
| `TTS_PROVIDER` | `supertonic` | 합성 모델 |
| `TTS_DEVICE` | `cuda` | `cuda` 또는 `cpu` |
| `TTS_VOICE` | `F1` | 목소리 10개 중 하나. 사용자 확인 때 고른다 |
| `TTS_STEPS` | `8` | 합성 단계 수 |

`db_user`·`db_password`는 값이 없어도 되게 바꾼다. `voice`는 v05까지 DB를 쓰지 않는다. DB 주소를 만들 때 값이 없으면 `RuntimeError`를 낸다(`feat/02`의 방식).

## 6. 전사

### 6.1 규격 (`voice/stt/base.py`)
```python
class SttStream(Protocol):
    """말 한 번의 전사. 말마다 새로 만든다."""
    def feed(self, pcm: bytes) -> None: ...        # 16kHz 16비트 모노 PCM 추가
    def finish(self) -> str: ...                   # 남은 글자까지 받아 최종 글을 돌려준다
    def cancel(self) -> None: ...                  # 결과를 버리고 멈춘다

class SttProvider(Protocol):
    def load(self) -> None: ...
    def open(self, on_partial: Callable[[str], None]) -> SttStream: ...
```

### 6.2 Nemotron 동작
모델 카드의 스트리밍 예제를 그대로 따른다.

1. `load()`: 모델을 GPU에 올리고 `processor.set_num_lookahead_tokens(3)`을 부른다. 무음 1초로 한 번 돌려 첫 질문이 느려지지 않게 한다.
2. `open()`: 전용 스레드에서 `model.generate()`를 시작한다. 입력은 대기열에서 소리 조각을 꺼내는 제너레이터다. 언어는 `ko-KR`로 고정한다.
3. `feed()`: 소리를 모은다. 첫 조각은 `processor.num_samples_first_audio_chunk`, 다음부터는 `num_samples_per_audio_chunk`가 차면 대기열에 넣는다. 다음 조각의 시작 위치는 예제의 `mel_frame_idx * hop_length - n_fft // 2`다.
4. `finish()`: 남은 소리 뒤에 무음을 붙여 마지막 조각까지 채운다(예제는 마지막 조각을 버리므로 우리가 채워야 한다). 끝 표시를 넣고 스레드가 끝나기를 기다린다. 5초 넘으면 `SttError`.
5. `cancel()`: 끝 표시를 넣고 그 뒤의 글을 모두 버린다. 스레드가 끝나야 다음 `open()`이 시작된다.

모델은 하나이므로 `generate()`는 동시에 하나만 돈다.

## 7. 합성

```python
class TtsProvider(Protocol):
    sample_rate: int                          # load() 뒤에 정해진다
    def load(self) -> None: ...
    def synthesize(self, text: str) -> bytes: ...   # 16비트 모노 PCM
```

Supertonic 동작:
1. `TTS_DEVICE=cuda`면 `torch`를 먼저 import하고 `onnxruntime.preload_dlls()`를 부른다. 그다음 `supertonic.loader.DEFAULT_ONNX_PROVIDERS`를 GPU 우선으로 바꾸고 `TTS()`를 만든다.
2. 만든 뒤 세션 4개의 `get_providers()`에 `CUDAExecutionProvider`가 있는지 본다. 하나라도 없으면 오류로 멈춘다. **조용히 CPU로 바뀌는 것을 막기 위해서다.**
3. `synthesize()`는 `lang="ko"`로 부르고, 결과를 -1~1로 자른 뒤 16비트로 바꾼다.
4. 빈 글이면 `ValueError`.

## 8. 점검 명령

`docker compose run --rm voice nadri voice check [--out /data/models/check]`

| 순서 | 하는 일 | 통과 기준 |
|---|---|---|
| 1 | 두 모델을 GPU에 올린다 | 오류 없음, Supertonic 세션 4개가 GPU |
| 2 | 문장 8개를 합성해 WAV로 저장한다 | 소리 길이 0초 초과 |
| 3 | 그 소리를 16kHz로 바꿔 실제 속도로 전사에 넣는다 | 글이 비지 않음 |
| 4 | 전사 중간에 `cancel()`하고 바로 새 전사를 한다. 20번 반복 | 20번 모두 새 문장만 나옴 |
| 5 | 합성과 전사를 동시에 돌린다 | 오류 없음 |
| 6 | 표를 출력한다 | GPU 메모리 최고값, 합성 시간, 말 끝→마지막 글자 시간, 글자 오류율 |

GPU 메모리는 `nvidia-smi`로 0.2초마다 읽어 최고값을 적는다. torch 값만 보면 Supertonic이 쓴 메모리가 빠진다.
합격선은 없다. 값은 이 파일 §10에 적는다.

## 9. 하지 않는 것
WebSocket, 화면, 말소리 감지(v02), Smart Turn(v06), Whisper(v14).

## 10. 구현 결과 (구현 때 채움)
2026-12-03, RTX 4060 8GB, `nadri voice check` 통과.

| 항목 | 결과 |
|---|---|
| A1 두 모델이 함께 GPU에서 | **된다.** 합성 세션 4개에 GPU 실행기가 붙음. 동시 실행에서 합성 178번, 오류 0 |
| A2 끊고 다시 시작 | **된다.** 20번 중 20번 새 문장만 나옴 |
| A4 목소리 품질 | 사용자 확인 대기(H1·H2) |
| GPU 메모리 | 시작 1,390MB → 최고 5,238MB. 다른 프로그램을 포함한 값이라 이 컨테이너 몫은 약 3.8GB |
| CUDA | 13.2 (torch `cu132`). onnxruntime-gpu 1.32.0은 CUDA 13 |
| 이미지 크기 | 12.8GB |

| 합성(초) | 소리 길이(초) | 말 끝→마지막 글자(초) | 글자 오류율 | 전사문 |
|---|---|---|---|---|
| 0.09 | 3.8 | 0.10 | 0.0% | 안녕하세요.  관광안내를 도와드릴게요. |
| 0.27 | 2.7 | 0.06 | 8.3% | 경복궁은 몇 시의 문을 여나요? |
| 0.28 | 4.0 | 0.05 | 0.0% | 제주도에서 아이와 가기 좋은 곳을 알려주세요. |
| 0.25 | 3.5 | 0.12 | 0.0% | 이번 주말 서울에서 열리는 축제가 있나요? |
| 0.27 | 2.9 | 0.06 | 0.0% | 성산일 출봉 입장료는 얼마인가요? |
| 0.26 | 3.6 | 0.06 | 0.0% | 남산타워 근처에 맛있는 식당이 있을까요? |
| 0.25 | 2.2 | 0.06 | 0.0% | 내일 제주 날씨는 어때요? |
| 0.27 | 3.3 | 0.06 | 0.0% | 북촌 한옥마을은 지금 사람이 많은가요? |

동시에 돌릴 때 최댓값은 합성 0.34초, 말 끝→마지막 글자 0.44초다. 합성한 깨끗한 소리라 사람 목소리의 정확도는 아니다(v14에서 잰다).

설계와 달라진 것:
- `nvidia-curand==10.4.2.66`을 추가했다. 합성에 필요한데 torch가 가져오지 않는다.
- 글자 출력은 예제의 `TextIteratorStreamer` 대신 처리기의 `decode`를 쓴다. 이어지는 같은 글자를 합치지 않기 위해서다. `on_partial`에는 지금까지의 전체 글을 준다.
- `soundfile==0.14.0`으로 고정. 테스트용 `numpy`를 dev 묶음에 추가했다.

남은 것: 전사할 때마다 `max_length` 안내 경고가 로그에 나온다(동작에는 영향 없음).

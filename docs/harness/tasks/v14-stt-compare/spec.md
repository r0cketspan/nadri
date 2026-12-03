# v14-stt-compare 상세 설계 — 전사 비교와 결과 정리

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v14-stt-compare`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
사용자가 녹음한 질문 30개로 Nemotron과 Whisper를 비교하고, 결과를 논문 값과 나란히 문서로 남긴다.
A5(사람 목소리에서 Nemotron이 정확한가)에 답한다. 이 작업이 끝나면 5단계가 완성된다.

## 2. 파일

| 파일 | 내용 |
|---|---|
| `voice/stt/whisper.py` | Whisper 구현 |
| `backend/pyproject.toml`, `backend/Dockerfile` | `faster-whisper` 설치 |
| `core/config.py`, `compose.yaml` | Whisper 설정, 비교할 때 바꿀 값 |
| `measure/compare.py`, `measure/report.py`, `cli.py` | 결과 저장, 비교표 |
| `docs/measure/report.md` | 최종 결과 |
| 툴 설명, `prompts/*.md` | 결과를 보고 고침(FR-282) |

## 3. Whisper

**확인된 사실** (2026-12-03): `faster-whisper` 1.2.1, `ctranslate2` 4.9.1. 모델 `deepdml/faster-whisper-large-v3-turbo-ct2`, 버전 `4df90f75321148c3a29a9e2351b7ddf8f5b115a8`, MIT. `faster-whisper`는 CPU판 `onnxruntime`을 함께 설치하려 한다(v01의 `supertonic`과 같은 문제).

1. `faster-whisper`는 v01처럼 `--no-deps`로 설치하고, 필요한 패키지(`ctranslate2`, `av`, `tokenizers`, `tqdm`)를 `voice` 묶음에 더한다.
2. 설정은 GPU, `int8_float16`, `ko`, `beam_size=1`, 앞 글 이어 쓰기 끔, 내장 말소리 감지 끔, `without_timestamps`. 온도는 0 하나만 쓴다.
3. `ctranslate2`가 v01에서 고른 CUDA와 맞지 않으면 **이미 있는 `transformers`로 Whisper를 돌리는 방법을 사용자에게 제안**하고 멈춘다.

Whisper는 말을 다 들은 뒤 한 번에 적는 모델이다.

| `SttStream` | Whisper |
|---|---|
| `feed` | 소리를 모은다. 중간 글은 없다 |
| `finish` | 전체를 한 번에 전사한다. 5초 넘으면 `SttError` |
| `cancel` | 모은 소리와 결과를 버린다. 계산이 이미 시작됐으면 끝난 뒤 버린다 |

- 전사는 전용 스레드 1개에서 한다. 30초(`TURN_MAX_S`)까지라 한 번에 들어간다.
- **고른 모델 하나만** GPU에 올린다. 바꾸려면 컨테이너를 다시 만든다.
- `STT_PROVIDER`가 모르는 값이면 켤 때 오류.

## 4. 측정 결과 저장
`measure run`에 `--save 이름`을 더한다. `/data/models/measure/results/<이름>.json`에 문장별 값과 설정을 저장한다.

- 이름은 영문 소문자, 숫자, `-`만. 이미 있으면 덮어쓰지 않고 오류.
- 설정에는 git 커밋, 전사 모델, 유해성 검사, LLM, 소리 종류를 적는다. 비밀값은 없다.
- 전사문과 답이 들어가므로 커밋하지 않는다.
- 컨테이너에는 git이 없으므로 커밋 번호는 `GIT_COMMIT` 환경변수로 넣는다. 없으면 "모름".

`measure compare A B`는 두 파일을 문장 ID로 맞춰 표를 낸다. 문장 목록이나 소리 종류가 다르면 오류다.

## 5. 측정 순서

| 순서 | 전사 | 유해성 검사 | 저장 이름 |
|---|---|---|---|
| 0 | Nemotron | 켬 | 저장 안 함(연습) |
| 1 | Nemotron | 켬 | `nemotron-on` |
| 2 | Whisper | 켬 | `whisper-on` |
| 3 | Nemotron | 끔 | `nemotron-off` |

- **연습을 먼저 하는 이유**: LightRAG는 같은 질문의 결과를 기억한다. 연습이 없으면 1번만 느려 보인다. 전사문이 달라지면 이 효과는 조금 남는다. 보고서에 적는다.
- 모두 120턴이고 하루 한도 300 안이다. 약 $0.24 [추정]. 실시간 툴 호출도 120턴 가운데 일부에서 나가므로, 시작 전에 그날 남은 실시간 호출이 120번 이상인지 본다.
- `STT_PROVIDER=whisper MODERATION_ENABLED=true docker compose up -d voice`처럼 바꾼다. 끝나면 Nemotron과 **켬**으로 되돌리고 확인한다.
- 유해성 검사를 끈 동안에는 측정 외에 통화하지 않는다.

## 6. 비교할 것

| 비교 | 값 | 표 |
|---|---|---|
| Nemotron ↔ Whisper (1↔2) | 글자 오류율, 전사 시간(`speech_end`→`stt_done`), 판단·툴 정확도, GPU 메모리 최고값 | 묶음별 + 틀린 문장 |
| 유해성 켬 ↔ 끔 (1↔3) | 바로 답까지, 최종 답까지 | 차이(중앙값, p95) |
| 논문 ↔ 우리 (1) | 필러, 최종 답, 툴 필요 판단, 거절 | 나란히 |

- 30문장은 적다. 차이가 작으면 "차이를 말할 수 없음"이라고 적는다. 글자 오류율 차이 1%p 미만이거나 틀린 문장 수 차이가 2개 이하면 그렇게 본다(우리가 정한 기준).
- 거절이 맞았는지는 사용자가 표시한다(v09).
- 합격선은 없다(NFR-220). 기본 모델을 바꿀지는 **사용자가 정한다**.

## 7. 문구 고치기 (FR-282)
1. 결과에서 **틀린 이유**를 나눈다: 전사가 틀림 / 판단이 틀림 / 툴이 틀림 / 인자가 틀림.
2. 판단·툴·인자가 틀린 것은 툴 설명과 프롬프트를 고친다. 30문장에만 맞춘 예문(문장 그대로, 특정 장소 이름)은 넣지 않는다.
3. 고친 뒤 Nemotron·켬으로 한 번 더 재고(30턴) **나아지지 않으면 되돌린다.** 고치는 것은 최대 2번.
4. 전사가 틀린 지명은 목록만 남긴다. 사전을 만들지 등은 사용자에게 묻는다.

보고서에 "고치기 전·후"를 모두 적는다. 같은 30문장으로 고치고 재므로 실제보다 좋아 보일 수 있다고 적는다.

## 8. 보고서 (`docs/measure/report.md`)
논문 제목과 링크 → 한 줄 결론 → 측정 조건 → 표 3개 → 틀린 문장 → 고친 것 → 한계.
질문은 측정 세트라 적어도 된다. 통화에서 나온 다른 말은 넣지 않는다. 사람이 센 값(v06 끊김, v07 끼어들기)도 옮겨 적는다.

## 9. 하지 않는 것
세 번째 모델, 모델 다시 학습, 기준값 자동 조정, 녹음 커밋.

## 10. 구현 결과 (구현 때 채움)
- A5: / 사용자가 고른 기본 모델:

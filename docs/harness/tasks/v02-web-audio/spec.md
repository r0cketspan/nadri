# v02-web-audio 상세 설계 — 화면과 소리 주고받기

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v02-web-audio`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
브라우저에서 버튼을 누르고 말하면 글이 보이고, **그 글을 그대로 읽어 준다.** LLM은 아직 없다.
A3(PC 스피커로 들을 때 AI 목소리를 사람 말로 착각하는가)를 확인한다.

## 2. 파일

| 파일 | 내용 |
|---|---|
| `voice/main.py` | FastAPI 앱, 모델 올리기, `/health`, 화면 파일 |
| `voice/ws.py` | `/ws`: 접속 검사, 메시지 읽고 쓰기 |
| `voice/session.py` | 통화 상태와 턴 |
| `voice/vad.py` | Silero 말소리 감지 |
| `web/` | 화면(TypeScript + Vite) |
| `backend/Dockerfile`, `compose.yaml`, `backend/pyproject.toml` | 화면 빌드, 8080 포트, 패키지 |
| `CLAUDE.md` | 웹 테스트와 기동 명령 |

## 3. 컨테이너
- `profiles`를 지운다. 포트는 `127.0.0.1:8080:8080` 하나다.
- `/health`: 모델이 준비되기 전 503, 준비되면 200.
- `voice` 묶음에 `fastapi`, `uvicorn[standard]`, `silero-vad`를 더한다. Silero 모델 파일은 패키지 안에 있다.
- 화면은 Node 빌드 스테이지에서 만들어 `/app/web`에 복사한다. 빌드 context를 레포 루트로 바꾸므로 `COPY` 경로와 루트 `.dockerignore`(`.env`, `.git`, `node_modules` 제외)도 함께 고친다.
- 개발 덮어쓰기는 `./backend/src`를 연결한다.

## 4. 설정

| 환경변수 | 기본값 | 뜻 |
|---|---|---|
| `ALLOWED_ORIGINS` | `http://localhost:8080,http://127.0.0.1:8080` | 접속을 허용할 화면 주소 |
| `VAD_THRESHOLD` | `0.5` | 사람 말소리로 볼 기준 |
| `PREROLL_MS` | `500` | 항상 보관하는 최근 소리 |
| `PTT_MAX_S` | `30` | 버튼을 누르고 말할 수 있는 최대 시간 |

## 5. WebSocket 메시지
architecture.md §5를 따른다. 이 작업에서 쓰는 것만 정확한 모양을 정한다.

**브라우저 → 서버**

| 메시지 | 모양 |
|---|---|
| 소리 | 바이너리 1024바이트(512샘플, 32ms) |
| 시작 / 종료 | `{"type":"start"}` / `{"type":"stop"}` |
| 버튼 누름 / 뗌 | `{"type":"ptt_down"}` / `{"type":"ptt_up"}` |
| 재생 알림 | `{"type":"played","turn":1,"seq":1,"event":"start"}` 또는 `"end"` |

**서버 → 브라우저**

| 메시지 | 모양 |
|---|---|
| 준비 | `{"type":"ready","sample_rate":44100}` (값은 Supertonic이 정한 것) |
| 준비 중 | `{"type":"loading"}` |
| 상태 | `{"type":"state","value":"listening"}` |
| 전사문 | `{"type":"transcript","turn":1,"text":"…","final":false}` |
| 말할 문장 | `{"type":"say","turn":1,"seq":1,"text":"…"}` |
| 소리 | 바이너리: 턴 번호 4바이트 + 문장 번호 4바이트(빅엔디언) + PCM |
| 오류 / 종료 | `{"type":"error","message":"…"}` / `{"type":"end","reason":"replaced"}` |

규칙:
- `Origin`이 없거나 허용 목록에 없으면 연결을 받기 전에 403으로 거절한다.
- JSON은 4KB까지 받는다. 모르는 메시지와 크기가 다른 소리는 버린다.
- 새 접속이 오면 옛 접속에 `end: replaced`를 보내고 닫는다. 옛 통화 정리가 끝난 뒤 새 통화를 받는다.
- 문장 하나의 소리는 0.2초씩 나눠 보낸다. 큰 덩어리 때문에 다른 메시지가 늦는 것을 막는다.

## 6. 서버 동작

1. 켜지면 전사·합성·Silero 모델을 올린다. 그동안 접속한 브라우저에는 `loading`을 보낸다. 실패하면 로그를 남기고 프로세스를 끝낸다.
2. `start` 뒤로 소리를 계속 받는다. 최근 0.5초를 보관하고 Silero를 매 조각에 돌린다.
3. `ptt_down`: 상태가 `idle`이면 `listening`. 보관한 0.5초부터 전사에 넣는다. `idle`이 아니면 무시한다(끼어들기는 v07).
4. `ptt_up` 또는 30초: 상태 `thinking`. 그동안 Silero가 말소리를 한 번도 못 찾았거나 전사가 비면 `idle`.
5. 최종 글을 문장으로 나눠 합성하고 `say`와 소리를 보낸다. 상태 `speaking`.
6. 마지막 문장의 `played end`가 오면 `idle`. 브라우저가 알리지 않으면 소리 길이 + 3초 뒤 `idle`.
7. 연결이 끊기면 전사와 합성을 멈추고 통화를 버린다.

모델 계산은 전사용·합성용 스레드 1개씩에서 한다. 소리를 받는 흐름을 막지 않는다.
음성 원본은 파일로 저장하지 않는다.

**A3 측정**: `speaking` 동안 Silero가 0.3초 이상 말소리로 본 횟수를 로그 `self_hear count=N max_ms=M`로 남긴다. 멈추지는 않는다.

## 7. 화면

- 최대 폭 480px, 가운데. 위에 "Nadri"와 상태, 가운데 대화창, 아래 버튼과 논문 링크.
- 처음에는 "시작" 버튼만 보인다. 누르면 마이크 권한을 받고 소리 재생을 켠다. 그 뒤 "누르고 말하기"와 "종료"를 보여 준다.
- 마이크: `echoCancellation`, `noiseSuppression`을 켠다. 16kHz AudioContext + AudioWorklet에서 512샘플씩 보낸다.
- 재생: `ready`의 샘플레이트로 AudioContext를 따로 만든다. 문장 순서대로 이어 붙이고 문장마다 `played`를 보낸다.
- 글은 `textContent`로만 그린다.
- 버튼에서 손을 떼는 일이 창 밖에서 일어나도 `ptt_up`을 보낸다(pointer capture).

| 상황 | 화면 글 |
|---|---|
| 모델 준비 전 | 준비 중이에요. 잠시만 기다려 주세요. |
| 마이크 거부 | 마이크를 쓸 수 없어요. 브라우저에서 허용해 주세요. |
| 연결 끊김 | 연결이 끊겼어요. (다시 시작 버튼) |
| 다른 창에서 접속 | 다른 창에서 통화를 시작했어요. |
| 전사·합성 오류 | 문제가 생겼어요. 다시 말해 주세요. |

합성만 실패하면 글은 그대로 보여 준다.

## 8. 하지 않는 것
LLM과 글 입력(v03), 자동 턴 종료(v06), 끼어들기(v07), 휴대폰 접속.

## 9. 구현 결과 (구현 때 채움)
- A3:

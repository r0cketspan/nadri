# v05-call-record 상세 설계 — 기록과 사용 한도

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v05-call-record`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
통화와 턴을 DB에 남긴다. 하루 300턴, 통화 30분, 말 없이 2분이라는 한도를 건다.
이 작업이 끝나면 1단계(누르고 말하기)가 완성된다.

## 2. 파일

| 파일 | 내용 |
|---|---|
| `backend/alembic/versions/0002_voice_calls.py` | 테이블 2개를 만드는 스크립트 |
| `core/models/voice.py` | 테이블 모델 `Call`, `Turn` |
| `voice/record.py` | 저장, 오늘 턴 세기, 90일 삭제 |
| `voice/session.py`, `voice/main.py` | 시각 재기, 한도, 하루 한 번 삭제 |
| `core/config.py`, `compose.yaml` | 설정, DB 접속 |

## 3. 테이블
이름과 한글 설명은 `docs/images/src/erd.py`와 같다.

**`calls` (통화)**

| 컬럼 | 타입 | 규칙 |
|---|---|---|
| id | uuid | 기본키 |
| started_at | timestamptz | 필수, 기본 지금 |
| ended_at | timestamptz | |
| end_reason | text | `user`, `disconnected`, `replaced`, `silence`, `max_time`, `daily_limit`, `server` 중 하나 |

**`turns` (턴)**

| 컬럼 | 타입 | 규칙 |
|---|---|---|
| id | bigint | 기본키, 자동 증가 |
| call_id | uuid | `calls.id`. 통화를 지우면 함께 지워짐 |
| turn_no | int | 필수. 통화 안에서 겹치지 않음 |
| input_type | text | `voice` 또는 `text` |
| transcript | text | 필수 |
| answer | text | |
| decision | text | `direct` 또는 `tool` |
| tool_records | jsonb | 필수, 기본 `[]` |
| verification | jsonb | v08에서 채움 |
| timings | jsonb | 필수, 기본 `{}` |
| input_tokens, output_tokens | int | |
| interrupted | boolean | 필수, 기본 `false`. v07에서 채움 |
| error | text | 오류 종류 이름만 |
| created_at | timestamptz | 필수, 기본 지금. 찾기 빠르게 인덱스 |

- 만드는 계정은 `nadri_app`. **툴 서버 계정(`nadri_tools`)에는 아무 권한도 주지 않는다.** 대화 내용을 볼 필요가 없다.
- `voice`는 `nadri_app`으로 접속하고, 테이블 생성(`ingest`)이 끝난 뒤 켜진다.
- 음성은 저장하지 않는다. 툴 결과는 하나에 4,000자까지만 저장한다.

## 4. 저장 순서

1. `start` → `calls` 1줄을 만든다.
2. 질문이 정해지면 **LLM을 부르기 전에** 오늘 턴을 세고 `turns` 1줄을 만든다.
3. 턴이 끝나면 답, 툴, 시각, 토큰을 채운다.
4. 통화가 끝나면 끝난 시각과 이유를 적는다.
5. 서버를 켤 때 끝난 시각이 없는 옛 통화는 이유 `server`로 닫는다.

2번이 실패하면 LLM을 부르지 않는다. 한도를 셀 수 없으면 비용을 막을 수 없기 때문이다. 이때 "지금은 답하기 어려워요"라고 말한다.
3·4번이 실패하면 로그만 남기고 통화는 이어 간다.
빈 전사처럼 LLM을 부르지 않은 것은 턴으로 세지 않는다.

## 5. 구간별 시각 (`timings`)
서버가 아는 시각을 ISO 문자열로 적는다. 없는 구간은 키를 넣지 않는다.

| 키 | 뜻 |
|---|---|
| `speech_end` | 말 끝. 지금은 버튼을 뗀 때. 글이면 글을 받은 때 |
| `stt_done` | 전사 끝 |
| `llm_first` | 앞단 첫 글자 |
| `decided` | 바로 답/툴 판단 |
| `filler_start` | 첫 안내 멘트 재생 시작 |
| `tools` | 툴마다 이름, 시작, 끝 |
| `verify_done` | 검증 끝(v08) |
| `answer_start`, `answer_end` | 답 소리 시작과 끝(`played`를 받은 때) |

판단 전에 말이 나올 수 있다. 바로 답이면 첫 문장을 내보낸 때를 `decided`로 적는다.

## 6. 한도

| 한도 | 기본값 | 닿으면 |
|---|---|---|
| `MAX_TURNS_PER_DAY` | 300 | LLM을 부르지 않고 안내 뒤 종료 |
| `MAX_CALL_S` | 1800 | `idle`이면 바로, 답하는 중이면 그 답을 마친 뒤 안내하고 종료 |
| `MAX_SILENCE_S` | 120 | 안내 뒤 종료 |

- 하루는 한국 시각 0시에 바뀐다. 실패한 턴도 LLM을 불렀으면 센다.
- 말 없는 시간은 `idle`일 때만 센다. 말소리, 글 입력, AI 답이 끝난 때 0으로 돌린다.
- 30분이 지나면 새 질문을 받지 않는다.
- 안내 음성은 켤 때 미리 만든다.

| 이유 | 말 |
|---|---|
| 하루 한도 | 오늘 쓸 수 있는 질문을 다 썼어요. 내일 다시 이용해 주세요. |
| 30분 | 통화 시간이 30분이 되어 마칠게요. |
| 말 없음 | 한동안 말씀이 없어서 통화를 마칠게요. |

## 7. 90일 삭제
켤 때 한 번, 그 뒤 24시간마다 `started_at`이 90일보다 오래된 통화를 지운다. 턴도 함께 지워진다. 지운 개수를 로그에 남긴다. 실패하면 다음 날 다시 한다.

## 8. 하지 않는 것
지난 통화를 보는 화면, 관리자 화면, 측정표(v09), 음성 저장.

## 9. 구현 결과 (구현 때 채움)

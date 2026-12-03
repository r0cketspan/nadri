# v01-gpu 테스트 설계

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

## 1. 단위 테스트
진짜 모델은 쓰지 않는다. `cd backend && uv run pytest -m "not integration" -q`

| ID | 파일 | 확인할 것 | 기대 |
|---|---|---|---|
| U1 | `tests/core/test_config.py` | 기본 설정 | §5 표와 같음 |
| U2 | 〃 | DB 값 없이 `Settings()` | 만들어짐. `database_url`만 `RuntimeError` |
| U3 | `tests/voice/test_stt_nemotron.py` | 작은 소리를 여러 번 `feed` | 첫 조각과 다음 조각의 크기·시작 위치가 맞음 |
| U4 | 〃 | 조각이 덜 찬 채 `finish` | 무음으로 채워 마지막 조각까지 모델에 들어감 |
| U5 | 〃 | `cancel` 뒤 늦게 나온 글 | `on_partial`이 불리지 않음 |
| U6 | 〃 | `cancel` 뒤 바로 `open` | 앞 스레드가 끝난 다음 시작 |
| U7 | 〃 | 모델 스레드에서 오류 | `finish`가 `SttError` |
| U8 | 〃 | 모델이 5초 안에 안 끝남(시간은 가짜) | `SttError` |
| U9 | `tests/voice/test_tts_supertonic.py` | 세션 하나가 CPU | `load`가 오류 |
| U10 | 〃 | `TTS_DEVICE=cpu` | GPU 설정을 건드리지 않음 |
| U11 | 〃 | 범위를 넘는 소리 값 | 잘라서 16비트로 바꿈 |
| U12 | 〃 | 빈 글 | `ValueError` |
| U13 | `tests/voice/test_imports.py` | torch 등이 없는 환경 | `nadri.voice` import 성공 |

## 2. 실제 GPU 확인
`docker compose --profile voice build voice` 뒤 spec §8 명령을 실행한다. 통과 기준 6개를 모두 만족해야 한다. 결과 표를 spec §10에 붙인다.
기존 이미지도 다시 만들어 `docker compose up -d`가 전처럼 되는지 본다(패키지 묶음을 바꿨으므로).

## 3. 사용자 확인
| ID | 할 일 | 볼 것 |
|---|---|---|
| H1 | 만들어진 WAV 8개 듣기 (Windows에서 열 위치를 알려 준다) | 끊김, 잡음, 이상한 발음 |
| H2 | 목소리 10개 중 하나 고르기 | `TTS_VOICE` 값 |

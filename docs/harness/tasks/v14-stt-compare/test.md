# v14-stt-compare 테스트 설계

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

## 1. 단위 테스트 (가짜 모델)

| ID | 파일 | 확인할 것 | 기대 |
|---|---|---|---|
| U1 | `tests/voice/test_stt_whisper.py` | `feed` 여러 번 → `finish` | 전체가 한 번에 들어감, 조각 글을 이어 붙임 |
| U2 | 〃 | `feed` 없이 `finish` | 빈 글, 모델 0번 |
| U3 | 〃 | `cancel` 뒤 늦은 결과 | 버림. 다음 `open`은 새 소리만 |
| U4 | 〃 | 모델 오류 / 5초 초과 | `SttError` |
| U5 | 〃 | 16비트 소리 | -1~1 값으로 바뀜 |
| U6 | 〃 | 모델에 준 설정 | §3과 같음 |
| U7 | `tests/voice/test_stt_select.py` | `nemotron` / `whisper` / 다른 값 | 그 구현 하나만 올림 / 〃 / 오류 |
| U8 | `tests/voice/test_imports.py` | `faster-whisper`가 없는 환경 | import 성공 |
| U9 | `tests/measure/test_compare.py` | 두 결과 | 차이가 맞음, 시각 없는 턴 빠짐 |
| U10 | 〃 | 문장 목록이나 소리 종류가 다름 | 오류 |
| U11 | 〃 | 차이가 작음 | "차이를 말할 수 없음" |
| U12 | `tests/measure/test_run.py` | `--save` 이름이 이미 있음 / `../x` | 시작 전에 오류 |
| U13 | 〃 | 저장 파일 | 설정 있음, 비밀값 없음 |
| U14 | 〃 | 중간에 중단 | 그때까지 저장하고 `complete:false`. `compare`는 거절 |

## 2. 실제 확인
1. Whisper로 켜서 통화 1번. GPU에 Nemotron이 없다.
2. Nemotron으로 되돌려 통화 1번.
3. §5의 네 번 측정. 실패한 문장이 있으면 이유를 적는다.
4. 끝난 뒤 `docker compose exec voice env`에서 `STT_PROVIDER`·`MODERATION_ENABLED`가 기본값.
5. `git status`에 녹음과 결과 파일이 없다.

## 3. 사용자 확인

| ID | 할 일 | 볼 것 |
|---|---|---|
| H1 | 질문 30개 녹음(측정 전) | `eval/voice/audio/<id>.wav` |
| H2 | 관광과 무관한 질문의 답 | 거절이 맞았는지 표시 |
| H3 | 보고서 읽기 | 이해되는지 |
| H4 | 기본 전사 모델 정하기 | Nemotron 유지 또는 Whisper |

# v09-measure 테스트 설계

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

## 1. 단위 테스트 (가짜 서버와 시간)

| ID | 파일 | 확인할 것 | 기대 |
|---|---|---|---|
| U1 | `tests/measure/test_score.py` | 같은 글 / 한 글자 다름 / 빈 전사 | 0 / 1÷글자 수 / 1 |
| U2 | 〃 | 공백·문장부호만 다름 | 0 |
| U3 | 〃 | `refs`에 있는 표기 | 가장 작은 오류율 |
| U4 | 〃 | 전체 글자 오류율 | 문장 평균이 아니라 글자 합계로 계산 |
| U5 | 〃 | 툴 여러 개 중 하나가 정답 | 맞음 |
| U6 | 〃 | 인자 글 포함 / 다른 값 / 인자 없음 | 맞음 / 틀림 / 틀림 |
| U7 | 〃 | 아직 없는 툴 | 툴 채점에서 빠지고 빠진 수가 나옴 |
| U8 | 〃 | 중앙값·p95, 값 0개 | 계산값, "-" |
| U9 | `tests/measure/test_sentences.py` | 질문 파일 | 30개, ID 안 겹침, 묶음 개수가 spec과 같음 |
| U10 | `tests/measure/test_client.py` | 소리 보내기 | 512샘플, 32ms 간격, 앞 무음 1초 |
| U11 | 〃 | 문장 3개 재생 알림 | 겹치지 않고 순서대로 |
| U12 | 〃 | 60초 무응답, 연결 끊김 | 실패로 적고 다음 문장 |
| U13 | 〃 | 44.1kHz 파일 / 스테레오 파일 | 16kHz로 바꿈 / 오류 |
| U14 | `tests/measure/test_run.py` | 통화 중, 남은 턴 부족, 파일 없음 | 시작하지 않음. 접속 0번 |
| U15 | 〃 | 중간에 중단 | 그때까지의 표 |
| U16 | `tests/measure/test_report.py` | 시각이 없는 턴 | "-"로 나오고 계산에서 빠짐 |
| U17 | 〃 | 합성 소리 | 경고 문구 |
| U18 | `tests/voice/test_ws.py` | `start` | `started`와 `call_id` |

## 2. 실제 확인
1. `measure synth` 뒤 소리 30개가 생기고 GPU 메모리가 늘지 않는다.
2. `measure run --audio synth --only s01 s11`이 2문장의 표를 낸다.
3. 전체 30문장을 한 번 돌린다.
4. `git status`에 녹음 파일이 나오지 않는다.

## 3. 사용자 확인

| ID | 할 일 | 볼 것 |
|---|---|---|
| H1 | 질문 30개 읽기 | 실제로 물을 만한 말인지, 기대 결과가 맞는지 |
| H2 | 결과표 보기 | 이해되는지 |
| H3 | 30개 녹음 (v14 전까지) | 조용한 방, 평소 말투 |

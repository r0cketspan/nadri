# v02-web-audio 테스트 설계

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

## 1. 서버 단위 테스트 (가짜 전사·합성·Silero)

| ID | 파일 | 확인할 것 | 기대 |
|---|---|---|---|
| U1 | `tests/voice/test_ws.py` | Origin 없음 / 다른 주소 | 403 |
| U2 | 〃 | 허용한 Origin | 연결됨 |
| U3 | 〃 | 모델 준비 전 접속 | `loading` 다음 `ready` |
| U4 | 〃 | 두 번째 접속 | 첫 접속에 `end: replaced`, 두 번째는 사용 가능 |
| U5 | 〃 | 4KB 넘는 JSON, 모르는 메시지, 1023바이트 소리 | 버리고 통화는 유지 |
| U6 | 〃 | 소리 머리글 | 턴·문장 번호가 빅엔디언 8바이트 |
| U7 | `tests/voice/test_session.py` | 누름 → 소리 → 뗌 | `listening → thinking → speaking → idle` |
| U8 | 〃 | 누르기 전 0.5초 | 전사에 들어감 |
| U9 | 〃 | 말소리 없음 / 빈 전사 | 합성 없이 `idle` |
| U10 | 〃 | `speaking` 중 `ptt_down` | 무시 |
| U11 | 〃 | 30초 넘게 누름 | 스스로 전사를 끝냄 |
| U12 | 〃 | `played`가 안 옴(시간은 가짜) | 소리 길이 + 3초 뒤 `idle` |
| U13 | 〃 | 합성 실패 | `say` 글은 보내고 `idle` |
| U14 | 〃 | 연결 끊김 | 전사 `cancel`, 남은 작업 없음 |
| U15 | 〃 | 전사가 오래 걸림 | 그동안에도 소리를 받음 |
| U16 | `tests/voice/test_vad.py` | 기준 위·아래 값 | 말소리 시작·끝 구분 |
| U17 | `tests/voice/test_main.py` | `/health` | 준비 전 503, 뒤 200 |

## 2. 화면 테스트

| ID | 도구 | 확인할 것 |
|---|---|---|
| W1 | Vitest | 소리를 512샘플씩 자르고 16비트로 바꿈 |
| W2 | Vitest | 문장을 순서대로 재생하고 `played`를 보냄 |
| W3 | Vitest | 글 속 `<img onerror>`가 글자로만 보임 |
| W4 | Playwright(가짜 마이크, 가짜 서버) | 시작 → 누르기 → 글 표시 → 종료 |
| W5 | Playwright | 마이크 거부, 연결 끊김, 준비 중 안내 |
| W6 | Playwright | 논문 링크가 보임. 1280px에서 폭 480px 이하, 390px에서 꽉 참 |

## 3. 실제 확인
`docker compose up -d --build voice` 뒤 `docker compose ps`에서 호스트 포트가 `127.0.0.1:8080`뿐인지, `curl -H "Origin: http://evil.example"` WebSocket 요청이 403인지 본다.

## 4. 사용자 확인

| ID | 할 일 | 볼 것 |
|---|---|---|
| H1 | Windows 브라우저에서 `localhost:8080` 열고 5번 말하기 | 글이 맞고 그대로 읽어 줌 |
| H2 | 스피커로 10번 듣기, 아무 말도 하지 않기 | 로그의 `self_hear` 횟수(A3) |
| H3 | 새로고침, 탭 2개 | 새 탭만 살아 있음 |

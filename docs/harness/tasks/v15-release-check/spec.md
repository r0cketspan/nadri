# v15-release-check 상세 설계 — 마무리 점검

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v15-release-check`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
처음 받은 사람처럼 **빈 환경에 설치해 켜지는지** 확인하고, 문서를 실제와 맞춘다.
기능은 더하지 않는다. 고장이 나오면 그 작업의 코드를 고치고 테스트를 더한다.

## 2. 파일

| 파일 | 내용 |
|---|---|
| `backend/tests/test_compose.py` | 컨테이너 설정 검사 |
| `.env.example` | 키 이름과 설명 |
| `README.md`, `CLAUDE.md` | 설치·사용 방법, 명령어 |
| `TECH_STACK.md`, `SECURITY_GUIDE.md`, `docs/harness/{architecture,erd}.md` | 실제와 다른 곳만 |

## 3. 컨테이너 설정 검사 (자동)
`compose.yaml`을 읽어 검사한다. 실제로 켜지 않는다.

| 검사 | 기대 |
|---|---|
| 컨테이너 | 5개: `postgres`, `lightrag`, `ingest`, `tour-tools`, `voice` |
| 밖으로 연 포트 | `127.0.0.1:8080:8080` 하나 |
| 우리 이미지 3개(`ingest`, `tour-tools`, `voice`) | `cap_drop: [ALL]`, `no-new-privileges`, Dockerfile 마지막 사용자가 `nadri` |
| 금지 | `privileged`, 호스트 네트워크, Docker 소켓 연결 |
| 비밀값 | 아래 표에 있는 것만 |
| 켜는 순서 | `voice`와 `tour-tools`는 `ingest`가 끝난 뒤 |
| GPU | `voice`만 |

| 컨테이너 | 가져도 되는 비밀값 |
|---|---|
| `postgres` | DB 비밀번호 4개 |
| `lightrag` | OpenAI 키, LightRAG 키, LightRAG DB 비밀번호 |
| `ingest` | 앱 DB 비밀번호, TourAPI 키, LightRAG 키, 툴 서버 키 |
| `tour-tools` | 툴 DB 비밀번호, LightRAG 키, 툴 서버 키, TourAPI·기상청·서울·집중률 키 |
| `voice` | OpenAI 키, 앱 DB 비밀번호, 툴 서버 키 |

`compose.dev.yaml`은 **`127.0.0.1`에만** 포트를 여는지 본다.
`.env.example`의 이름은 `compose.yaml`이 쓰는 비밀값 이름과 같아야 하고, 값은 모두 비어 있어야 한다.

## 4. 빈 환경 설치

**지우면 안 되는 것**: 지금 쓰는 데이터(`nadri_*` 볼륨). 설치 시험은 이름이 다른 `nadri-clean`으로 한다.

1. 새 폴더에 레포를 받는다. `.env`는 문서대로 새로 만든다. DB 비밀번호와 내부 키는 새 값, 외부 API 키는 사용자가 넣는다.
2. 켜기 전에 `docker compose -p nadri-clean config`에서 볼륨 이름이 모두 `nadri-clean_`으로 시작하는지 확인한다. 아니면 멈춘다.
3. 쓰던 서비스를 **볼륨을 남기고** 내린다: `docker compose -p nadri down`. `-v`를 붙이지 않는다. GPU와 8080 포트를 함께 쓸 수 없기 때문이다.
4. README 순서를 그대로 따른다. README에 없는 일을 해야 했다면 **그것이 문서 오류다.**
5. 서울 관광지 5건만 적재한다. TourAPI 한도는 DB마다 따로 세지만 **실제 한도는 키 하나를 함께 쓴다.** 그날 쓰던 쪽의 호출 수를 먼저 보고, 합계가 하루 한도를 넘지 않을 때만 한다.
6. 확인이 끝나면 **사용자에게 물은 뒤** `docker compose -p nadri-clean down -v`로 시험용 볼륨을 지운다. 볼륨 이름을 다시 보고 지운다.
7. 쓰던 서비스를 다시 켜고 관광 데이터 건수가 처음과 같은지 본다. 이미지 이름이 같으므로 원래 폴더에서 다시 빌드한다.

모델을 다시 내려받으므로 수 GB의 디스크와 시간이 든다. 이미지 빌드 캐시는 남아 있어 완전히 새 PC와는 다르다. 이 차이를 결과에 적는다.

## 5. 켠 뒤 확인

| 확인 | 기대 |
|---|---|
| `docker compose ps -a` | `ingest`는 종료 0, 나머지는 켜짐 |
| 열린 포트 | 8080 하나, `127.0.0.1` |
| 허용되지 않은 `Origin` | 거절 |
| 실행 사용자 | 우리 컨테이너는 root가 아님 |
| 툴 | 키를 모두 넣으면 9개 |
| 로그 | 비밀값 없음. `.env` 값 하나하나를 찾아 **개수만** 출력한다 |
| 다시 시작 | `docker compose restart` 뒤 통화됨, 기록 남음 |
| 서버 하나 끔 | `tour-tools`를 꺼도 인사에는 답함 |
| 선택 키(기상청·서울·집중률) 없음 | 그 툴만 빠지고 켜짐 |
| Git 기록 | `.env`와 녹음이 커밋된 적 없음 |

## 6. 문서 맞추기
- README: 준비물(Windows 11, WSL2, NVIDIA 드라이버, Docker GPU 설정, 필요한 디스크), 설치, 사용, 끄기, 자주 나는 문제, 논문 링크, 측정 결과 링크.
- 실제 명령과 다른 설명, 사라진 파일 이름, "예정"이라고 남은 글을 고친다.
- architecture §15의 A1~A9에 결과를 적는다. A8(iPhone)은 **"모름"으로 남긴다**(G4 Q2).
- v1.0은 PC 브라우저에서만 되고, 로그인이 없으며, 입력 검사가 없다는 것을 README에 그대로 적는다.
- 내부 링크와 이미지가 열리는지 확인한다.

## 7. 처음부터 끝까지 통화 (NFR-262)
열기 → 마이크 허용 → 인사 → 관광 질문(안내 멘트, 답, 출처) → "거기 몇 시까지 해?" → 말하는 중 끼어들기 → 종료.
더 자세한 시나리오는 Phase 6의 통합테스트 설계에서 만든다.

## 8. 하지 않는 것
휴대폰 접속(v15 뒤에 따로), 클라우드 배포, 자동 배포, `prod` 병합과 `v1.0` 태그(사용자 승인 뒤 따로).

## 9. 구현 결과 (구현 때 채움)
- 설치에 걸린 시간과 디스크: / README에서 고친 것: / 남은 문제:

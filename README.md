<p align="center">
  <img src="./docs/images/banner.png" alt="Nadri — 말로 묻고 음성으로 듣는 관광 안내" width="100%">
</p>

> **기반 논문**: [A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models](https://arxiv.org/abs/2609.19334) (arXiv:2609.19334)

## Nadri는?

**한국어로 관광을 물어보면 음성으로 답해 주는 웹앱**입니다.

> 🙋 "경복궁 몇 시까지 해?"
> 🤖 "관광 정보를 찾아볼게요. 잠시만 기다려 주세요." → 조회한 결과를 음성과 글로 답변

| | 특징 | 설명 |
|:-:|---|---|
| 🎙️ | **음성 대화** | 말이나 글로 물으면 음성과 글로 답합니다 |
| ✋ | **끼어들기** | AI가 말하는 중에 말을 걸면 멈추고 듣습니다 |
| 🔎 | **실제 데이터** | 관광 정보는 공공데이터를 조회해 답합니다 |
| ✅ | **답변 검증** | 조회한 답은 틀린 내용이 없는지 확인하고 말합니다 |

## 아키텍처

![Nadri 아키텍처](./docs/images/architecture.png)

- **Front-End**: 듣고, 바로 답할지 조회할지 판단하고, 말합니다.
- **Back-End**: 조회가 필요할 때 LangGraph Agent가 Tool을 호출합니다.

📄 [아키텍처 자세히](docs/harness/architecture.md)

## 기술 스택

| 구분 | 기술 |
|---|---|
| STT (음성 → 글) | Nemotron 3.5 ASR |
| TTS (글 → 음성) | Supertonic 3 |
| 음성 감지 | Silero VAD · Smart Turn |
| LLM · Agent | gpt-6-luna · LangGraph |
| 검색 · DB | LightRAG · PostgreSQL + pgvector |
| 서버 · 화면 | FastAPI · WebSocket · TypeScript + Vite |
| 실행 환경 | Docker Compose · WSL2 · RTX 4060 8GB |

📄 [기술 스택 자세히](TECH_STACK.md)

## DB 구조

| 구분 | 테이블 |
|---|---|
| 통화 | `calls` · `turns` |
| 관광 데이터 | `tour_items` · `wiki_pages` |
| 수집 작업 | `ingest_runs` · `ingest_state` |

<details>
<summary><b>ERD 펼쳐 보기</b></summary>

![Nadri DB ERD](./docs/images/erd.png)

</details>

📄 [DB 구조 자세히](docs/harness/erd.md)

## AI 보안

| 항목 | 방법 |
|---|---|
| 유해한 답변 | 말하기 전에 모든 답을 검사 |
| 지어낸 답변 | 조회한 답을 Tool 결과와 대조 |
| 권한 | Tool 9개 모두 읽기 전용 |
| 개인정보 | 음성은 저장하지 않고, 글 기록은 90일 뒤 삭제 |

📄 [보안 자세히](SECURITY_GUIDE.md) (보류한 항목과 남는 위험 포함)

## 레포 구조

```
├── backend/   # 음성 서버 · Agent · Tool · 데이터 수집
├── web/       # 웹 화면
├── infra/     # DB · LightRAG 설정
├── eval/      # 음성 측정 세트
└── docs/      # 설계 문서 · 이미지
```

## 개발 방식 — 하네스 엔지니어링

<p align="center">
  <a href="https://github.com/r0cketspan/debugs-choi-harnes"><img src="https://raw.githubusercontent.com/r0cketspan/debugs-choi-harnes/HEAD/banner.svg" alt="debugs-choi-harnes" width="720"></a>
</p>

Nadri는 직접 만든 Claude Code 플러그인 **[debugs-choi-harnes](https://github.com/r0cketspan/debugs-choi-harnes)** 로 개발합니다.

> **"OOO 만들어줘" 한 문장으로 시작해, 중요한 결정마다 사람이 승인합니다.**

| 순서 | 사람이 승인하는 것 |
|:-:|---|
| G1 | 요구사항 |
| G2 | 기술 스택 |
| G3 | 아키텍처 |
| G4 | 작업 목록 — **승인 전에는 코드를 수정하지 않음** |
| G5 | 완성한 코드 병합 |

🚀 **내 프로젝트에도 써 보기** — Claude Code에 차례로 입력하세요.

```
/plugin marketplace add r0cketspan/debugs-choi-harnes
/plugin install debugs-choi-harnes@debugs-choi-harnes-marketplace
/new 할일 관리 웹앱
```

⭐ 도움이 됐다면 [Star](https://github.com/r0cketspan/debugs-choi-harnes)를 눌러 주세요! · 📄 [Nadri 진행 상황](docs/harness/PROGRESS.md)

## 데이터 출처

| 데이터 | 출처 |
|---|---|
| 관광 정보 | 한국관광공사 TourAPI 4.0 |
| 날씨 | 기상청 단기예보 |
| 혼잡도 | 서울 실시간 도시데이터 · 한국관광공사 관광지 집중률 예측 |

이미지와 콘텐츠에는 공공누리 유형과 출처를 표기합니다.

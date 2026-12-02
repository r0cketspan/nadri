# nadri — 관광 안내 Voice AI Agent (파일럿)

휴대폰 웹 화면에서 **마이크로 한국어 관광 문의를 하면 음성으로 답하는** Voice AI Agent입니다. 답의 근거는 한국관광공사 **TourAPI 4.0** 공공데이터입니다.

> **기반 논문**: Ke Hu 외, **"A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models"**, arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 이 프로젝트는 이 논문의 동작(바로 답하기 / 필러를 먼저 말하고 툴 호출 / 끼어들기)을 한국어 관광 안내로 재현하는 개인용 파일럿입니다.

> **상태: 재설계 중 (2026-12-02)** — 요구사항(G1)·기술스택(G2) 승인 완료, 다음은 아키텍처(G3)입니다. 데이터·검색 뒷단(TourAPI 적재 → 위키 → LightRAG → MCP 툴)은 구현되어 있습니다. 진행 상황은 [`docs/harness/PROGRESS.md`](docs/harness/PROGRESS.md)에 있습니다.
> **아래 "아키텍처" 그림, "DB 구조", "레포 구조", "보안" 절은 아직 이전(텍스트 챗봇) 설계입니다. G3에서 바꿉니다.**

## 무엇을 하나

- **음성으로 묻고 음성으로 답하기**: 로그인 없이 웹앱 화면 하나에서 말하거나 글로 물으면 음성과 글로 함께 답합니다. 우선 본인 1명, PC 브라우저부터 확인합니다.
- **바로 답하기 / 필러 후 조회**: 바로 답할 수 있는 말은 즉시 답합니다. 조회가 필요하면 "확인해 볼게요" 같은 필러를 먼저 말하고, 그동안 툴을 호출해 최종 답을 말합니다.
- **끼어들기(전이중)**: AI가 말하는 중에도 계속 듣고, 사용자가 말하면 멈추고 듣습니다.
- **근거 있는 답변**: 운영시간·요금·위치 같은 관광 정보는 LLM이 기억으로 답하지 않습니다. 공공데이터를 조회한 결과로만 답하고, **출처와 기준일**을 화면에 보여 줍니다.
- **하이브리드 검색**: 조건·수치 질문은 정형 DB 조회로, 서술형 질문은 위키 기반 Graph RAG(LightRAG)로 답합니다.
- **답변 검증**: 툴 호출을 거쳐 나온 답변만 검증 에이전트가 툴 결과와 한 번 대조한 뒤 말합니다.
- **측정**: 필러 지연·최종 답변 지연·전사 정확도·도구 선택 정확도·턴 감지 오판을 기록해 논문 수치와 비교합니다.

## 아키텍처

![관광 챗봇 아키텍처](./docs/images/architecture.png)

실선은 내부 호출, 점선은 외부 서비스 호출입니다. 외부 접속은 Cloudflare Tunnel(`cloudflared` → Nginx)로만 받아 호스트에 여는 인바운드 포트가 없고, 나머지 서비스는 Docker Compose 내부 네트워크에만 둡니다.

## 기술 스택

| 영역 | 선택 |
|---|---|
| 음성 → 글(STT) | Nemotron 3.5 ASR Streaming 0.6B (로컬 GPU) |
| 말소리·끼어들기 / 말 끝 감지 | Silero VAD / Smart Turn v3.2 |
| 글 → 음성(TTS) | Supertonic 3 (로컬 GPU, 문장 단위) |
| LLM | OpenAI `gpt-6-luna` (판단·답변·검증·인덱싱) |
| 에이전트 | 앞단 판단 LLM + 뒷단 LangGraph (툴이 필요할 때만) |
| 툴 | 자체 MCP 서버 `tour-tools`, 9개 (3개 구현됨) |
| 서버 / 음성 연결 | FastAPI (Python 3.12, uv) / WebSocket |
| 화면 | 웹앱 1장 (TypeScript + Vite), 음성·글 입력 |
| Graph RAG / DB | LightRAG / PostgreSQL + pgvector, 임베딩 `text-embedding-3-small` |
| 출력 검사 | OpenAI Moderation + 툴을 쓴 답은 검증 1회 |
| 테스트 | pytest · Vitest · Playwright |
| 실행 | Docker Compose (WSL2), RTX 4060 8GB + NVIDIA Container Toolkit |

자세한 내용은 [`TECH_STACK.md`](TECH_STACK.md)에 있습니다.

## DB 구조 (ERD)

![nadri DB ERD](./docs/images/erd.png)

PostgreSQL 한 대 안에 DB를 2개 둡니다. `nadri` DB에는 위 그림의 앱 테이블 18개가 있고, RAG용 벡터·그래프는 별도 DB `lightrag`에 두며 LightRAG가 직접 관리합니다. 테이블·컬럼의 한글 명칭은 실제 DDL에도 `COMMENT`로 들어갑니다. 설계 근거는 [`docs/harness/architecture.md`](docs/harness/architecture.md) §5에 있습니다.

## 레포 구조 (계획)

```
myAgent/
├── compose.yaml        # 8개 서비스 (Docker Compose)
├── SECURITY_GUIDE.md   # AI 보안 가이드
├── web/                # Next.js — 챗봇 UI + 관리자 백오피스 + PWA
├── backend/            # Python(uv) — FastAPI(api) · LangGraph 에이전트 · 입력/출력 검사 · MCP 서버(tools) · 수집·평가(ingest)
├── infra/              # nginx, LightRAG 설정, PostgreSQL 초기화
├── eval/               # 골든 Q&A 평가셋 · 공격 질문 세트
└── docs/
    ├── analysis/       # 사전 분석
    ├── harness/        # 요구사항 · 아키텍처 · ERD · 작업목록 · 작업별 스펙
    └── images/         # 구성도 · ERD (src/에 생성 스크립트)
```

## 보안

LLM 보안은 한 번에 완벽히 막을 수 없어서, 여러 겹으로 막고 뚫려도 피해가 없게 권한을 최소로 둡니다.

- **입력 검사**: 대화 속 개인정보(주민번호·전화번호·카드번호 등)를 먼저 가리고, OpenAI Moderation API와 LLM 분류기로 유해 요청·탈옥·프롬프트 인젝션을 거릅니다. 검사가 실패하면 차단합니다.
- **최소 권한**: 에이전트가 쓸 수 있는 툴은 읽기 전용 5개뿐이고, 관광 툴 서버는 SELECT만 되는 DB 계정을 씁니다.
- **출력 검사**: 검증 에이전트가 프롬프트 유출·개인정보·관광 범위 이탈을 확인하고, 화면은 HTML·이미지를 렌더링하지 않으며 툴 결과에 있던 링크만 허용합니다.
- **개인정보**: 가린 텍스트만 저장하고, 위치 좌표는 저장하지 않으며, 대화는 90일 후 삭제합니다. 외부 추적 서비스로 대화를 보내지 않습니다.
- **점검**: 공격 질문 세트를 매일 돌려 방어율을 품질 보고서에 기록합니다.

자세한 설계는 [`SECURITY_GUIDE.md`](SECURITY_GUIDE.md)에 있습니다.

## 시작하기 (구현 후 채울 예정)

준비물:
- WSL2 Ubuntu-22.04 (또는 Linux) + Docker / Docker Compose
- [공공데이터포털](https://www.data.go.kr)에서 발급한 한국관광공사 TourAPI 인증키
- OpenAI API 키

API 키 같은 비밀값은 `.env` 파일에만 넣고, `.env`는 git에 커밋하지 않습니다.
실행 명령은 구현이 끝나면 이 섹션에 추가합니다.

## 개발 방식

이 레포는 [`debugs-choi-harnes`](https://github.com/r0cketspan/debugs-choi-harnes)의 승인 게이트 파이프라인을 따릅니다.

```
요구사항(G1) → 기술스택(G2) → 아키텍처(G3) → 작업목록(G4)
  → 작업별 spec/test → 작업 브랜치 구현 → dev 병합(G5) → E2E 테스트 설계
```

- 각 단계의 산출물은 [`docs/harness/`](docs/harness/)에 있습니다.
- 작업목록(G4)이 승인되기 전에는 소스코드를 작성하지 않습니다.
- 개발 규칙(주석, 커밋 등)은 [`CLAUDE.md`](CLAUDE.md)에 있습니다.

## 데이터 출처

이 서비스는 한국관광공사 TourAPI 4.0 데이터를 사용합니다. 이미지와 콘텐츠에는 공공누리 유형과 "한국관광공사" 출처를 표기합니다.

v1.1 이후에는 아래 데이터 원천을 단계적으로 추가할 계획입니다. 조사 내용은 [`docs/analysis/01-data-sources.md`](docs/analysis/01-data-sources.md)에 있습니다.

| 원천 | 데이터 |
|---|---|
| 비짓제주 관광정보 API (제주관광공사) | 제주 관광지·숙박·음식점·축제 상세 정보 |
| 서울 실시간 도시데이터 (서울시) | 주요 관광지 실시간 혼잡도 |
| 문화데이터광장 (한국문화정보원) | 전시·공연·문화행사 |
| 관광빅데이터 (한국관광공사) | 지역별 방문자 수 추이 |

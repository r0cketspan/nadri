# TECH_STACK.md

관광 안내 **Voice AI Agent 파일럿**의 기술 구성 문서(개발자용). **G2 승인 2026-12-02.** 이전 텍스트 챗봇 기준 문서는 git `da59ce0`에 있다.

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

후보 비교와 실측값은 [`docs/harness/stack-options.md`](docs/harness/stack-options.md). 컨테이너 구성·데이터 흐름의 상세 설계는 [`architecture.md`](docs/harness/architecture.md)에 있다.

---

## 1. 한눈에 보기

| 영역 | 선택 | 비고 |
|---|---|---|
| 실행 환경 | WSL2 Ubuntu-22.04 + Docker Compose | 개발 PC에서만. 클라우드 배포 없음 |
| GPU | RTX 4060 8GB + NVIDIA Container Toolkit 1.20.2 | 도커 안 GPU 계산 확인 |
| 음성 → 글(STT) | **Nemotron 3.5 ASR Streaming 0.6B** (GPU) | 0.32초 단위로 시작. 비교용 Whisper large-v3-turbo |
| 말소리·끼어들기 감지 | **Silero VAD** (CPU) | 0.3초 이상 말하면 끼어들기(출발값) |
| 말 끝 판단 | **Smart Turn v3.2** (CPU) | |
| 글 → 음성(TTS) | **Supertonic 3** (GPU, onnxruntime-gpu) | 문장 단위로 만들어 재생. 실측 중앙값 0.16초 |
| LLM | **`gpt-6-luna`** 하나 (생각 모드 없음) | 판단·답·검증·LightRAG 인덱싱. 다른 회사로 대체하지 않음 |
| 에이전트 | Front-End 판단 LLM + Back-End **LangGraph ReAct** | LangGraph는 툴이 필요할 때만 |
| 툴 연결 | MCP 서버 `tour-tools` (`mcp` 1.30.x) | 툴 9개 |
| 서버 | **FastAPI** + asyncio (Python 3.12, uv) | 음성 대화 흐름은 직접 작성 |
| 음성 연결 | **WebSocket** + PCM 16비트 | 올림 16kHz |
| 화면 | 웹앱 1장 (TypeScript + Vite) | 음성·글 입력. PC는 가운데 휴대폰 폭, 휴대폰은 꽉 차게 |
| Graph RAG / DB | LightRAG / PostgreSQL + pgvector | 01에서 구현. 임베딩 `text-embedding-3-small` |
| 리랭커 | 끔 | CPU에서 17초 이상 |
| 출력 검사 | OpenAI Moderation `omni-moderation-latest` | 문장 단위. 툴을 쓴 답은 검증 1회 추가 |
| 날씨 | 기상청 단기예보 | 공공데이터포털 활용 신청 필요 |
| 테스트 | pytest · Vitest · Playwright | 음성 모델·LLM은 가짜로 바꿔 테스트 |
| 접속 | PC 브라우저 `localhost` 먼저 | 휴대폰은 HTTPS 필요, 방법은 나중(추천 Tailscale) |

STT·TTS·LLM은 인터페이스 뒤에 두어 설정값으로 바꿔 끼운다(NFR-229).

---

## 2. 처리 흐름

```
내 음성 → Nemotron 전사 (글 입력은 여기를 건너뜀)
        → Front-End 판단 LLM
            ├─ 바로 답 ───────────→ 유해성 검사 → Supertonic
            └─ <tc_bos> → 필러 재생
                 → LangGraph 툴 호출 → 검증 1회 + 유해성 검사 → Supertonic
```

AI가 말하는 중에도 계속 듣는다. 사용자가 끼어들면 재생을 멈추고 진행 중인 LLM·툴·합성을 취소한다.

### 논문과 다른 점
| 논문 | 우리 |
|---|---|
| 모델 하나가 전사와 판단을 함께 출력 | Nemotron 전사 → LLM이 판단 |
| 필러를 Front-End 모델이 생성 | 미리 저장한 긴 안내 멘트 여러 개 |
| Back-End 답을 Front-End가 따라 말함 | 검증한 답을 TTS로 바로 보냄 |
| 스트리밍 TTS | 문장 단위 TTS |
| 검증 없음 | 툴을 쓴 답만 검증 1회 |

---

## 3. 데이터 — TourAPI & 현행화 (LLM Wiki)

### 3.1 원천
- 기본 URL: `https://apis.data.go.kr/B551011/KorService2`
- 주요 오퍼레이션: `areaBasedList2`(지역 목록), `locationBasedList2`(좌표 주변), `searchKeyword2`, `searchFestival2`(행사), `searchStay2`(숙박), `detailCommon2`/`detailIntro2`/`detailInfo2`/`detailImage2`(상세), **`areaBasedSyncList2`(변경분 동기화 → 현행화 핵심)** [미확인: 공식 명세서로 최종 확인]
- 콘텐츠 타입: 관광지·문화시설·행사/축제·여행코스·레포츠·숙박·쇼핑·음식점
- **트래픽 제약**: 개발계정 일일 호출 한도가 작음(관광공사 API 다수가 1,000건/일) [미확인: KorService2 한도] → 초기 전체 적재에 수일 소요 가능. 대응: **서울+제주를 개발계정으로 나눠 적재**(이어하기, 하루 호출 예산), 부족하면 운영계정 트래픽 증설 신청 (D-22, FR-48).
- 이미지·저작권: 공공누리 유형 표기 및 "한국관광공사" 출처 표기 필요.
- **확장 데이터 원천 (MVP 이후)**: 비짓제주 관광정보 API, 서울 실시간 도시데이터(혼잡도), 문화데이터광장(전시·공연), 한국관광공사 관광빅데이터(방문자 수). `ingest`에 원천별로 추가하고, 실시간성 데이터는 `tour-tools` 툴로 노출. 상세는 [`docs/analysis/01-data-sources.md`](docs/analysis/01-data-sources.md).

### 3.2 처리 흐름
```
TourAPI ─▶ raw/ (응답 JSON, 날짜별 스냅샷, 불변)
              │
              ├─▶ PostgreSQL 정형 테이블 tour_items (contentid, type, title, addr, 좌표, tel, 운영시간, 요금, modifiedtime …)
              │      └─ data_query 툴이 조회 (필터·정렬·집계·거리 계산)
              │
              └─▶ LLM Wiki (wiki/*.md)
                     ├─ 엔티티 페이지: 관광지 1건 = 1페이지 (템플릿 렌더링 — LLM 비용 0)
                     ├─ 허브 페이지: 지역 개요·테마·코스 (LLM이 작성·유지)
                     └─ frontmatter: contentid, source, 기준일(as_of), updated_at
                            │
                            ▼
                     LightRAG 인덱싱 (임베딩 → pgvector, 엔티티/관계 → 그래프 테이블)
```

### 3.3 현행화
1. 스케줄러가 `areaBasedSyncList2`로 **변경·삭제된 contentid**만 조회
2. 변경분 상세 재수집 → raw 저장 → 정형 테이블 upsert
3. 해당 엔티티 위키 페이지 재렌더 → LightRAG에서 **그 문서만 delete → insert**
4. 영향받는 허브 페이지만 LLM이 갱신
5. **lint**: 깨진 링크·오래된 페이지(기준일 경과)·모순 탐지 리포트
6. 위키 디렉터리는 별도 git으로 커밋 → 변경 이력 추적

---

## 4. 툴 (9개, 모두 읽기 전용)

| 툴 | 하는 일 | 질문 예 | 상태 |
|---|---|---|---|
| `rag_query` | 관광지 설명 | "성산일출봉은 어떤 곳이야?" | 구현됨 |
| `data_query` | 조건으로 찾기 | "서울에 있는 고궁 알려 줘" | 구현됨 |
| `get_datetime` | 날짜 계산 | "이번 주말이 며칠이야?" | 구현됨 |
| `tour_live` | 운영시간·요금 | "경복궁 오늘 몇 시까지 해?" | 새로 |
| `get_weather` | 날씨 | "내일 제주도 비 와?" | 새로 |
| `find_festival` | 축제·행사 | "이번 달 서울 축제 뭐 있어?" | 새로 |
| `find_nearby` | 주변 관광지·맛집 | "경복궁 근처 맛집 있어?" | 새로 |
| `plan_course` | 하루 일정 | "제주 하루 코스 짜 줘" | 새로 |
| `get_crowd` | 혼잡도 | "지금 광화문 붐벼?" | 새로, 마지막 |

관광 사실은 LLM 기억이 아니라 툴 결과로만 답한다.

---

## 5. RAG 상세

### 5.1 LightRAG + PostgreSQL
| 스토리지 | 설정 | 비고 |
|---|---|---|
| KV / 벡터 / 문서상태 | PostgreSQL 계열 스토리지 | `LIGHTRAG_KV_STORAGE`, `LIGHTRAG_VECTOR_STORAGE`, `LIGHTRAG_DOC_STATUS_STORAGE` |
| 그래프 | **`PGTableGraphStorage`** | 일반 PostgreSQL 테이블 — Apache AGE 불필요 → 공식 `pgvector/pgvector:pg18` 이미지로 충분 |
| 벡터 인덱스 | `POSTGRES_VECTOR_INDEX_TYPE=HNSW` | |
| 언어 | `SUMMARY_LANGUAGE=Korean` | [미확인: 한국어 엔티티 추출 품질 → PoC] |
| 인증 | `LIGHTRAG_API_KEY` | 내부망 전용 + 키 |

### 5.2 검색 (`rag_query`)
LightRAG에서 후보를 찾아 상위 5개를 출처·기준일과 함께 돌려준다. 리랭커는 끈 상태다(`RAG_RERANK_ENABLED=false`).

---

## 6. 비용

- `gpt-6-luna` 100만 토큰당 입력 $0.10 · 캐시 입력 $0.01 · 출력 $0.50
- 한 질문 약 $0.001 [추정]. 하루 300턴 상한까지 쓰면 약 $0.3 [추정]
- STT·TTS·감지 모델은 로컬이라 호출 비용 없음
- 고정 프롬프트는 앞에 두어 프롬프트 캐싱을 받는다

---

## 7. 라이선스

Nemotron OpenMDW 1.1 · Supertonic 3 모델 OpenRAIL-M(코드 MIT) · Smart Turn BSD-2 · Whisper turbo 변환판 MIT. 모델 파일은 레포에 넣지 않는다.

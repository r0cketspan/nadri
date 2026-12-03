# CLAUDE.md

한국관광공사 공공데이터 기반 **관광 안내 Voice AI Agent 파일럿** (모바일 웹에서 마이크로 묻고 음성으로 답, 2026-12-02 텍스트 챗봇에서 방향 전환).
기반 논문: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models" (arXiv:2609.19334, <https://arxiv.org/abs/2609.19334>) — 산출물마다 제목+링크를 표기한다.
기술 상세는 [`TECH_STACK.md`](TECH_STACK.md), 사전 분석·결정 이력은 [`docs/analysis/00-initial-analysis.md`](docs/analysis/00-initial-analysis.md).

## 작업 환경
- 모든 개발·실행은 **WSL2 Ubuntu-22.04** 안에서 한다. 레포 위치: `~/code/myAgent` (Windows `/mnt/*` 경로에 두지 않는다 — 느리고 권한·파일감시가 불안정).
- 호스트 OS는 **Windows 11**이다. Windows에는 개발 도구를 설치하지 않는다.
- 개발 도구(Python 3.12·uv, `backend/.venv`)는 **WSL2 Ubuntu**에 둔다. 코드 작성·단위/통합 테스트는 WSL에서 `uv run pytest`로 한다.
- 웹(`web/`) 개발 도구(Node LTS — `fnm`으로 설치, npm, Playwright 브라우저)도 **WSL2 Ubuntu**에 둔다. 웹 테스트는 WSL에서 Vitest·Playwright로 한다.
- 서비스(DB·LightRAG·API 등)는 전부 **Docker Compose**로 띄운다.
- 비밀값(API 키 등)은 `.env`에만 둔다. 커밋 금지.

## 개발 프로세스 — debugs-choi-harnes
이 레포는 하네스 플러그인 [`debugs-choi-harnes`](https://github.com/r0cketspan/debugs-choi-harnes)의 승인 게이트 파이프라인을 따른다.
- 요구사항(G1) → 기술스택(G2) → 아키텍처(G3) → 작업목록(G4) → 작업별 spec/test → 브랜치 구현 → dev 병합(G5) → E2E 설계
- **G4 승인 전에는 소스코드를 수정하지 않는다.** Phase 1~4 산출물은 `docs/harness/`에만 쓴다.
- 브랜치: 작업 브랜치 → `dev` → `prod`. **dev 병합은 G5 승인 후에만.** 작업은 항상 작업 브랜치에서 한다.
- 최종 릴리스는 `dev` → `prod` 병합 + `v1.0` 태그(사용자 승인 후). push는 사용자가 직접 한다.
- 게이트 통과는 사용자가 "승인"/"진행"이라고 말했을 때만. 침묵은 승인이 아니다.

### 진행 상태 파일 — `docs/harness/PROGRESS.md` (필수)
세션을 `/clear` 해도 이어서 작업할 수 있도록, 아래 시점마다 **반드시** 이 파일을 갱신한다:
게이트 승인 직후 / 작업 1개 구현·커밋 직후 / 세션을 마치기 직전.

```markdown
# PROGRESS
- 현재 단계: Phase 5 — 구현
- 게이트: G1 ✅ (YYYY-MM-DD) · G2 ✅ · G3 ✅ · G4 ✅ · G5 (작업별, 아래 표)
- 다음 할 일: 05-chat-session 구현 시작

| 작업id | spec/test | 브랜치 | 구현·테스트 | 커밋 | G5 병합 |
|---|---|---|---|---|---|
| 01-db-schema | ✅ | feat/01-db-schema | ✅ | abc1234 | ✅ |

## 결정 로그 (게이트에서 바뀐 것)
- YYYY-MM-DD G3: 리랭커 서빙 방식 B로 결정

## 막힌 것 / 사용자 확인 필요
- ...
```

새 세션을 시작하면 **가장 먼저 `PROGRESS.md`를 읽고** 현재 위치를 파악한 뒤 진행한다.

**세션 정리(`/clear`)는 게이트 단위로 한다.** 게이트(G1~G4, 작업별 G5)를 통과해 PROGRESS.md를 갱신·커밋하면 사용자에게 "지금 /clear 해도 된다"고 알린다. 게이트가 없는 Phase 4·6은 그 Phase가 끝났을 때 알린다 (Phase 4는 작업이 많으면 5개 안팎마다).

## 행동 원칙 (Karpathy-inspired guidelines)
> 출처: [forrestchang/andrej-karpathy-skills](https://github.com/forrestchang/andrej-karpathy-skills). 속도보다 신중함 쪽으로 기운 규칙이다. 사소한 작업은 판단껏.

### 1. 코딩 전에 생각한다
**가정하지 말고, 헷갈림을 숨기지 말고, 트레이드오프를 드러낸다.**
- 가정은 명시한다. 불확실하면 묻는다.
- 해석이 여러 개면 조용히 하나를 고르지 말고 제시한다.
- 더 단순한 방법이 있으면 말한다. 필요하면 반대 의견을 낸다.
- 불명확하면 멈추고, 무엇이 헷갈리는지 짚어서 묻는다.

### 2. 단순함 우선
**문제를 푸는 최소한의 코드. 추측성 코드는 없다.**
- 요청받지 않은 기능 금지.
- 한 번만 쓰는 코드에 추상화 금지.
- 요청받지 않은 "유연성"·"설정 가능성" 금지. (단, TECH_STACK.md에 명시된 확장 지점 — 예: `SttProvider` — 은 요구사항이다.)
- 일어날 수 없는 상황에 대한 에러 처리 금지.
- 200줄로 썼는데 50줄로 될 수 있으면 다시 쓴다.

"시니어 엔지니어가 보면 과하다고 할까?" → 그렇다면 단순화한다.

### 3. 수술적 변경
**필요한 곳만 건드린다. 내가 만든 흔적만 치운다.**
- 인접 코드·주석·포맷을 "개선"하지 않는다. 고장 나지 않은 것은 리팩터링하지 않는다.
- 내 스타일과 달라도 기존 스타일을 따른다.
- 무관한 죽은 코드를 발견하면 언급만 하고 지우지 않는다.
- 내 변경으로 안 쓰이게 된 import·변수·함수만 제거한다.

기준: 변경된 모든 줄이 사용자 요청으로 곧바로 추적되어야 한다.

### 4. 목표 주도 실행
**성공 기준을 정의하고, 검증될 때까지 반복한다.**
- "검증 추가" → "잘못된 입력 테스트를 쓰고 통과시킨다"
- "버그 수정" → "버그를 재현하는 테스트를 쓰고 통과시킨다"
- "X 리팩터링" → "전후로 테스트가 통과하는지 확인한다"

여러 단계 작업은 짧은 계획을 먼저 밝힌다:
```
1. [단계] → 검증: [확인 방법]
2. [단계] → 검증: [확인 방법]
```

## 주석 규칙 (필수)
다른 작업자가 코드를 처음 읽어도 흐름을 따라갈 수 있게 쓴다. 주석은 **한국어**.

1. **모든 함수·클래스 위에 설명 주석**(Python은 docstring, TypeScript는 JSDoc): 무엇을 하는지 한 줄 요약 → 인자 → 반환값 → (있으면) 예외·부수효과.
2. **함수 안에서는 처리 순서대로 단계 주석**(`# 1) ...`, `# 2) ...`)을 달아 흐름이 한눈에 보이게 한다.
3. 코드를 그대로 읽어주는 주석(`i += 1  # i를 1 증가`)은 쓰지 않는다. **왜/무엇을** 설명한다.
4. 기존 코드를 고칠 때는 바뀐 동작에 맞게 해당 주석도 같이 고친다.

```python
def search_tour_knowledge(query: str, top_k: int = 5) -> list[Chunk]:
    """
    관광 위키 지식에서 질문과 관련된 문단을 찾아 정확도 순으로 돌려준다.

    Args:
        query: 사용자 질문 원문
        top_k: 최종으로 돌려줄 문단 개수

    Returns:
        리랭커 점수가 높은 순으로 정렬된 Chunk 목록 (출처·기준일 포함)
    """
    # 1) 질문을 임베딩 벡터로 변환한다
    query_vec = embed(query)

    # 2) pgvector에서 후보를 넉넉히(30개) 가져온다 — 1차는 빠르게, 넓게
    candidates = vector_search(query_vec, limit=30)

    # 3) 리랭커로 질문-문단 쌍을 다시 채점해 상위 top_k만 남긴다
    return rerank(query, candidates)[:top_k]
```

```ts
/**
 * 녹음된 음성을 서버로 보내 텍스트로 변환한다.
 * @param audio - MediaRecorder가 만든 녹음 파일 (webm 또는 mp4)
 * @returns 변환된 텍스트 (입력창에 채워 사용자가 수정 후 전송)
 */
async function transcribe(audio: Blob): Promise<string> {
  // 1) multipart 폼으로 감싼다
  // 2) FastAPI /api/stt 로 전송한다
  // 3) 응답의 text 필드를 돌려준다
}
```

## 커밋
- 하네스 규칙: 기존 `git log` 스타일 학습 → 이력이 없으면 Conventional Commits(`feat|fix|refactor|test|docs|chore: 요약`).

## 명령어
모두 WSL2 Ubuntu, 레포 루트(`~/code/myAgent`) 기준. 작업이 늘면 이 절에 덧붙인다.

```bash
# 준비 (최초 1회): uv 설치 → .env 작성(키 이름은 .env.example, 내부 토큰·DB 비밀번호는 openssl rand -hex 32)
curl -LsSf https://astral.sh/uv/install.sh | sh
cp .env.example .env

# 단위테스트 (외부 서비스 불필요, 리랭커/onnxruntime 없이)
cd backend && uv sync --no-group reranker && uv run pytest -m "not integration" -q

# 빌드·기동 (호스트 포트는 voice의 127.0.0.1:8080뿐, 화면은 http://localhost:8080. ingest는 테이블 생성 스크립트 적용 후 종료 0)
# tools 이미지는 빌드 스테이지에서 리랭커를 ONNX int8로 변환한다(torch는 빌드에만, 수 분 걸림)
docker compose build
docker compose up -d
docker compose ps -a

# 화면 테스트 (Vitest, Playwright). 브라우저는 처음 한 번 npx playwright install chromium
cd web && npm ci && npm test && npm run e2e

# 적재·재인덱싱·측정 (R = docker compose run --rm ingest)
docker compose run --rm ingest nadri ingest count                                    # 서울·제주 × 8종 totalCount (TourAPI 16호출)
docker compose run --rm ingest nadri ingest bootstrap --area 서울 --type 12 --limit 30
docker compose run --rm ingest nadri ingest reindex [--contentid ID ...]              # TourAPI 없이 다시 렌더·바뀐 페이지만 인덱싱
docker compose run --rm ingest nadri lightrag sample --query "경복궁" --limit 20     # 한국어 엔티티·관계 표본

# MCP 툴 점검 (langchain-mcp-adapters로 3종 호출, --repeat N은 rag_query 지연 측정)
docker compose run --rm ingest nadri tools smoke [--question "…"] [--repeat 10]

# 음성 모델 점검 (GPU. 첫 실행은 모델을 내려받는다. 목소리를 바꾸려면 -e TTS_VOICE=M1)
docker compose build voice
docker compose run --rm voice nadri voice check

# 개발 덮어쓰기 (소스 마운트·tour-tools 핫리로드·127.0.0.1 포트: postgres 5432, lightrag 9621, tour-tools 8001)
docker compose -f compose.yaml -f compose.dev.yaml up -d

# 통합 테스트 (dev 덮어쓰기로 기동·적재 후, 비밀값은 레포 루트 .env에서 읽음)
cd backend && DB_HOST=127.0.0.1 LIGHTRAG_URL=http://127.0.0.1:9621 TOOLS_URL=http://127.0.0.1:8001/mcp uv run pytest -m integration -q
```

- `infra/postgres/init/01-init.sh`(롤·DB·비밀번호)는 **빈 `pg-data` 볼륨 첫 기동 때만** 실행된다. `.env` 비밀번호를 나중에 바꾸면 `ALTER ROLE`로 맞추거나 볼륨을 지우고 다시 만든다(`docker compose down -v` — 데이터 삭제).
- TourAPI 키는 공공데이터포털의 **Decoding** 키를 넣는다.

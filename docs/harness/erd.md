# ERD — `nadri` DB

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> **G3 승인 2026-12-03.** 이전 설계(18개 테이블)는 git `8b2e659`에 있다. 설계 근거는 `architecture.md` §8.
> 테이블·컬럼의 **한글 명칭은 이 ERD가 정본**이고 DDL `COMMENT`에 그대로 넣는다.
> `lightrag` DB는 LightRAG가 직접 관리하므로 그리지 않는다.

![nadri DB ERD](../images/erd.png)

원본: `docs/images/erd.svg` — 생성 스크립트 `docs/images/src/erd.py`

| 묶음 | 테이블 | 누가 쓰나 | 상태 |
|---|---|---|---|
| 통화 | `calls`, `turns` | voice | 예정 |
| 관광 데이터 | `tour_items`, `wiki_pages` | ingest가 쓰고 tour-tools는 읽기만 | 구현됨 |
| 수집 작업 | `ingest_runs`, `ingest_state` | ingest | 구현됨 |

`tour-tools`의 TourAPI 호출 수를 `ingest_state`에 함께 세려면 쓰기 권한이 필요하다. 지금 툴 서버 계정은 조회만 되므로, 이 한 테이블의 권한만 어떻게 열지는 해당 작업의 spec에서 정한다.

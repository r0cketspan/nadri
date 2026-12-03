# v10-tourapi-tools 테스트 설계

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>

## 1. 단위 테스트 (가짜 TourAPI와 DB)

| ID | 파일 | 확인할 것 | 기대 |
|---|---|---|---|
| U1 | `tests/core/test_tourapi.py` | 조회 3종 요청 | 정한 파라미터, 경도·위도가 안 바뀜 |
| U2 | 〃 | `before_call`이 실패 | 요청이 안 나감 |
| U3 | 〃 | 적재용 `on_call` | 지금과 같음 |
| U4 | `tests/tools/test_live_budget.py` | 함수가 NULL / DB 오류 | 둘 다 호출 안 함 |
| U5 | 〃 | 오류 22 뒤 다시 부름 / 다음 날 | 호출 0번 / 다시 호출 |
| U6 | `tests/tools/test_place.py` | DB에 같은 이름 | TourAPI 0번 |
| U7 | 〃 | `경복궁` 검색 9건 | 경복궁 하나 |
| U8 | 〃 | `성산 일출봉` ↔ `성산일출봉 [유네스코 …]` | 같은 장소 |
| U9 | 〃 | 같은 이름 2개 / 포함 결과 여러 개 / 0개 | 후보 목록 / 후보 목록 / 찾지 못함 |
| U10 | `tests/tools/test_tour_live.py` | 8종 응답 예시 | 칸이 맞게 들어감, 25는 거절 |
| U11 | 〃 | 빈 값, `<br>` | `null`, 줄바꿈으로 정리 |
| U12 | 〃 | 둘 중 하나 실패 / 둘 다 실패 | `partial: true` / 오류 |
| U13 | `tests/tools/test_find_festival.py` | 기간 앞·겹침·뒤, 잘못된 날짜 | 겹치는 것만 |
| U14 | 〃 | 새 행사와 1년짜리 행사 | 새 행사가 먼저 |
| U15 | 〃 | 32일, 끝이 시작보다 앞 | 거절, 호출 0번 |
| U16 | `tests/tools/test_find_nearby.py` | 기준 장소 포함 응답 | 자신은 빠짐, 거리순, 좌표 없음 |
| U17 | 〃 | 반경 0 / 6km, 이름 51자 | 거절, 호출 0번 |
| U18 | 세 파일 공통 | 오류 22, 23, 시간 초과 | 정한 글. 키와 주소가 없음 |
| U19 | 〃 | 로그(`build_app` 설정으로 실제 httpx 로그까지) | 장소 이름, 키, 주소 없음 |
| U20 | `tests/tools/test_auth.py` | 키 있음 / 없음 | 툴 6개 / 3개, 둘 다 켜짐 |
| U21 | `tests/agent/test_tools.py` | 새 툴이 없음 / 기존 툴이 없음 | 정상 / 오류 |
| U22 | `tests/agent/test_prompts.py` | 앞단 툴 목록 | 실제 있는 툴과 같음 |

## 2. 통합 테스트

| ID | 확인할 것 | 기대 |
|---|---|---|
| I1 | 스크립트 적용 → 되돌리기 → 다시 적용(**임시 DB**) | 오류 없음 |
| I2 | `nadri_tools`로 `ingest_state` 직접 읽기·쓰기 | 거부 |
| I3 | `nadri_tools`로 함수 실행 | `live`만 1 늘고 `ingest`는 그대로 |
| I4 | 한도 5로 동시에 10번 | 5번만 성공 |
| I5 | 적재 기록과 함수를 동시에 실행 | 두 수가 모두 맞음 |
| I6 | 실제 API: 경복궁 운영 시간, 서울 축제, 경복궁 근처 음식점 | 결과 있음, 각 8초 안 |
| I7 | `TOURAPI_DAILY_LIVE_BUDGET=0` | TourAPI 호출 0번 |

## 3. 사용자 확인

| ID | 할 일 | 볼 것 |
|---|---|---|
| H1 | 운영 시간·요금 2개 | 관광공사 사이트와 같음 |
| H2 | 서울·제주 축제 1개씩 | 날짜가 맞음 |
| H3 | "경복궁 근처 맛집", "성산일출봉 근처 관광지" | 실제로 가까움 |
| H4 | 이름이 같은 곳이 여럿인 장소 | 되물음 |

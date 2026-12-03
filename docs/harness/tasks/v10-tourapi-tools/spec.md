# v10-tourapi-tools 상세 설계 — 실시간 관광 툴 3개

> **기반 논문**: "A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models", arXiv:2609.19334 — <https://arxiv.org/abs/2609.19334>
> 작성 2026-12-03. 브랜치 `feat/voice-agent-v10-tourapi-tools`. 파일 경로는 따로 적지 않으면 `backend/src/nadri/` 아래다.

## 1. 만들 것
TourAPI를 그 자리에서 불러 답하는 툴 3개를 만든다. 하루 호출 한도를 넘지 않게 함께 센다(A9 해결).

| 툴 | 하는 일 |
|---|---|
| `tour_live` | 장소 하나의 운영 시간·쉬는 날·요금·전화 |
| `find_festival` | 지역과 기간의 축제·행사 |
| `find_nearby` | 말한 장소 주변의 관광지·음식점 등 |

## 2. 파일

| 파일 | 내용 |
|---|---|
| `tools/tour_live.py`, `tools/find_festival.py`, `tools/find_nearby.py` | 툴 3개 |
| `tools/place.py` | 장소 이름 → 장소 하나 찾기. 두 툴이 함께 쓰고 v12도 쓴다 |
| `tools/live_budget.py` | 호출 전에 한도 확인 |
| `tools/server.py` | 툴 등록 |
| `core/tourapi.py` | 조회 3종 추가, 호출 전 확인 |
| `backend/alembic/versions/0003_tourapi_live.py` | 호출 수를 세는 DB 함수 |
| `agent/tools.py`, `prompts/backend.md` | 툴 허용 목록, 고르는 규칙 |
| `core/config.py`, `compose.yaml` | 설정, `tour-tools`에 TourAPI 키 |

## 3. 확인된 사실 (2026-12-03 실제 호출 5번)

| 조회 | 결과 |
|---|---|
| `searchFestival2` | 지역은 `lDongRegnCd`. `eventStartDate`를 오늘로 주면 **이미 시작해 진행 중인 행사도** 나온다. 서울 26건. 기간은 `eventstartdate`, `eventenddate` |
| `locationBasedList2` | `mapX`=경도, `mapY`=위도, `radius`=미터. `arrange=E`는 거리순이고 `dist`(미터)가 온다. 경복궁 1km 음식점 92건 |
| `searchKeyword2` | 지역과 이름으로 찾는다. "경복궁" 9건, 첫 번째가 경복궁. 이름에 `[유네스코 …]`가 붙은 것도 있다 |

- 제주 축제에 `eventEndDate`를 함께 주니 0건이었다. 행사가 없는 것인지 조건 때문인지 **미확인**이라 이 값은 쓰지 않고 코드로 거른다.
- `detailIntro2`의 칸 이름은 종류마다 다르다. 관광지(12)만 확인했다. 나머지는 구현 첫 단계에서 종류마다 1번 불러 확인한다.

## 4. 하루 한도 (A9)

| 쓰는 곳 | 하루 최대 |
|---|---|
| 데이터 적재(지금 있는 것) | 800 |
| 실시간 툴 `TOURAPI_DAILY_LIVE_BUDGET` | 200 |

`tour-tools`의 DB 계정은 조회만 된다. 표 전체의 쓰기 권한 대신 **"오늘 실시간 호출 수 +1"만 하는 DB 함수**의 실행 권한만 준다.

```sql
CREATE FUNCTION tourapi_live_reserve(p_limit int) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE
  k text := 'tourapi_calls:' || to_char(now() AT TIME ZONE 'Asia/Seoul', 'YYYY-MM-DD');
  n int;
BEGIN
  INSERT INTO public.ingest_state(key, value) VALUES (k, '{"ingest":0,"live":0}'::jsonb)
    ON CONFLICT (key) DO NOTHING;
  UPDATE public.ingest_state
    SET value = jsonb_set(value, '{live}', to_jsonb(COALESCE((value->>'live')::int, 0) + 1))
    WHERE key = k AND COALESCE((value->>'live')::int, 0) < p_limit
    RETURNING (value->>'live')::int INTO n;
  RETURN n;   -- 한도를 넘으면 NULL
END $$;
REVOKE ALL ON FUNCTION tourapi_live_reserve(int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION tourapi_live_reserve(int) TO nadri_tools;
```

규칙:
1. TourAPI를 **부르기 전에** 1을 센다. 못 세면 부르지 않는다. DB 오류도 마찬가지다.
2. 실패한 호출도 센 채로 둔다. 다시 시도하지 않는다.
3. TourAPI가 "하루 한도 초과"(22)라고 하면 그날은 더 부르지 않는다. 이 표시는 메모리에만 둔다.
4. 적재가 세는 방법은 바꾸지 않는다. 같은 줄의 다른 칸(`ingest`)이라 섞이지 않는다.

되돌리기는 함수를 지운다. `TourApiClient`에는 요청 직전에 부르는 `before_call`을 더하고, 적재가 쓰는 `on_call`은 그대로 둔다.

## 5. 장소 찾기 (`tools/place.py`)

```python
async def find_place(name: str, area: Literal["서울", "제주"], deps: ToolDeps) -> PlaceMatch: ...
```

1. 이름에서 공백과 `[...]`, `(...)`를 뺀 뒤 비교한다.
2. 저장된 DB에서 같은 이름을 찾는다. 있으면 TourAPI를 부르지 않는다.
3. 없으면 `searchKeyword2`를 1번 부른다(20건).
4. 똑같은 이름이 하나면 그것을 쓴다. 똑같은 이름이 없고 그 이름을 포함한 결과가 하나뿐이면 그것을 쓴다.
5. 여러 개면 이름과 주소를 최대 5개 돌려준다. AI가 사용자에게 되묻는다.
6. 없으면 "찾지 못함".

**비슷한 다른 장소를 짐작해서 고르지 않는다.** 잘못 들은 이름이면 되묻는 것이 낫다.
이름은 1~50자. 서울·제주 밖은 받지 않는다.

## 6. 툴

### `tour_live(name, area)`
- 장소를 찾은 뒤 `detailIntro2`와 `detailInfo2`를 동시에 부른다. TourAPI 호출은 최대 3번이다.
- 결과: 이름, 종류, 주소, 운영 시간, 쉬는 날, 요금, 전화, 주차, 출처, 기준일.
- 요금은 적재와 같은 방법으로 `detailInfo2`의 입장료·이용요금을 먼저 찾고, 없으면 `detailIntro2`의 요금 칸을 쓴다.
- 값이 없으면 `null`이다. 지어내거나 저장된 옛 값으로 채우지 않는다.
- 여행코스(25)는 지원하지 않는다.

확인할 칸 이름 [미확인, 12만 확인]:

| 종류 | 운영 시간 | 쉬는 날 | 요금 | 전화 |
|---|---|---|---|---|
| 12 관광지 | usetime | restdate | — | infocenter |
| 14 문화시설 | usetimeculture | restdateculture | usefee | infocenterculture |
| 15 축제 | playtime | — | usetimefestival | sponsor1tel |
| 28 레포츠 | usetimeleports | restdateleports | usefeeleports | infocenterleports |
| 32 숙박 | checkintime, checkouttime | — | — | infocenterlodging |
| 38 쇼핑 | opentime | restdateshopping | — | infocentershopping |
| 39 음식점 | opentimefood | restdatefood | — | infocenterfood |

### `find_festival(area, start_date=오늘, end_date=시작일+30일, limit=5)`
- 호출 1번, 100건. 기간은 최대 31일. 지난 날짜도 시작일로 쓸 수 있다.
- 기간이 겹치는 행사만 남긴다. 날짜를 읽을 수 없는 것은 뺀다.
- **그 기간에 새로 시작하는 행사를 먼저**, 그다음 이미 진행 중인 행사를 끝나는 날이 가까운 순으로 낸다. 1년 내내 하는 행사가 앞을 채우는 것을 막는다.
- 100건보다 많으면 `truncated: true`.

### `find_nearby(name, area, content_type=없음, radius_km=1, limit=5)`
- 기준 장소를 찾고, 좌표로 `locationBasedList2`를 1번 부른다(20건). 호출은 최대 2번이다.
- 반경 0.1~5km. 종류는 기존 8종 중 하나.
- 기준 장소 자신은 뺀다. 거리순으로 낸다.
- 사용자 위치와 좌표는 입력으로 받지 않는다. 좌표는 결과에도 넣지 않는다.

### 함께 쓰는 규칙
- `limit`은 1~10. 더 크면 10으로 낮춘다. 잘못된 입력은 호출 수를 쓰기 전에 거절한다.
- 글은 `clean_text`로 정리하고 이미지와 주소(URL)는 넣지 않는다.
- 항목마다 `source`는 "한국관광공사 TourAPI 실시간", `as_of`는 조회한 날(한국 시각).
- 한 번 호출의 제한 시간은 3초. 최대 두 단계(장소 찾기 → 동시 조회)라 툴 제한 8초 안에 끝난다.
- 로그에는 툴 이름, 결과, 걸린 시간, 개수만 남긴다. 인자와 키는 남기지 않는다.
- **httpx 로그를 끈다.** 지금 `tour-tools`는 요청 주소를 로그에 남기고(2026-12-03 확인), TourAPI 키는 주소에 들어간다. 그대로 두면 키가 로그에 찍힌다. `build_app`에서 `httpx`와 `httpcore` 로그를 WARNING으로 올린다. v11~v13도 이 규칙을 쓴다.

| 상황 | 툴 오류 글 |
|---|---|
| 한도 초과, 22 | 오늘 실시간 조회 횟수를 모두 썼습니다 |
| 초당 한도 23 | 관광공사 서버가 잠시 요청을 받지 않습니다 |
| 그 밖의 실패 | 실시간 정보를 조회할 수 없습니다 |

빈 결과는 오류가 아니다. `tour_live`에서 조회 둘 중 하나만 실패하면 받은 것만 주고 `partial: true`를 붙인다.

## 7. 등록과 선택
- 순서: `rag_query`, `data_query`, `get_datetime`, `tour_live`, `find_festival`, `find_nearby`.
- `tour-tools`에 `TOURAPI_SERVICE_KEY`가 없으면 새 3개만 빼고 켠다. 경고 로그를 남긴다.
- `agent/tools.py`는 앞의 3개가 없으면 오류, 새 3개는 없어도 된다. 앞단 프롬프트의 툴 목록은 실제로 있는 툴로 만든다.
- 고르는 규칙: 장소 설명은 `rag_query`, 지금의 운영 시간·요금은 `tour_live`, 축제는 `find_festival`, "근처"는 `find_nearby`. "이번 주말" 같은 말은 먼저 `get_datetime`.
- 실시간 툴이 실패하면 저장된 자료(`rag_query`)로 답하되 **기준일을 함께 말한다.**

## 8. 하지 않는 것
결과 저장과 캐시, 사용자 위치, 2페이지 이상 조회, 시군구로 거르기.

## 9. 구현 결과 (구현 때 채움)
- 종류별 칸 이름: / 제주 축제 조건: / 호출 1번 시간:

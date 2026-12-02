"""
nadri DB ERD(docs/images/erd.svg)를 그린다.

테이블·컬럼의 한글 명칭은 DDL COMMENT의 정본이다 (architecture.md §8).
사용법: python3 docs/images/src/erd.py docs/images/erd.svg
PNG 변환: rsvg-convert -z 1.5 erd.svg -o erd.png (Noto Sans CJK 글꼴 필요)
"""
import sys
from xml.sax.saxutils import escape

W_BOX, ROW, HEAD = 540, 32, 58
COLS = [40, 690, 1340]
TOP = 150
GAP = 50

GROUPS = {
    "call": ("#7c3aed", "통화"),
    "tour": ("#059669", "관광 데이터"),
    "ingest": ("#64748b", "수집 작업"),
}

# 테이블 → (그룹, 한글 명칭, [(키, 컬럼, 타입, 한글 명칭)])
T = {
    "calls": ("call", "통화", [
        ("PK", "id", "uuid", "통화 ID"), ("", "started_at", "timestamptz", "시작 일시"),
        ("", "ended_at", "timestamptz", "종료 일시"), ("", "end_reason", "text", "종료 이유")]),
    "turns": ("call", "턴", [
        ("PK", "id", "bigint", "턴 ID"), ("FK", "call_id", "uuid", "통화 ID"), ("", "turn_no", "int", "턴 순서"),
        ("", "input_type", "text", "입력 방식 (음성·글)"), ("", "transcript", "text", "전사문"), ("", "answer", "text", "답변"),
        ("", "decision", "text", "판단 (바로·툴)"), ("", "tool_records", "jsonb", "툴 기록"),
        ("", "verification", "jsonb", "검증 결과"), ("", "timings", "jsonb", "구간별 시각"),
        ("", "input_tokens", "int", "입력 토큰"), ("", "output_tokens", "int", "출력 토큰"),
        ("", "interrupted", "boolean", "끼어들기 여부"), ("", "error", "text", "오류 메시지"),
        ("", "created_at", "timestamptz", "생성 일시")]),
    "ingest_runs": ("ingest", "수집 실행 이력", [
        ("PK", "id", "bigint", "실행 ID"), ("", "kind", "text", "실행 종류"), ("", "started_at", "timestamptz", "시작 일시"),
        ("", "finished_at", "timestamptz", "종료 일시"), ("", "status", "text", "결과"), ("", "stats", "jsonb", "처리 통계"),
        ("", "lint", "jsonb", "점검 결과"), ("", "error", "text", "오류 메시지")]),
    "ingest_state": ("ingest", "수집 상태", [
        ("PK", "key", "text", "상태 키"), ("", "value", "jsonb", "상태 값")]),
    "tour_items": ("tour", "관광 정보", [
        ("PK", "contentid", "text", "관광지 ID"), ("", "content_type_id", "int", "관광 유형"), ("", "area", "text", "지역"),
        ("", "sigungu_code", "text", "시군구 코드"), ("", "title", "text", "명칭"), ("", "addr", "text", "주소"),
        ("", "lat · lng", "float8", "위도 · 경도"), ("", "tel", "text", "전화번호"), ("", "usetime", "text", "이용시간"),
        ("", "fee", "text", "이용요금"), ("", "restdate", "text", "휴무일"), ("", "event_start", "date", "행사 시작일"),
        ("", "event_end", "date", "행사 종료일"), ("", "extra", "jsonb", "유형별 상세"),
        ("", "modifiedtime", "timestamptz", "원천 수정 일시"), ("", "detail_synced_at", "timestamptz", "상세 수집 일시"),
        ("", "as_of", "date", "기준일"), ("", "deleted_at", "timestamptz", "삭제 일시"), ("", "updated_at", "timestamptz", "수정 일시")]),
    "wiki_pages": ("tour", "위키 페이지", [
        ("PK", "path", "text", "페이지 경로"), ("", "kind", "text", "페이지 종류"), ("FK", "contentid", "text", "관광지 ID"),
        ("", "title", "text", "제목"), ("", "area", "text", "지역"), ("", "sigungu_code", "text", "시군구 코드"),
        ("", "as_of", "date", "기준일"), ("", "content_hash", "text", "내용 해시"), ("", "lightrag_doc_id", "text", "RAG 문서 ID"),
        ("", "indexed_at", "timestamptz", "인덱싱 일시")]),
}

LAYOUT = [["calls", "turns"], ["tour_items", "wiki_pages"], ["ingest_runs", "ingest_state"]]

# 1) 테이블 위치를 열 단위로 위에서부터 쌓는다
pos = {}
for ci, names in enumerate(LAYOUT):
    y = TOP
    for n in names:
        pos[n] = (COLS[ci], y)
        y += HEAD + ROW * len(T[n][2]) + GAP


def row_y(table, col):
    """테이블의 특정 컬럼 행 중앙 y."""
    x, y = pos[table]
    for i, r in enumerate(T[table][2]):
        if r[1] == col:
            return y + HEAD + ROW * i + ROW / 2
    raise KeyError(col)


def bottom(table):
    """테이블 박스 아래 끝 y."""
    return pos[table][1] + HEAD + ROW * len(T[table][2])


BODY_H = max(bottom(c[-1]) for c in LAYOUT)
H = BODY_H + 210
WIDTH = COLS[-1] + W_BOX + 90
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{H}" viewBox="0 0 {WIDTH} {H}">']
out.append("""<defs>
<style>
text { font-family: 'Noto Sans CJK KR','Noto Sans KR','Malgun Gothic',sans-serif; }
.mono { font-family: 'Noto Sans Mono CJK KR','DejaVu Sans Mono',monospace; }
.tk { font-size: 22px; font-weight: 800; fill: #fff; }
.te { font-size: 18px; font-weight: 700; fill: #ffffffeb; }
.ck { font-size: 15.5px; fill: #0f172a; }
.cn { font-size: 15.5px; fill: #475569; }
.ct { font-size: 12.5px; fill: #94a3b8; }
.kb { font-size: 11px; font-weight: 700; }
.rl { font-size: 15px; font-weight: 800; fill: #334155; }
.lg { font-size: 16px; fill: #334155; }
.nt { font-size: 15px; fill: #475569; }
</style></defs>""")
out.append(f'<rect width="{WIDTH}" height="{H}" fill="#f8fafc"/>')
out.append('<text x="40" y="62" style="font-size:34px;font-weight:800;fill:#0f172a">Nadri DB 구조 (ERD)</text>')
out.append('<text x="40" y="100" style="font-size:17px;fill:#475569">PostgreSQL 1대 안의 <tspan style="font-weight:700">nadri</tspan> DB — 테이블 6개. '
           'RAG용 벡터·그래프는 같은 PostgreSQL의 별도 DB <tspan style="font-weight:700">lightrag</tspan>에 있고 LightRAG가 직접 관리 (그림에 없음)</text>')

# 2) 관계선 — 테이블 박스보다 먼저 그려 박스 뒤로 깔리게 한다
lines = []


def rel(path, p_lab, c_lab, dashed=False, color="#64748b", hops=()):
    """
    꺾은선 관계를 그린다.

    Args:
        path: [(x, y), ...] 부모 → 자식 꼭짓점
        p_lab, c_lab: 양 끝 개수 라벨 (1, N, 0..1)
        dashed: FK 없는 논리 관계면 True
        hops: 다른 선과 교차하는 수평 구간의 x 좌표들 — 반원으로 넘어간다
    """
    # 1) 수평 구간에 교차점이 있으면 반원(hop)을 끼워 넣은 경로 문자열을 만든다
    d = f"M{path[0][0]:.0f} {path[0][1]:.0f}"
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        if y0 == y1:
            step = 1 if x1 > x0 else -1
            for hx in sorted((h for h in hops if min(x0, x1) < h < max(x0, x1)), reverse=step < 0):
                d += f" H{hx - 8 * step:.0f} A8 8 0 0 {1 if step > 0 else 0} {hx + 8 * step:.0f} {y0:.0f}"
        d += f" L{x1:.0f} {y1:.0f}"
    dash = ' stroke-dasharray="8 6"' if dashed else ""
    lines.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.2"{dash}/>')
    # 2) 양 끝에 점과 개수 라벨
    for (x, y), (nx, _), lab in ((path[0], path[1], p_lab), (path[-1], path[-2], c_lab)):
        dx = 7 if nx > x else -7 - 8.5 * len(lab)
        lines.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')
        lines.append(f'<text x="{x + dx}" y="{y - 8}" class="rl">{escape(lab)}</text>')


L = lambda t: pos[t][0]
R = lambda t: pos[t][0] + W_BOX
# 통화 → 턴, 관광지 → 위키 페이지 (오른쪽 통로)
for parent, pk, child, fk in (("calls", "id", "turns", "call_id"), ("tour_items", "contentid", "wiki_pages", "contentid")):
    gx = R(parent) + 44
    rel([(R(parent), row_y(parent, pk)), (gx, row_y(parent, pk)), (gx, row_y(child, fk)), (R(child), row_y(child, fk))], "1", "N")
out += lines

# 3) 테이블 박스: 머리글은 영문 테이블명 + 한글 명칭(COMMENT), 행은 컬럼명 → 한글 명칭 → 타입
KEY_COLOR = {"PK": "#b45309", "FK": "#1d4ed8", "PK FK": "#b45309"}
for n, (g, kname, rows) in T.items():
    x, y = pos[n]
    color = GROUPS[g][0]
    h = HEAD + ROW * len(rows)
    out.append(f'<g><rect x="{x}" y="{y}" width="{W_BOX}" height="{h}" rx="10" fill="#fff" stroke="{color}" stroke-width="1.5"/></g>')
    out.append(f'<path d="M{x} {y + HEAD} V{y + 10} Q{x} {y} {x + 10} {y} H{x + W_BOX - 10} Q{x + W_BOX} {y} {x + W_BOX} {y + 10} V{y + HEAD} Z" fill="{color}"/>')
    out.append(f'<text x="{x + 18}" y="{y + 37}" class="tk mono">{n}</text>')
    out.append(f'<text x="{x + W_BOX - 18}" y="{y + 37}" class="te" text-anchor="end">{escape(kname)}</text>')
    for i, (k, c, ty, ko) in enumerate(rows):
        ry_ = y + HEAD + ROW * i
        if i % 2:
            out.append(f'<rect x="{x + 1.5}" y="{ry_}" width="{W_BOX - 3}" height="{ROW}" fill="#f1f5f9"/>')
        cy = ry_ + ROW / 2 + 5.5
        if k:
            bc = KEY_COLOR[k]
            bw = 48 if k == "PK FK" else 28
            out.append(f'<rect x="{x + 12}" y="{ry_ + 7}" width="{bw}" height="18" rx="4" fill="{bc}1a" stroke="{bc}" stroke-width="1"/>')
            out.append(f'<text x="{x + 12 + bw / 2}" y="{ry_ + 20.5}" class="kb" fill="{bc}" text-anchor="middle">{k}</text>')
        out.append(f'<text x="{x + 70}" y="{cy}" class="ck mono">{escape(c)}</text>')
        out.append(f'<text x="{x + 270}" y="{cy}" class="cn">{escape(ko)}</text>')
        out.append(f'<text x="{x + W_BOX - 14}" y="{cy}" class="ct mono" text-anchor="end">{escape(ty)}</text>')

# 4) 범례·주석
ly = BODY_H + 80
out.append(f'<line x1="40" y1="{ly - 22}" x2="{WIDTH - 40}" y2="{ly - 22}" stroke="#cbd5e1"/>')
lx = 40
for g, (c, name) in GROUPS.items():
    out.append(f'<rect x="{lx}" y="{ly}" width="20" height="20" rx="4" fill="{c}"/><text x="{lx + 28}" y="{ly + 16}" class="lg">{name}</text>')
    lx += 165
for k, txt in (("PK", "기본키 (행을 구분하는 값)"), ("FK", "외래키 (다른 테이블을 가리킴)")):
    bc = KEY_COLOR[k]
    out.append(f'<rect x="{lx}" y="{ly + 1}" width="28" height="18" rx="4" fill="{bc}1a" stroke="{bc}"/><text x="{lx + 14}" y="{ly + 14.5}" class="kb" fill="{bc}" text-anchor="middle">{k}</text>'
               f'<text x="{lx + 36}" y="{ly + 16}" class="lg">{txt}</text>')
    lx += 60 + 15 * len(txt)
ly2 = ly + 42
out.append(f'<line x1="40" y1="{ly2 + 10}" x2="100" y2="{ly2 + 10}" stroke="#64748b" stroke-width="2.2"/>'
           f'<text x="112" y="{ly2 + 16}" class="lg">관계선 — 끝의 1·N은 개수 (예: 통화 1개 ─ 턴 N개)</text>')
for i, note in enumerate(("· calls · turns는 새로 만들 테이블, 나머지 4개는 구현됨      · 통화 기록은 90일 뒤 삭제      · 음성 원본은 저장하지 않음",)):
    out.append(f'<text x="40" y="{ly2 + 58 + 28 * i}" class="nt">{escape(note)}</text>')
out.append("</svg>")
open(sys.argv[1], "w").write("\n".join(out))

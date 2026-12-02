"""
Nadri Voice AI Agent 구성도(docs/images/architecture.svg)를 그린다 — architecture.md §1~4.

아이콘은 같은 폴더의 icons.json에서 읽는다(lu: Lucide ISC, si: Simple Icons CC0, lh: LobeHub MIT, img: 각 프로젝트 공식 로고).
사용법: python3 docs/images/src/arch.py docs/images/architecture.svg
PNG 변환: rsvg-convert -z 2 architecture.svg -o architecture.png (Noto Sans CJK 글꼴 필요)
"""
import json
import os
import sys

ICON = json.load(open(os.path.join(os.path.dirname(__file__), "icons.json"), encoding="utf-8"))
W, H = 1940, 1290
BLUE, PURPLE, GREEN, RED, GRAY, AMBER = "#2563eb", "#7c3aed", "#059669", "#dc2626", "#64748b", "#d97706"
out = []


def text(x, y, s, size=16, color="#0f172a", weight=400, anchor="start"):
    """글자 한 줄을 그린다."""
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>')


def icon(name, x, y, size, color):
    """아이콘을 (x, y)에 size 크기로 그린다."""
    paint = f'fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"' if name.startswith("lu:") else f'fill="{color}"'
    out.append(f'<g transform="translate({x} {y}) scale({size / 24})" {paint}>{ICON[name]}</g>')


def area(x, y, w, h, color, label, ic, sub=""):
    """묶음 영역과 아이콘·이름·설명을 그린다."""
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20" fill="{color}" fill-opacity="0.05" stroke="{color}" stroke-opacity="0.45" stroke-width="1.6"/>')
    icon(ic, x + 18, y + 12, 24, color)
    out.append(f'<text x="{x + 52}" y="{y + 32}" font-size="20" font-weight="700" fill="{color}">{label}<tspan dx="12" font-size="15" font-weight="400" fill="#64748b">{sub}</tspan></text>')


def card(x, y, title, model, ic, color, w=250, h=100, sub=""):
    """아이콘, 역할 이름, 모델 이름이 있는 카드를 그린다."""
    out.append(f'<rect x="{x + 2}" y="{y + 4}" width="{w}" height="{h}" rx="14" fill="#0f172a" fill-opacity="0.06"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#fff" stroke="{color}" stroke-opacity="0.55" stroke-width="1.5"/>')
    out.append(f'<rect x="{x + 13}" y="{y + h / 2 - 25}" width="50" height="50" rx="13" fill="{color}" fill-opacity="0.11"/>')
    icon(ic, x + 24, y + h / 2 - 14, 28, color)
    top = y + h / 2 + (-16 if sub else -5)
    text(x + 75, top, title, 18, weight=700)
    text(x + 75, top + 23, model, 15, color, 700)
    if sub:
        text(x + 75, top + 45, sub, 13.5, GRAY)


def arrow(d, color=BLUE, dash=False, both=False):
    """경로 d를 따라 화살표를 그린다."""
    extra = (' stroke-dasharray="7 5"' if dash else "") + (f' marker-start="url(#m{color[1:]})"' if both else "")
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round"{extra} marker-end="url(#m{color[1:]})"/>')


# 1) 바탕
out.append(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Noto Sans CJK KR, sans-serif"><defs>'
           '<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="#e2e8f0"/></pattern>')
for c in (BLUE, PURPLE, GREEN, RED, GRAY, AMBER):
    out.append(f'<marker id="m{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>')
out.append(f'</defs><rect width="{W}" height="{H}" fill="#fff"/><rect width="{W}" height="{H}" fill="url(#dots)"/>')
text(40, 58, "Nadri", 42, weight=800)
text(175, 56, "Voice AI Agent 아키텍처 구성도", 26, "#334155", 600)
text(40, 92, "기반 논문: “A Frontend-Backend Architecture for Tool Calls in Full-Duplex Speech Models” (arXiv:2609.19334)", 16, GRAY)

# 2) 영역
area(310, 115, 1165, 860, "#334155", "음성 서버 (voice)", "si:fastapi", "FastAPI · WebSocket")
area(325, 165, 1135, 365, BLUE, "Front-End", "lu:audio-waveform", "전이중 음성 처리")
area(325, 660, 1135, 300, PURPLE, "Back-End", "lh:langgraph", "LangGraph로 Tool 선택 · 실행 · 반복")
area(310, 1000, 1165, 255, GREEN, "Tool · 데이터", "si:docker")

# 3) 연결선
arrow("M270 260 H340")
for x in (590, 875, 1160):
    arrow(f"M{x} 255 H{x + 35}")
arrow("M155 205 V159 H1035 V205")
arrow("M590 285 H607 V330 H960 V310")
arrow("M465 310 V380", RED)
arrow("M1035 310 V380", PURPLE)
arrow("M1320 310 V380")
arrow("M1035 480 V508")
arrow("M1320 480 V508 H155 V480")
arrow("M910 285 H892 V560", AMBER, both=True)
arrow("M800 640 V740", AMBER, both=True)
arrow("M1160 285 H1177 V690 H865 V740", PURPLE)
arrow("M340 790 H270", PURPLE)
arrow("M740 770 H590", PURPLE)
arrow("M590 810 H740", PURPLE)
arrow("M990 790 H1195", PURPLE)
arrow("M1320 840 V885 H865 V840", RED)
arrow("M1400 740 V480", PURPLE)
arrow("M560 840 V1045 H750 V1070", GREEN)
arrow("M1320 975 V1070", GREEN)
arrow("M875 1120 H910", GREEN)
arrow("M1160 1120 H1195", GREEN)
arrow("M750 1170 V1185 H1260 V1170", GREEN)
arrow("M440 1170 V1202 H1035 V1170", GREEN)
arrow("M400 1170 V1219 H1340 V1170", GREEN)
arrow("M1475 255 H1530", GRAY, True)
arrow("M1035 1070 V1040 H1505 V285 H1530", GRAY, True)
arrow("M700 1170 V1236 H1710 V1170", GRAY, True)
out.append(f'<path d="M360 1170 V1236 H700" fill="none" stroke="{GRAY}" stroke-width="2.2" stroke-dasharray="7 5"/>')

# 4) Client
card(40, 205, "웹 브라우저", "TypeScript · Vite", "lu:mic", "#0f172a", 230, 105, "마이크 음성 · 글 입력")
card(40, 380, "음성 재생", "AudioContext", "lu:volume-2", "#0f172a", 230, 100, "음성 + 대화 글 표시")

# 5) Front-End
out.append(f'<rect x="342" y="209" width="250" height="105" rx="14" fill="#0f172a" fill-opacity="0.06"/>')
out.append(f'<rect x="340" y="205" width="250" height="105" rx="14" fill="#fff" stroke="{BLUE}" stroke-opacity="0.55" stroke-width="1.5"/>')
for y, ic, role, model in [(211, "lu:audio-lines", "말소리 감지", "Silero VAD"), (259, "img:pipecat", "말 끝 판단", "Smart Turn v3.2")]:
    out.append(f'<rect x="348" y="{y}" width="234" height="45" rx="9" fill="{BLUE}" fill-opacity="0.08"/>')
    icon(ic, 355, y + 11, 23, BLUE)
    text(387, y + 28, role, 15, weight=700)
    text(576, y + 28, model, 14, BLUE, 700, "end")
card(625, 205, "실시간 STT", "Nemotron 3.5 ASR", "si:nvidia", "#5a9100", h=105, sub="0.6B · GPU · 0.32초 단위")
card(910, 205, "판단 LLM", "gpt-6-luna", "si:openai", "#0f172a", h=105, sub="바로 답변 / Tool 필요 판단")
card(1195, 205, "출력 안전 검사", "omni-moderation", "si:openai", RED, h=105, sub="바로 답변할 때")
card(340, 380, "끼어들기 제어 (Barge-in)", "사용자 발화 0.3초 이상이면 중단", "lu:hand", RED, 535, sub="음성 재생 · LLM · Tool 호출을 모두 취소")
card(910, 380, "안내 멘트 (Filler)", "Supertonic 3", "lu:message-square-text", PURPLE, sub="미리 저장한 긴 멘트 여러 개")
card(1195, 380, "TTS 음성 합성", "Supertonic 3", "lu:volume-2", BLUE, sub="GPU · 문장 단위")

# 6) Context Memory
card(340, 560, "Context Memory", "Front-End · Back-End 공유", "lu:history", AMBER, 805, 80)
text(700, 594, "통화 단위 저장 · 최근 10턴", 15, "#334155", 600)
text(700, 618, "중간에 끊긴 답변도 기억", 14, GRAY)

# 7) Back-End
card(340, 740, "Tool Calling", "LangGraph ToolNode", "lh:langgraph", PURPLE, sub="Agent가 고른 Tool 실행")
card(740, 740, "ReAct Agent", "gpt-6-luna", "si:openai", PURPLE, sub="Tool 선택 → 결과 판단")
card(1195, 740, "답변 검증", "gpt-6-luna", "si:openai", RED, sub="+ 안전 검사 · 코드 검사")
icon("lu:repeat", 651, 778, 25, PURPLE)
text(665, 757, "Agentic Loop", 15, PURPLE, 700, "middle")
text(590, 927, "정보가 더 필요하면 Agent가 다른 Tool을 다시 호출 (최대 5회)", 16, PURPLE, 700)

# 8) Tools & Data
card(340, 1070, "데이터 수집 · 적재", "ingest", "lu:git-branch", GREEN)
card(625, 1070, "Tool 서버", "tour-tools (MCP)", "si:modelcontextprotocol", "#0f172a", sub="Tool 9개 · 읽기 전용")
card(910, 1070, "Graph RAG", "LightRAG", "img:lightrag", GREEN, sub="관광 지식 검색")
card(1195, 1070, "데이터베이스", "PostgreSQL · pgvector", "si:postgresql", "#4169e1", sub="관광 데이터 · 통화 기록")
# 9) External
card(1530, 205, "OpenAI API", "gpt-6-luna", "si:openai", "#0f172a", 360, 105, "omni-moderation · text-embedding-3-small")
card(1530, 380, "로컬 GPU", "NVIDIA RTX 4060 8GB", "si:nvidia", "#5a9100", 360, 100, "STT와 TTS 모델 실행")
card(1530, 1070, "공공데이터 API", "TourAPI 4.0 · 기상청 단기예보", "lu:cloud-sun", GRAY, 360, 100, "서울 도시데이터 · 관광지 집중률 예측")

# 10) 선 이름과 범례
for x, y, s, c in [(1045, 350, "Tool 필요 &lt;tc_bos&gt;", PURPLE), (1330, 350, "통과", BLUE), (700, 153, "글 입력은 STT를 건너뜀", BLUE), (625, 352, "말이 끝나면 판단 시작", BLUE), (1060, 927, "Tool을 안 쓴 답은 안전 검사만", RED), (475, 350, "끼어들기", RED),
                   (1190, 625, "Back-End에 위임", PURPLE), (1055, 780, "답변 초안", PURPLE), (945, 877, "실패 시 1회 재작성, 또 실패하면 안내", RED),
                   (570, 995, "MCP로 연결", GREEN), (276, 780, "호출", PURPLE), (1410, 600, "통과", PURPLE), (1330, 992, "통화 기록", GREEN)]:
    text(x, y, s, 14, c, 700)
for i, (c, s) in enumerate([(BLUE, "음성 흐름"), (PURPLE, "에이전트 흐름"), (AMBER, "대화 기억"), (RED, "중단 · 재작성"), (GREEN, "데이터"), (GRAY, "외부 API 호출")]):
    y = 620 + i * 32
    dash = ' stroke-dasharray="7 5"' if c == GRAY else ""
    out.append(f'<path d="M1545 {y} H1595" stroke="{c}" stroke-width="3"{dash}/>')
    text(1610, y + 6, s, 16, "#334155")
# 11) Tool 목록 표 (이름·하는 일)
TOOLS = [("rag_query", "관광지 설명 · 추천 검색"), ("data_query", "조건에 맞는 장소 조회"), ("get_datetime", "현재 날짜 · 시각 확인"),
         ("tour_live", "운영 시간 · 요금 조회"), ("find_festival", "축제 · 행사 찾기"), ("find_nearby", "주변 장소 찾기"),
         ("get_weather", "날씨 예보 조회"), ("plan_course", "여행 코스 제안"), ("get_crowd", "혼잡도 조회")]
out.append(f'<rect x="40" y="545" width="230" height="560" rx="18" fill="#fff" stroke="{PURPLE}" stroke-opacity="0.55" stroke-width="1.6"/>')
icon("lu:wrench", 56, 560, 22, PURPLE)
text(88, 578, "Tool 목록", 19, PURPLE, 700)
text(56, 604, "LangGraph Agent가 골라서 호출", 13.5, "#334155", 600)
for i, (name, role) in enumerate(TOOLS):
    y = 618 + i * 53
    out.append(f'<rect x="52" y="{y}" width="206" height="46" rx="8" fill="{PURPLE}" fill-opacity="0.07"/>')
    text(64, y + 20, name, 15, "#5b21b6", 700)
    text(64, y + 38, role, 13.5, "#334155")
out.append("</svg>")
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write("\n".join(out))

"""
README 상단 Nadri 대표 이미지(docs/images/banner.svg)를 그린다.

사용법: python3 docs/images/src/banner.py docs/images/banner.svg
PNG 변환: rsvg-convert banner.svg -o banner.png (Noto Sans CJK 글꼴 필요)
"""
import math
import sys

W, H = 1600, 520
out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Noto Sans CJK KR, sans-serif">',
       '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1e3a8a"/><stop offset="0.55" stop-color="#5b21b6"/><stop offset="1" stop-color="#0f766e"/></linearGradient>'
       '<linearGradient id="pin" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#dbeafe"/></linearGradient>'
       f'<clipPath id="r"><rect width="{W}" height="{H}" rx="32"/></clipPath></defs><g clip-path="url(#r)">',
       f'<rect width="{W}" height="{H}" fill="url(#bg)"/>']

# 1) 산 능선 — 나들이 배경
out.append(f'<path d="M0 {H} V420 L190 330 L330 400 L540 290 L760 410 L960 330 L1180 420 L1370 310 L{W} 400 V{H}Z" fill="#fff" fill-opacity="0.07"/>')
out.append(f'<path d="M0 {H} V470 L260 400 L470 460 L720 385 L980 470 L1240 400 L{W} 460 V{H}Z" fill="#fff" fill-opacity="0.08"/>')

# 2) 로고: 위치 핀 안의 음성 파형 + 양옆으로 퍼지는 소리
cx, cy = 300, 215
for i, op in ((1, 0.28), (2, 0.16)):
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{125 + 42 * i}" fill="none" stroke="#fff" stroke-opacity="{op}" stroke-width="3"/>')
out.append(f'<path d="M{cx} {cy + 205} C{cx - 45} {cy + 140} {cx - 125} {cy + 85} {cx - 125} {cy} A125 125 0 1 1 {cx + 125} {cy} C{cx + 125} {cy + 85} {cx + 45} {cy + 140} {cx} {cy + 205}Z" fill="url(#pin)"/>')
for i, (h, c) in enumerate(((46, "#2563eb"), (92, "#4f46e5"), (136, "#7c3aed"), (92, "#4f46e5"), (46, "#2563eb"))):
    out.append(f'<rect x="{cx - 76 + i * 34}" y="{cy - h / 2}" width="16" height="{h}" rx="8" fill="{c}"/>')

# 3) 이름과 소개
out.append('<text x="570" y="222" font-size="132" font-weight="800" fill="#fff" letter-spacing="-3">Nadri</text>')
out.append('<text x="576" y="292" font-size="40" font-weight="700" fill="#fff">말로 묻고 음성으로 듣는 관광 안내</text>')
out.append('<text x="576" y="342" font-size="30" fill="#dbeafe">Voice AI Agent</text>')

# 4) 오른쪽 음성 파형
for i in range(17):
    h = 24 + 110 * abs(math.sin(i * 0.75)) * math.sin(math.pi * (i + 1) / 18)
    out.append(f'<rect x="{1245 + i * 17}" y="{175 - h / 2:.1f}" width="8" height="{h:.1f}" rx="4" fill="#fff" fill-opacity="0.38"/>')
out.append("</g></svg>")
with open(sys.argv[1], "w", encoding="utf-8") as f:
    f.write("\n".join(out))

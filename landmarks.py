"""네온 스카이라인(시안 D) — 12곳 랜드마크 선 그림 + 상태 색 + 출처 바닥선.

- 네온 색 = 1위 출발일 기대 충족 일수 ÷ 여행 일수: ✓ 좋음 ≥ 0.8 · △ 보통 0.5 이상 · ! 아쉬움 < 0.5 (기호·글자를 늘 같이 씀)
- 바닥선 = 1위 여행 날들 확률 출처 중 가장 약한 것: 모두 보정 예보면 실선, 앙상블 섞이면 긴 점선, 평년 섞이면 짧은 점선
- 전환 때만 묶음별로 꺼짐·깜빡 켜짐(초당 3번 미만, 움직임 줄이기면 없음, app.py CSS). 글로우는 CSS drop-shadow. 그림 좌표는 viewBox 0 0 900 290(땅 y=262), 핸드폰은 가운데 250～700만 잘라 씀.
랜드마크 고른 근거: 문서발표팀 계획비교_네온.md '고른 안'. 도쿄·타이베이·방콕은 시안 HTML 경로를 바탕으로 함.
"""
import base64
import json
from functools import lru_cache
from pathlib import Path

GOOD, MID = 0.8, 0.5


def status(ratio):
    """(기호, 글자, 선 색, 글자 색)."""
    if ratio >= GOOD:
        return "✓", "좋음", "#3DFFA2", "#3DFFA2"
    if ratio >= MID:
        return "△", "보통", "#FFD54A", "#FFD54A"
    return "!", "아쉬움", "#FF5C7A", "#FF7A90"


DASH = {"보정 예보": "", "앙상블(검증 안 됨)": "12 7", "평년": "3 7"}
LINE_NAME = {"": "실선 = 모두 보정 예보", "12 7": "긴 점선 = 앙상블(검증 안 됨)이 섞임", "3 7": "짧은 점선 = 평년 확률이 섞임"}


def dash(sources):
    """여행 날들의 출처 목록 → 가장 약한 출처의 stroke-dasharray('' = 실선)."""
    s = set(sources)
    return DASH["평년"] if "평년" in s else DASH["앙상블(검증 안 됨)"] if "앙상블(검증 안 됨)" in s else ""


def _tiers(x0, x1, y, h, n, flare):
    """타이베이 101: 아래가 좁고 위가 넓은 마디 n개."""
    out = []
    for i in range(n):
        b, t = y - h * i, y - h * (i + 1)
        out.append(f"M{x0 + flare} {b} L{x0} {t} H{x1} L{x1 - flare} {b}")
    return " ".join(out)


def _arches(x0, x1, bottom, top, step=30):
    """콜로세움 한 층의 아치 줄."""
    return " ".join(f"M{x} {bottom} V{top + 12} Q{x + 10} {top + 2} {x + 20} {top + 12} V{bottom}"
                    for x in range(x0, x1 - 19, step))


FILL = "M40 262 V200 H90 V180 H130 V262 M150 262 V215 H200 V262 M215 262 V235 H245 V262 " \
       "M705 262 V205 H760 V262 M770 262 V230 H860 V262"  # PC 양옆 빌딩(핸드폰에선 잘림)

# 도시: (이름, 경로들). 경로는 path d 또는 '<ellipse…>' 같은 태그
LAND = {
    "tokyo": ("도쿄타워", [
        "M40 262 V200 H90 V180 H130 V262 M150 262 V215 H200 V262 M215 262 V235 H265 V262",
        "M290 262 L322 70 M370 262 L338 70 M330 70 V20 M300 262 Q330 222 360 262 M297 222 L358 190 "
        "M363 222 L302 190 M309 150 L345 110 M351 150 L315 110",
        '<rect x="306" y="148" width="48" height="14" rx="2"/>', '<rect x="317" y="98" width="26" height="10" rx="2"/>',
        "M400 262 V190 H450 V262 M455 262 V225 H495 V262 M510 262 V240 H560 V262",
        "M580 262 L596 60 M620 262 L604 60 M600 60 V6",
        '<ellipse cx="600" cy="150" rx="19" ry="7"/>', '<ellipse cx="600" cy="102" rx="12" ry="5"/>',
        "M650 262 V170 H700 V262 M705 262 V205 H760 V262 M770 262 V230 H860 V262 M665 200 H685 M665 225 H685 M720 230 H745"]),
    "osaka": ("오사카성", [
        FILL,
        "M320 262 L345 205 H555 L580 262 M360 230 H540",            # 돌담
        "M375 205 V178 M525 205 V178 M355 180 Q372 175 385 166 H515 Q528 175 545 180",   # 1층 + 지붕
        "M395 166 V142 M505 166 V142 M378 145 Q392 139 402 132 H498 Q508 139 522 145",   # 2층
        "M412 132 V110 M488 132 V110 M398 113 Q408 107 416 101 H484 Q492 107 502 113",   # 3층
        "M424 101 V84 M476 101 V84 M410 86 L450 58 L490 86 M450 58 V46",                # 꼭대기 박공
        "M430 92 H470 M415 190 H485 M425 154 H475"]),
    "fukuoka": ("후쿠오카타워", [
        FILL,
        "M360 262 V72 M392 262 V72 M360 72 L376 24 L392 72 M376 24 V6",
        '<rect x="352" y="118" width="48" height="16" rx="2"/>',
        "M360 170 H392 M360 205 H392 M360 235 H392 M360 92 H392",
        "M440 262 Q560 150 680 262 M470 232 H650 M560 172 V262"]),
    "sapporo": ("삿포로 TV타워", [
        FILL,
        "M285 262 L318 120 M375 262 L342 120 M318 120 L325 70 M342 120 L335 70 M330 70 V18 "
        "M296 215 L362 170 M364 215 L298 170 M306 120 H354",
        '<rect x="312" y="98" width="36" height="14" rx="2"/>', '<rect x="318" y="140" width="24" height="18" rx="2"/>',
        "M450 262 V200 H590 V262 M445 200 L520 172 L595 200 M470 262 V225 M495 262 V225 M545 262 V225 M570 262 V225",
        "M505 172 V132 H535 V172 M500 132 L520 108 L540 132 M520 108 V94",
        '<circle cx="520" cy="150" r="9"/>']),
    "naha": ("슈리성 정전", [
        "M290 262 H610 M330 262 V205 M570 262 V205 M420 262 V228 H480 V262 M360 262 V228 M540 262 V228",
        "M298 208 Q328 202 340 190 H560 Q572 202 602 208",           # 아래 지붕
        "M360 190 V165 M540 190 V165 M330 168 Q355 161 366 148 H534 Q545 161 570 168",  # 위 지붕
        "M412 205 Q450 168 488 205",                                 # 가라하후(둥근 박공)
        "M382 148 L402 128 H498 L518 148 M396 136 Q390 126 384 128 M504 136 Q510 126 516 128"]),
    "danang": ("골든브리지(바나힐)", [
        "M60 232 H840 M150 262 V232 M300 262 V232 M450 262 V232 M600 262 V232 M750 262 V232",
        "M170 232 Q140 214 120 224 M170 232 Q225 118 280 232 Q335 118 390 232 Q445 118 500 232 Q555 118 610 232",
        "M610 232 C625 180 640 158 665 146 L700 148 L684 158 L712 168 L676 170 Q662 182 650 196",
        "M668 146 L660 128 M682 147 L686 130", '<circle cx="676" cy="156" r="2.5"/>']),
    "nhatrang": ("포나가르 참 탑", [
        "M405 262 V150 H495 V262 M412 150 V126 H488 V150 M420 126 V106 H480 V126 M428 106 V90 H472 V106 "
        "M434 90 Q450 46 466 90 M432 262 V210 Q450 186 468 210 V262",
        "M285 262 V188 H347 V262 M291 188 V170 H341 V188 M298 170 V156 H334 V170 M304 156 Q316 124 328 156",
        "M553 262 V188 H615 V262 M559 188 V170 H609 V188 M566 170 V156 H602 V170 M572 156 Q584 124 596 156",
        "M260 262 H640"]),
    "bangkok": ("왓 아룬", [
        "M395 262 L418 170 Q444 92 450 18 Q456 92 482 170 L505 262 M410 222 H490 M418 172 H482 M432 125 H468 M441 82 H459",
        "M265 262 L280 214 Q295 184 300 150 Q305 184 320 214 L335 262 M276 232 H324",
        "M565 262 L580 214 Q595 184 600 150 Q605 184 620 214 L635 262 M576 232 H624",
        "M235 262 H665"]),
    "cebu": ("마젤란의 십자가 정자", [
        "M330 262 V176 M570 262 V176 M390 262 V176 M510 262 V176 M300 262 H600",
        "M310 178 L372 126 H528 L590 178 Z M410 126 L450 98 L490 126 M450 98 V78 M441 87 H459",
        "M450 255 V188 M428 206 H472 M444 255 V194 M456 255 V194"]),
    "taipei": ("타이베이 101", [
        FILL,
        "M418 262 V226 H482 V262 " + _tiers(412, 488, 226, 18, 8, 7) + " M428 82 V62 H472 V82 M440 62 V50 H460 V62 M450 50 V8",
        "M300 262 V190 H350 V262 M560 262 V205 H610 V262 M620 262 V230 H660 V262"]),
    "guam": ("사랑의 절벽", [
        "M250 262 V150 Q350 125 450 115 L560 104 L604 112 L584 150 Q568 200 602 262",
        "M540 104 V88 H604 V112",
        "M330 132 Q335 96 346 66 M346 66 Q320 60 304 76 M346 66 Q372 60 388 76 M346 66 Q330 44 314 46 M346 66 Q362 44 378 46",
        "M574 60 C574 48 590 48 590 60 C590 48 606 48 606 60 C606 72 590 80 590 88 C590 80 574 72 574 60 Z",
        "M612 248 Q630 238 648 248 Q666 258 684 248 M620 226 Q636 218 652 226"]),
    "rome": ("콜로세움", [
        "M240 262 H660 M240 262 V180 L262 140 M660 262 V104 H476 V140 M240 222 H660 M248 180 H660 M262 140 H660",
        _arches(250, 660, 262, 222) + " " + _arches(254, 660, 220, 182) + " " + _arches(266, 660, 180, 142),
        " ".join(f"M{x} 104 V140" for x in range(500, 660, 30))]),
}


# 실제 사진 직선 네온(photo_outline.py가 만든 assets/neon/<도시>.json = 왼→오 6묶음 path). 없으면 위 손 그림. 출처: 사진출처.md
NEON_DIR = Path(__file__).parent / "assets" / "neon"
CREDIT = {c: "Pexels" for c in ("tokyo", "osaka", "fukuoka", "sapporo", "naha", "danang", "nhatrang", "bangkok", "cebu",
                                "taipei", "rome")}
CREDIT["guam"] = "Don Sutherland(미 공군) · 퍼블릭 도메인"
GROUPS = 6


def credit(city):
    """화면 아래 작은 출처 글(사진을 직선 윤곽으로 바꿈). 손 그림이면 ''."""
    return f"사진 {CREDIT[city]} · 직선 윤곽으로 바꿈" if (NEON_DIR / f"{city}.json").exists() else ""


@lru_cache(maxsize=32)
def _groups_cached(path, _mtime):
    return tuple(json.loads(Path(path).read_text(encoding="utf-8")))


def groups(city):
    """왼→오 6묶음(각각 그릴 모양 목록). 사진 윤곽이 없으면 손 그림 모양을 차례로 6묶음에 나눔."""
    f = NEON_DIR / f"{city}.json"
    if f.exists():
        return [[d] if d else [] for d in _groups_cached(str(f), f.stat().st_mtime)]
    shapes = LAND[city][1]
    return [shapes[i::GROUPS] for i in range(GROUPS)]


def _shape(s):
    return s if s.startswith("<") else f'<path d="{s}"/>'


def svg(city, color, dash_, vb, layer=None):
    """네온 SVG(선만). vb = viewBox(PC '0 0 900 290', 핸드폰 '250 0 450 290').
    layer = None이면 전부, 0～5면 그 묶음만, 'ground'면 바닥선만(묶음별로 따로 꺼지고 켜지게)."""
    gs = groups(city)
    shapes = [x for g in gs for x in g] if layer is None else gs[layer] if layer != "ground" else []
    dash_attr = f' stroke-dasharray="{dash_}"' if dash_ else ""
    ground = (f'<line x1="20" y1="278" x2="880" y2="278" stroke="{color}" stroke-width="3" '
              f'stroke-linecap="round"{dash_attr}/>') if layer in (None, "ground") else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">'
            f'<g fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'
            + "".join(_shape(x) for x in shapes) + f'</g>{ground}</svg>')


def img(svg_text, alt, style=""):
    """st.html은 <svg>를 지워서(정화) 그림 파일(data URI) <img>로 넣는다."""
    b = base64.b64encode(svg_text.encode("utf-8")).decode()
    return f'<img src="data:image/svg+xml;base64,{b}" alt="{alt}" style="{style}">'


# 2026-12-18 대표 지시: 네온 색은 계절(1위 출발 달)로, 상태(좋음·보통·아쉬움)는 배지 글자 색으로만.
SEASON = {3: "봄", 4: "봄", 5: "봄", 6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을", 12: "겨울", 1: "겨울", 2: "겨울"}
SEASON_COLOR = {"봄": "#FF8AD8", "여름": "#3DE8FF", "가을": "#FFA24A", "겨울": "#9FD8FF"}
COLD = {"tokyo", "osaka", "fukuoka", "sapporo"}  # 겨울에 눈 효과가 어색하지 않은 곳(로마·남쪽 도시는 반짝임)
FX_WORDS = (("fireworks", ("불꽃",)),   # '불꽃'에 '꽃'이 있어서 불꽃을 먼저 봄
            ("petals", ("벚꽃", "자쿠라", "매화", "철쭉", "튤립", "유채", "장미")), ("snow", ("눈", "빙도", "스노")),
            ("leaves", ("단풍",)), ("lights", ("등불", "천등", "일루미네이션", "일루미나", "러이끄라통", "랜턴", "빛", "라이트", "카운트다운")))
FX_NAME = {"petals": "꽃잎", "snow": "눈", "fireworks": "불꽃", "lights": "불빛", "rain": "비", "leaves": "낙엽",
           "sparkle": "반짝임"}


def season(month):
    """(계절 이름, 네온 색)."""
    s = SEASON[month]
    return s, SEASON_COLOR[s]


def effect(city, month, events, ratio):
    """네온 위 효과 하나: 행사 이름 → (꽃잎·눈·불꽃·불빛) 먼저, 다음 일본 4곳 겨울 = 눈, 다음 날씨(조건 맞을 비율
    50% 미만이면 비), 그다음 계절 기본(봄 꽃잎 · 여름 반짝임 · 가을 낙엽 · 겨울 반짝임)."""
    for kind, words in FX_WORDS:
        if any(w in events for w in words):
            return kind
    if city in COLD and SEASON[month] == "겨울":   # 일본 겨울은 아쉬운 이유가 대개 추위라서 비 대신 눈
        return "snow"
    if ratio < 0.5:
        return "rain"
    return {"봄": "petals", "여름": "sparkle", "가을": "leaves",
            "겨울": "sparkle"}[SEASON[month]]


def fx(kind, seed=0):
    """효과 조각들(<i>)을 겹친 층. 위치·속도는 seed로 고정(다시 그려도 같은 모양). 움직임은 app.py CSS(.fx.<kind>).
    불꽃·반짝임은 한 조각이 2.4초 넘게 한 번씩만 커졌다 꺼짐(초당 3번 넘는 깜빡임 없음)."""
    import random
    r = random.Random(f"{kind}{seed}")
    n = {"rain": 46, "snow": 34, "petals": 22, "leaves": 16, "lights": 14, "sparkle": 22, "fireworks": 5}[kind]
    dur = {"rain": (0.7, 1.1), "snow": (7, 12), "petals": (7, 11), "leaves": (6, 10), "lights": (7, 11),
           "sparkle": (2.4, 4.5), "fireworks": (2.6, 3.6)}[kind]
    out = []
    for _ in range(n):
        d = r.uniform(*dur)
        top = f"top:{r.uniform(6, 60):.0f}%;" if kind in ("sparkle", "fireworks") else ""
        out.append(f'<i style="left:{r.uniform(0, 98):.1f}%;{top}--s:{r.uniform(0.6, 1.3):.2f};'
                   f'animation-duration:{d:.2f}s;animation-delay:-{r.uniform(0, d):.2f}s"></i>')
    if kind == "rain":  # 젖은 바닥: 바닥선 위 물결
        out += [f'<b style="left:{r.uniform(5, 90):.0f}%;animation-delay:-{r.uniform(0, 1.6):.2f}s"></b>' for _ in range(7)]
    return f'<div class="fx {kind}" aria-hidden="true">{"".join(out)}</div>'


def neon(city, ratio, sources, color=None):
    """PC·핸드폰 두 벌(CSS로 하나만 보임). 한 벌 = 6묶음 + 바닥선을 겹친 <img> 7장(.lm 격자에 겹침, .ly0～.ly6).
    전환(app.py CSS): 다시 계산하는 동안 묶음이 왼→오 차례로 꺼지고, 새 화면은 차례로 깜빡이며 켜짐. 글로우 = drop-shadow."""
    sym, word, line, _ = status(ratio)
    line = color or line
    d = dash(sources)
    alt = f"{LAND[city][0]} 네온, {sym} {word}, 바닥선 {LINE_NAME[d]}"
    st = f"width:100%;height:auto;display:block;filter:drop-shadow(0 0 3px {line}) drop-shadow(0 0 10px {line})"
    out = []
    for cls, vb in (("pc-only", "0 0 900 290"), ("ph-only", "250 0 450 290")):
        layers = [*range(GROUPS), "ground"]
        imgs = "".join(img(svg(city, line, d, vb, k), alt if k == 0 else "", st).replace("<img ", f'<img class="ly ly{i}" ', 1)
                       for i, k in enumerate(layers))
        out.append(f'<div class="{cls}"><div class="lm">{imgs}</div></div>')
    return "".join(out)


def line_icon(dash_):
    """범례용 짧은 바닥선 그림."""
    a = f' stroke-dasharray="{dash_}"' if dash_ else ""
    return img(f'<svg xmlns="http://www.w3.org/2000/svg" width="36" height="8"><line x1="2" y1="4" x2="34" y2="4" '
               f'stroke="#E2E8F0" stroke-width="3" stroke-linecap="round"{a}/></svg>', "", "vertical-align:middle")

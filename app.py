"""언제 떠날까 — 화면(시안 D 네온 스카이라인 · PC와 핸드폰 한 앱). 실행: python -m streamlit run app.py
12곳 × 기본 조건(해변 기준 있는 도시는 해변, 나머지 도시 관광 — 데이터분석팀 기준표.csv) + 기간 안 행사 자동 반영(이벤트표.csv). 참고 정보(공휴일·참고 날씨·태풍)는 extra.py — 확률엔 안 씀.
배치 차이는 CSS @media(max-width:640px)와 st.columns 자동 쌓임으로만(서버는 화면 폭을 모름)."""
import datetime as dt
import json
import random

import pandas as pd
import streamlit as st

import core
import extra
import fetch
import landmarks
import recommend

BADGE = {"보정 예보": "🟢 보정 예보", "앙상블(검증 안 됨)": "🟡 앙상블(검증 안 됨)", "평년": "⚪ 평년"}
WEEK = "월화수목금토일"
DA = core.CRIT_TABLE.parent  # 데이터분석팀 결과 폴더(읽기만)
MARK_COLOR = {"★": "#FFD54A", "☆": "#8492A9", "◆": "#7DD3FC", "●": "#FDA4AF"}
DAY_COLOR = {5: "#93C5FD", 6: "#FDA4AF"}  # 토·일

st.set_page_config(page_title="언제 떠날까", layout="wide", initial_sidebar_state="collapsed")
st.html("""<style>
.block-container{padding-top:3.4rem;max-width:1180px}
.ph-only{display:none}
.top{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.ttl{font-size:24px;font-weight:900;color:#F8FAFC;letter-spacing:-.5px}
.muted{color:#94A3B8;font-size:13px}
.sum{margin-top:10px;padding:12px 16px;border:1px solid #2A3557;border-radius:14px;background:#141C33;color:#F8FAFC;font-size:15px}
.neon{background:#070B17;border:1px solid #1C2540;border-radius:22px;padding:22px 26px 14px;display:flex;flex-direction:column;gap:8px}
.neon .row,.neon .foot{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px}
.eyebrow{font-size:13px;letter-spacing:3px;font-weight:700}
.pill{padding:6px 14px;border-radius:999px;border:2px solid;font-size:15px;font-weight:700}
.best{margin:14px 0 4px}
.big{font-size:44px;font-weight:900;letter-spacing:-1.2px;color:#F8FAFC;line-height:1.15}
.best .line{font-size:15px;color:#CBD5E1}
.legend{display:flex;flex-wrap:wrap;gap:10px 22px;font-size:13px;color:#CBD5E1;background:#0E1528;border:1px solid #1C2540;border-radius:14px;padding:12px 16px;margin:10px 0}
.legend b{color:#F8FAFC}
.rank{background:#141C33;border-radius:12px;padding:10px 14px;margin-bottom:8px}
.rank .r1{display:flex;justify-content:space-between;align-items:center;font-size:15px;min-height:28px}
.cal{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:4px}
.cal th{font-size:13px;color:#CBD5E1;font-weight:700;padding:4px 0}
.cal td{background:#141C33;border-radius:10px;padding:6px 6px 5px;vertical-align:top;font-size:12px;overflow:hidden}
.cal td.e{background:transparent}
.cal .v{font-size:16px;font-weight:700}
.bar{height:6px;border-radius:3px;background:#24304F;margin-top:3px}
.bar i{display:block;height:6px;border-radius:3px}
.li{display:grid;grid-template-columns:70px minmax(0,1fr) 44px 34px;align-items:center;gap:10px;min-height:44px;padding:0 12px;border-radius:12px;background:#141C33;margin-bottom:6px;font-size:14px}
.trip{border:2px solid;border-radius:16px;padding:6px 6px 0;margin-bottom:6px}
.mh{font-size:15px;font-weight:700;color:#F8FAFC;margin:12px 0 6px}
[data-testid="stTab"]{min-height:44px;font-size:15px}
/* 로딩 표시 없이 전환(2026-12-17). 2026-12-18 대표 지시: 네온이 순서대로 꺼지고, 깜빡이며 켜짐.
   꺼짐 = Streamlit이 다시 계산하는 동안 옛 화면에 붙이는 data-stale="true"에서 묶음(.ly0～.ly6)이 왼→오 차례로.
   켜짐 = 새 그림이 붙을 때 묶음마다 1.2초에 두 번 흔들리며 켜짐(초당 3번 미만 — 광과민 안전 기준). 움직임 줄이기면 둘 다 없음 */
[data-testid="stStatusWidget"],[data-testid="stSpinner"]{visibility:hidden}
[data-stale="true"]{opacity:1!important}
.lm{display:grid}.lm>.ly{grid-area:1/1}
@keyframes flickOn{0%{opacity:0}8%{opacity:1}16%{opacity:.15}30%{opacity:1}42%{opacity:.35}58%,100%{opacity:1}}
@keyframes flickOff{0%{opacity:1}35%{opacity:.25}50%{opacity:.7}100%{opacity:.05}}
@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.ly{animation:flickOn 1.2s linear both}
.ly1{animation-delay:.15s}.ly2{animation-delay:.3s}.ly3{animation-delay:.45s}.ly4{animation-delay:.6s}.ly5{animation-delay:.75s}.ly6{animation-delay:.9s}
[data-stale="true"] .ly{animation:flickOff .3s ease-in both}
[data-stale="true"] .ly1{animation-delay:.08s}[data-stale="true"] .ly2{animation-delay:.16s}[data-stale="true"] .ly3{animation-delay:.24s}
[data-stale="true"] .ly4{animation-delay:.32s}[data-stale="true"] .ly5{animation-delay:.4s}[data-stale="true"] .ly6{animation-delay:.48s}
.best{animation:rise .6s ease-out 1s both}
.rank{animation:rise .6s ease-out 1.3s both}.rank+.rank{animation-delay:1.5s}
/* 2026-12-18: 계절·행사 효과(landmarks.fx). 카드 안에서만, 클릭 막지 않음. 움직임 줄이기면 안 보임 */
.neon{position:relative;overflow:hidden}
.fx{position:absolute;inset:0;pointer-events:none;z-index:2}
.fx i,.fx b{position:absolute;display:block;top:-28px;animation-timing-function:linear;animation-iteration-count:infinite}
.fx.petals i{width:calc(10px*var(--s));height:calc(7px*var(--s));border-radius:80% 0 80% 0;background:#FFC1E3;box-shadow:0 0 6px #FF8AD8;animation-name:sway}
.fx.leaves i{width:calc(11px*var(--s));height:calc(11px*var(--s));border-radius:0 80% 0 80%;background:#FF9A3D;box-shadow:0 0 6px #FFA24A;animation-name:sway}
@keyframes sway{0%{transform:translate(0,0) rotate(0)}25%{transform:translate(26px,110px) rotate(100deg)}50%{transform:translate(-6px,220px) rotate(190deg)}75%{transform:translate(22px,330px) rotate(280deg)}100%{transform:translate(0,460px) rotate(360deg)}}
.fx.snow i{width:calc(6px*var(--s));height:calc(6px*var(--s));border-radius:50%;background:#fff;box-shadow:0 0 6px #fff;opacity:.9;animation-name:drift}
@keyframes drift{0%{transform:translate(0,0)}50%{transform:translate(16px,230px)}100%{transform:translate(-6px,460px)}}
.fx.rain i{width:1.6px;height:calc(24px*var(--s));background:linear-gradient(transparent,#A9DBFF);opacity:.75;animation-name:rain}
@keyframes rain{to{transform:translateY(470px)}}
.fx.rain b{top:auto;bottom:13%;width:34px;height:7px;border:1.5px solid #A9DBFF;border-radius:50%;opacity:0;animation:ripple 1.6s ease-out infinite}
@keyframes ripple{0%{transform:scale(.2);opacity:.9}100%{transform:scale(1.7);opacity:0}}
.fx.lights i{top:auto;bottom:-24px;width:calc(9px*var(--s));height:calc(12px*var(--s));border-radius:40%;background:#FFD27A;box-shadow:0 0 10px #FFB13D,0 0 22px #FF8A00;animation-name:up}
@keyframes up{0%{transform:translateY(0);opacity:0}15%{opacity:1}100%{transform:translateY(-400px);opacity:0}}
.fx.sparkle i{width:calc(4px*var(--s));height:calc(4px*var(--s));border-radius:50%;background:#fff;box-shadow:0 0 8px #fff;animation-name:tw;animation-timing-function:ease-in-out}
@keyframes tw{0%,100%{opacity:0;transform:scale(.3)}50%{opacity:.95;transform:scale(1)}}
.fx.fireworks i{width:4px;height:4px;border-radius:50%;color:#FFD54A;background:currentColor;animation-name:boom;animation-timing-function:ease-out;
 box-shadow:0 -46px 0 currentColor,33px -33px 0 #FF7AC8,46px 0 0 currentColor,33px 33px 0 #7DF9FF,0 46px 0 currentColor,-33px 33px 0 #FF7AC8,-46px 0 0 currentColor,-33px -33px 0 #7DF9FF}
.fx.fireworks i:nth-child(2n){color:#FF7AC8}.fx.fireworks i:nth-child(3n){color:#7DF9FF}
@keyframes boom{0%{transform:scale(.05);opacity:0}12%{opacity:1}65%{opacity:.85}100%{transform:scale(calc(1.1*var(--s)));opacity:0}}
@media (prefers-reduced-motion:reduce){.ly,[data-stale="true"] .ly,.best,.rank{animation:none}.fx{display:none}}
@media (max-width:640px){
 .pc-only{display:none}.ph-only{display:block}
 .block-container{padding-left:.8rem;padding-right:.8rem;padding-top:4rem}
 .ttl{font-size:20px}.big{font-size:30px}.neon{padding:14px 14px 12px;border-radius:18px}
 .eyebrow{font-size:12px}.pill{font-size:13px;padding:4px 10px}
}
</style>""")


def md(s):
    """Streamlit 마크다운은 ~ 두 개 사이를 취소선으로 읽어서 전각 ～로 바꾼다(HTML 글자도 같은 규칙)."""
    return str(s).replace("~", "～")


def temp_text(c):
    return f"{c['tmax_lo']}～{c['tmax_hi']}℃" if c["tmax_lo"] > 0 else f"{c['tmax_hi']}℃ 이하"


def cond_text(c, purpose):
    if purpose == "눈":
        return "최고기온 0℃ 미만(真冬日, 하루 종일 영하). 비 조건 없음"
    return f"최고기온 {temp_text(c)} 그리고 낮(09～21시) 비 {c['day_rain_lt']}mm 미만"


def md_(d):  # 3/20처럼(앞 0 없이)
    return f"{d.month}/{d.day}"


def mark_html(s):
    return "".join(f'<span style="color:{MARK_COLOR[ch]}">{ch}</span>' for ch in s)


HOR = 120  # 오늘 뒤 며칠까지 보나


# 마지막으로 고른 여행지: 2026-12-18 공개 준비로 서버 파일(모든 방문자가 같이 씀) 대신 각자 브라우저에 기억.
# 주소 ?city=도쿄 → 그 도시. 주소에 없으면 브라우저 저장값(localStorage)으로 한 번 다시 열고, 그것도 없으면 랜덤.
REMEMBER_JS = """<script>
(() => {{ const k = "언제떠날까_city", cur = {cur}, saved = localStorage.getItem(k);
  if (!sessionStorage.getItem(k) && saved && saved !== cur && {random}) {{
    sessionStorage.setItem(k, "1"); const u = new URL(location.href); u.searchParams.set("city", saved); location.replace(u); return; }}
  sessionStorage.setItem(k, "1"); localStorage.setItem(k, cur); }})();
</script>"""


def first_city(names):
    """(첫 도시, 랜덤으로 골랐나)."""
    q = st.query_params.get("city", "")
    return (q, False) if q in names else (random.choice(names), True)


@st.cache_data(ttl=86400, show_spinner=False)
def hol(city):  # 파일 캐시(data/holidays/) + 하루 캐시. 나라마다 연도별 HTTP 1번뿐
    return extra.holidays(city)


@st.cache_data(ttl=3600, show_spinner=False)
def ref(city, today):  # 도시마다 1시간에 HTTP 2～3번(Forecast·Air Quality·해변이면 Marine)
    return extra.ref_live(city)


@st.cache_data(ttl=3600, show_spinner=False)
def live(city, today):  # 도시마다 1시간에 HTTP 2번(하루 1만 회 한도에 한참 못 미침)
    return recommend.live(city)


@st.cache_data(show_spinner=False)
def tables(city, purpose):
    return core.tables(city, purpose)


@st.cache_data(ttl=3600, show_spinner=False)
def probs(city, purpose, today):
    return recommend.daily_probs(city, purpose, today=today, horizon=120, raw=live(city, today))


# ---------- 맨 위: 제목 + 조건 요약 + 늘 보이는 조건 3칸(2026-12-18: 접는 상자·목적 칸 없앰) ----------
cs = fetch.cities()
crits = core.criteria()
names = cs.도시.tolist()
if "name" not in st.session_state:
    st.session_state.name, st.session_state.random_start = first_city(names)
head = st.empty()
c1, c2, c3 = st.columns([1, 1, 1.4])  # PC 한 줄, 640px 이하에선 Streamlit이 세로로 쌓음
name = c1.selectbox("여행지", names, key="name")
st.query_params["city"] = name  # 주소에 남겨서 즐겨찾기·새로고침해도 그 도시
st.html(REMEMBER_JS.format(cur=json.dumps(name), random=str(st.session_state.random_start).lower()),
        unsafe_allow_javascript=True)  # 도시 이름은 cities.csv 12개 중 하나(json으로 감쌈) — 바깥 입력 아님
city = cs.set_index("도시").영문[name]
today = recommend.local_today(city)  # 그 도시 현지 날짜(cities.csv 시간대)
# 목적은 고르지 않음: 해변 기준이 있는 도시(나하·다낭·나트랑·세부·괌)는 해변, 나머지는 도시 관광. 행사는 점수에 자동 반영.
purpose = "해변" if ((crits.city == city) & (crits.purpose == "해변")).any() else "도시 관광"
nights = c2.selectbox("기간", list(range(1, 8)), index=2, format_func=lambda n: f"{n}박 {n + 1}일", key="nights")
rng = c3.date_input("출발 가능 기간", (today + dt.timedelta(days=1), today + dt.timedelta(days=60)),
                    min_value=today + dt.timedelta(days=1), max_value=today + dt.timedelta(days=HOR - nights),
                    key=f"rng_{city}_{today}_{nights}")
first, last = (rng if len(rng) == 2 else (rng[0], rng[0]))
head.html(f'<div class="top"><div class="ttl">언제 떠날까</div>'
          f'<span class="muted">{name} 현지 오늘 {today:%Y-%m-%d}({WEEK[today.weekday()]})</span></div>')

crit = core.criterion(city, purpose)
tables(city, purpose)  # 처음 고를 때 계산(outputs/에 캐시)
try:
    p = probs(city, purpose, today)
except Exception as e:  # 인터넷이 안 되면 평년만으로라도 보여 준다
    st.warning(f"지금 예보를 못 받아서 평년 확률만 써요 ({e})")
    p = recommend.daily_probs(city, purpose, today=today, horizon=120)
p = p.assign(이벤트=core.event_names(city, p.date))  # 행사는 이벤트표.csv를 매번 읽음(1시간 저장본에 옛 표가 남지 않게)
holi, hstate = hol(city)
refs, rstate = extra.reference(city, p.date, ref(city, today))
# ★ = 그날 있는 행사(목적 칸이 없어져서 모든 행사가 추천 점수에 들어감)
p = p.assign(기호=extra.marks(p.date, p.이벤트, holi))
ty_months, ty_text, ty_url = extra.typhoon(city)


def hol_names(days, kind):
    h = holi[(holi.구분 == kind) & holi.date.isin(days)]
    return " · ".join(f"{md_(d)} {n}" for d, n in zip(h.date, h.이름))


def trip_info(days):
    """여행 날들의 ★·☆·◆·● 글 목록."""
    part = p[p.date.isin(days)]
    own = sorted({n for x in part["이벤트"] for n in x.split(" · ") if n})
    return [x for x in (f"★ 행사: {' · '.join(own)}" if own else "",
                        f"◆ 현지 공휴일: {hol_names(days, '현지')}" if hol_names(days, "현지") else "",
                        f"● 한국 공휴일: {hol_names(days, '한국')}" if hol_names(days, "한국") else "") if x]


def ev_text(days):
    """여행 날에 걸친 행사 이름(★ 노란 글씨). 없으면 ''."""
    n = sorted({x for e in p[p.date.isin(days)].이벤트 for x in e.split(" · ") if x})
    return f' <span style="color:#FFD54A">· ★ {" · ".join(n)}</span>' if n else ""


def src_text(s):
    for k, v in BADGE.items():
        s = s.replace(k, v)
    return s


def fare_text(c):
    """항공권 부담 표시(추정). 0이면 ''."""
    return "" if not c else (' <span class="muted">· ✈ 한국 연휴 출발(항공권 비쌀 수 있음·추정)</span>' if c >= 1
                             else ' <span class="muted">· ✈ 주말 출발</span>')


# 점수 = (기대충족일수 + 0.5 × 행사 날 확률 합) × (1 − 0.15 × 항공권 부담) — recommend.top_departures, 계획비교_축제항공.md
burden = dict(zip(p.date, recommend.price_burden(p.date, holi[holi.구분 == "한국"].date)))
top = recommend.top_departures(p, nights, first, last, k=3, events=True, burden=burden)
r0 = top.iloc[0]
days0 = pd.date_range(r0.출발, periods=nights + 1)
ratio0 = r0.기대충족일수 / r0.일수
sym0, word0, line0, txt0 = landmarks.status(ratio0)
dash0 = landmarks.dash(p[p.date.isin(days0)].출처)

# 2026-12-18 대표 지시: 네온은 맨 위(탭을 바꿔도 안 꺼짐) → 추천·달력 탭 → 근거·기준은 맨 아래 접기.
# 네온 색 = 1위 출발 달의 계절, 효과 = 1위 여행의 행사·날씨·계절(landmarks.effect).
season0, scol0 = landmarks.season(r0.출발.month)
ev0 = " ".join(p[p.date.isin(days0)].이벤트)
fx0 = landmarks.effect(city, r0.출발.month, ev0, ratio0)
if str(crit["근거"]).startswith("근거 약함"):
    why = "공식 추천월이 없어 다른 곳 공통 규칙을 써요(이 도시로 검증 안 됨)" if pd.isna(crit["점수"]) \
        else "공식 출처끼리 추천월이 달라 근거가 약해요"
    st.warning(f"⚠ 근거 약함 — {why}.")
st.html(md(
    f'<section class="neon">{landmarks.fx(fx0, city)}<div class="row">'
    f'<span class="eyebrow" style="color:{scol0}">{city.upper()} · {season0} · {nights}박 {nights + 1}일</span>'
    f'<span class="pill" style="border-color:{line0};color:{txt0};box-shadow:0 0 12px {line0}66">'
    f'{sym0} {word0} · {ratio0:.0%}</span></div>'
    + landmarks.neon(city, ratio0, p[p.date.isin(days0)].출처, scol0) +
    f'<div class="foot muted"><span>{landmarks.LAND[city][0]} · {landmarks.FX_NAME[fx0]} 효과</span>'
    f'<span>{landmarks.credit(city)}</span></div></section>'))

t1, t2 = st.tabs(["추천", "달력"])

with t1:
    d0 = r0.출발
    st.html(md(
        f'<div class="best"><div class="muted">1위</div>'
        f'<div class="big">{d0.month}월 {d0.day}일 ({WEEK[d0.weekday()]}) 출발</div>'
        f'<div class="line">{r0.일수}일 중 <b style="color:{txt0}">{r0.기대충족일수:.1f}일</b>이 좋은 날{ev_text(days0)}'
        f'{fare_text(r0.가격부담)}</div></div>'))
    # 대표 지시(2026-12-17): 정보는 줄이고 추천 날짜 3개만. 자세한 내용은 달력·근거·기준 탭에 그대로 있음.
    cards = []
    for i, r in top.iloc[1:3].iterrows():
        d, days = r.출발, pd.date_range(r.출발, periods=nights + 1)
        s, _, _, tc = landmarks.status(r.기대충족일수 / r.일수)
        cards.append(f'<div class="rank"><div class="r1"><span><span class="muted">{i + 1}위</span> · '
                     f'{md_(d)} ({WEEK[d.weekday()]}) 출발{ev_text(days)}{fare_text(r.가격부담)}</span><b style="color:{tc}">{s} {r.기대충족일수:.1f}일</b></div></div>')
    if cards:
        st.html(md("".join(cards)))
    hit0 = sorted({m for m in days0.month if m in ty_months})
    if hit0:
        st.caption(f"⚠ 1위 여행이 태풍 시기({'·'.join(map(str, hit0))}월)예요. 자세한 건 맨 아래 기준.")

with t2:
    st.subheader("달력 — 날마다 조건이 맞을 확률")
    trip_set = set(days0)
    glow = f"border-color:{line0};box-shadow:0 0 14px {line0}55"

    def cell(r):
        _, _, lc, tc = landmarks.status(r.p)
        return (f'<div style="color:{DAY_COLOR.get(r.date.weekday(), "#CBD5E1")}">{md_(r.date)}</div>'
                f'<div class="v" style="color:{tc}">{r.p:.0%}</div>'
                f'<div class="bar"><i style="width:{r.p:.0%};background:{lc}"></i></div>'
                f'<div style="min-height:16px">{mark_html(r.기호)}</div>')

    # PC: 주 × 요일 칸(표 폭 = 화면 폭, 칸 7개 고정이라 토·일이 안 잘림)
    by = {r.date: r for r in p.itertuples()}
    mon = p.date.min() - pd.Timedelta(days=p.date.min().weekday())
    rows = []
    for w in pd.date_range(mon, p.date.max(), freq="7D"):
        tds = []
        for d in pd.date_range(w, periods=7):
            if d not in by:
                tds.append('<td class="e"></td>')
            else:
                st_ = f' style="border:2px solid;{glow}"' if d in trip_set else ""
                tds.append(f"<td{st_}>{cell(by[d])}</td>")
        rows.append("<tr>" + "".join(tds) + "</tr>")
    head_row = "".join(f'<th style="color:{DAY_COLOR.get(i, "#CBD5E1")}">{w}</th>' for i, w in enumerate(WEEK))
    pc = f'<div class="pc-only"><table class="cal"><tr>{head_row}</tr>{"".join(rows)}</table></div>'

    # 핸드폰: 날짜 세로 목록(막대 + % + 기호), 1위 여행 날들은 네온 테두리로 묶음
    def li(r):
        _, _, lc, tc = landmarks.status(r.p)
        return (f'<div class="li"><span style="color:{DAY_COLOR.get(r.date.weekday(), "#E2E8F0")}">'
                f'{md_(r.date)} {WEEK[r.date.weekday()]}</span>'
                f'<div class="bar" style="margin:0;height:8px"><i style="height:8px;width:{r.p:.0%};background:{lc};'
                f'box-shadow:0 0 6px {lc}"></i></div>'
                f'<span style="font-weight:700;text-align:right;color:{tc}">{r.p:.0%}</span>'
                f'<span>{mark_html(r.기호)}</span></div>')
    out, month, in_trip = [], None, False
    for r in p.itertuples():
        if r.date in trip_set and not in_trip:
            out.append(f'<div class="trip" style="{glow}"><div style="font-size:12px;font-weight:700;color:{txt0};'
                       f'padding:2px 6px 6px">{sym0} 1위 여행 · {md_(r0.출발)} 출발 {nights}박</div>')
            in_trip = True
        elif in_trip and r.date not in trip_set:
            out.append("</div>")
            in_trip = False
        if (r.date.year, r.date.month) != month and not in_trip:
            month = (r.date.year, r.date.month)
            out.append(f'<div class="mh">{r.date.year}년 {r.date.month}월</div>')
        out.append(li(r))
    out.append("</div>" if in_trip else "")
    ph = f'<div class="ph-only">{"".join(out)}</div>'
    st.html(md(pc + ph))
    st.caption("기호: ★ 행사 기간(추천 점수에 자동 반영 — 행사 날의 좋은 날은 1.5배로 셈) · ◆ 현지 공휴일 · "
               "● 한국 공휴일 · 네온 테두리 = 1위 여행 날들. 글자 색: ✓ 80% 이상 초록 · △ 50% 이상 노랑 · ! 50% 미만 빨강. "
               "1～7일 뒤 = 보정 예보, 8～14일 뒤 = 앙상블(검증 안 됨), 그 뒤 = 평년(2015～2024 같은 날짜 ±7일)")
    st.caption(md(f"공휴일: 현지 = {hstate['현지']} · 한국 = {hstate['한국']}"))
    with st.expander("앞으로 21일 — 확률 + 참고 정보 표 (참고 정보는 확률·순위에 안 씀)"):
        show = p.head(21).merge(refs, on="date").assign(
            확률=lambda x: (x.p * 100).round(0).astype(int).astype(str) + "%", 배지=lambda x: x.출처.map(BADGE),
            날짜=lambda x: x.date.dt.strftime("%m/%d"),
            공휴일=lambda x: [" · ".join(f"{'◆' if k == '현지' else '●'}{n}" for n, k in
                                       zip(holi[holi.date == d].이름, holi[holi.date == d].구분)) for d in x.date])
        cols = ["날짜", "lead", "확률", "배지", "표본", "이벤트", "공휴일"] + [k for k in refs.columns if k != "date"]
        st.dataframe(show[cols].rename(columns={"lead": "며칠 뒤"}).style.format(precision=1, na_rep="없음"),
                     hide_index=True)
    near = p[p.이벤트 != ""].groupby("이벤트").date.agg(["min", "max"]).reset_index()
    if len(near):
        st.markdown("**120일 안의 행사** (★ 추천 점수에 자동 반영)")
        evt = core.events(city)
        for r in near.itertuples():
            src = evt[evt.이름.isin(r.이벤트.split(" · "))]
            st.caption(md(f"★ {r.이벤트}: {r.min:%m/%d}～{r.max:%m/%d} · 출처 {' ; '.join(src.출처)}"))
    hh = holi[holi.date.isin(p.date)]
    if len(hh):
        st.markdown("**120일 안의 공휴일**")
        st.dataframe(hh.assign(날짜=hh.date.dt.strftime("%Y-%m-%d")).drop(columns="date")[["날짜", "구분", "이름", "출처"]],
                     hide_index=True)

st.divider()
with st.expander("근거"):
    if purpose == "눈":
        st.warning("눈 목적(真冬日 조건)은 2025 평가 안 함 — 데이터분석팀은 도시 관광만 2025년으로 시험했어요. 아래 12곳 표도 도시 관광 결과예요.")
    elif purpose == "해변":
        st.warning("해변 목적은 2025 평가 안 함 — 데이터분석팀은 도시 관광만 2025년으로 시험했어요. 아래 12곳 표도 도시 관광 결과예요.")
    else:
        mine = pd.read_csv(DA / "평가_brier_도시별.csv", encoding="utf-8-sig").query("city == @city")
        st.markdown(f"**{name} · 2025년 시험(학습에 안 쓴 해) Brier 점수** — 낮을수록 좋음")
        st.dataframe(mine.drop(columns="city"), hide_index=True)
        worse = mine[mine.C_보정예보 > mine.A_평년].리드.tolist()
        if worse:
            st.error(f"{name}: {'·'.join(map(str, worse))}일 앞에서 보정 예보(C)가 평년(A)보다 못했어요. "
                     "이 도시에선 🟢 보정 예보 확률을 평년보다 더 믿을 근거가 없어요.")
        dep = pd.read_csv(DA / "평가_출발일_도시별.csv", encoding="utf-8-sig").query("city == @city")
        st.markdown(f"**3박 출발일 1등의 실제 충족 일수** (2025년 '오늘' {dep.오늘수.iloc[0]}일 평균, 4일 중)")
        st.dataframe(dep.drop(columns=["city", "오늘수"]), hide_index=True)
    st.markdown("**12곳 합침 · 도시 관광 · 2025 Brier**")
    st.dataframe(pd.read_csv(DA / "평가_brier_12곳.csv", encoding="utf-8-sig"), hide_index=True)
    st.markdown("**검정** (부호검정 + 7일 묶음 부트스트랩, 미리 정한 대로 한 번)")
    st.dataframe(pd.read_csv(DA / "검정.csv", encoding="utf-8-sig"), hide_index=True)
    st.image(str(DA / "신뢰도_12곳.png"))
    st.caption("출처: 데이터분석팀 작업/2026-12-17_언제떠날까_12곳/ (run.py, 2026-12-17)")
    t = tables(city, purpose)[1]
    t = t.assign(예보판정=t.fc.map({1: "맞음", 0: "안 맞음"}), 분기=t.q.astype(str) + "분기",
                 실제충족률=(t.p * 100).round(0).astype(int).astype(str) + "%")
    st.markdown(f"**{name} · {purpose} 보정표** (2024-02-04～2024-12-31, ECMWF 예보 vs ERA5) — 예보가 '맞음/안 맞음'이라 했을 때 실제로 맞은 비율")
    st.dataframe(t.pivot_table(index=["lead", "예보판정"], columns="분기", values=["실제충족률", "n"], aggfunc="first"),
                 width="stretch")

with st.expander("기준"):
    st.markdown(f"**추천 점수** = (여행 날 조건 확률 합 + {recommend.EVENT_W} × 행사 날 조건 확률 합) × "
                f"(1 − {recommend.PRICE_W} × 항공권 부담)  \n"
                "항공권 부담 = 연휴·요일 기반 추정(한국 연휴 출발 1 · 금·토 출발 0.4 · 그 밖 0). 실시간 운임은 무료·키 없이 "
                "받을 수 있는 곳이 없어 수요가 몰리는 날로 대신해요. 색(✓△!)은 날씨만 봐요. "
                "수식은 코덱스·Gemini 검토를 거쳐 정함(계획비교_축제항공.md)")
    pref = pd.read_csv(extra.PREF, encoding="utf-8-sig")
    row = pref[pref.도시 == name].iloc[0]
    score = "없음(근거 약함 · 공통 규칙)" if pd.isna(crit["점수"]) else crit["점수"]
    st.markdown(f"- 이번 조건: **{cond_text(crit, purpose)}** (점수 {score})  \n"
                f"  근거: {md(crit['근거'])}")
    ev = core.events(city)
    if len(ev):
        st.markdown("**이벤트표** (선호표 계절이벤트 값으로 만듦 · 연도 '평년' = 매년 같은 날로 봄)")
        st.dataframe(ev.drop(columns="city").assign(근거=ev.근거.map(md)), hide_index=True)
    for col in ["추천월_공식", "우기", "태풍_열대저기압", "계절이벤트", "피할것"]:
        url = {"추천월_공식": "추천월_URL", "우기": "우기_URL", "태풍_열대저기압": "태풍_URL",
               "계절이벤트": "이벤트_URL", "피할것": "피할것_URL"}[col]
        st.markdown(f"- **{col}**: {md(row[col])}  \n  출처: {md(row[url])}")
    st.caption("출처: 조건 = 데이터분석팀 기준표.csv · 이벤트 = 이벤트표.csv · 나머지 = 자료조사팀 여행지선호표.csv (2026-12-17)")

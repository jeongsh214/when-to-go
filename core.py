"""조건 판정·기준·평년 확률·보정표·N박 합계. 12곳 × 목적(도시 관광/해변) — 기준은 데이터분석팀 기준표.csv.

🔒 잠금: 2025년(시험 기간)은 evaluate.py만 쓴다. 기준·평년·보정을 만드는 함수는 locked()로 날짜를 검사한다.
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
DATA = HERE / "data"
OUT = HERE / "outputs"
TEST_START = pd.Timestamp("2025-01-01")  # 이 날부터는 시험 기간
CLIM_YEARS = range(2015, 2025)           # 평년 확률·기준에 쓰는 해(2015~2024)
CALIB_END = "2024-12-31"                 # 보정표는 Previous Runs 2024-02-04~2024-12-31만
TEAM = HERE / "팀자료"  # 공개(배포) 묶음 안의 다른 팀 파일 복사본(배포준비.py가 만듦). 여기 PC에선 없음 → 원래 팀 폴더


def team_file(folder, name):
    """다른 팀 파일 위치(읽기만): 팀자료/ 복사본이 있으면 그것, 없으면 원래 팀 폴더."""
    return TEAM / name if (TEAM / name).exists() else HERE.parents[2] / folder / name


CRIT_TABLE = team_file("데이터분석팀/작업/2026-12-17_언제떠날까_12곳", "기준표.csv")  # 읽기만
OFFICIAL_MONTHS = {"osaka": [3, 4, 5, 9, 10, 11]}  # 여행지선호표.csv 추천월_공식 "3-5,9-11"(JNTO 일본 전체 안내)


def locked(df, col="date"):
    """기준·보정 만들기용 자료에 2025년 이후 날짜가 있으면 멈춘다."""
    assert pd.to_datetime(df[col]).max() < TEST_START, "🔒 2025년(시험 기간) 자료는 평가에서만 쓸 수 있어요"
    return df


# ---------- 자료 읽기 ----------
def load_era5(city, years):
    d = pd.concat(pd.read_csv(DATA / "era5" / f"{city}_{y}.csv", parse_dates=["date"]) for y in years)
    return d.rename(columns={"temperature_2m_max": "tmax"}).reset_index(drop=True)


def load_prev(city, years):
    return pd.concat(pd.read_csv(DATA / "prev" / f"{city}_{y}.csv", parse_dates=["date"]) for y in years
                     ).reset_index(drop=True)


# ---------- 조건 ----------
def good(df, crit):
    """하루 조건: 최고기온 lo~hi℃ 그리고 낮(09~21시) 강수합 < rain mm. 예보·ERA5 모두 같은 열 이름(tmax, day_rain)."""
    return (df["tmax"].between(crit["tmax_lo"], crit["tmax_hi"]) & (df["day_rain"] < crit["day_rain_lt"])).astype(int)


def make_criterion(era5, months):
    """기준 숫자를 2015~2024 ERA5와 공식 추천월로 간단히 고른다.

    방법: 후보(최저 10~20℃, 최고 22~32℃, 낮 강수 0.5/1/2/5mm 미만) 가운데
    '추천월 날의 충족 비율 − 나머지 달의 충족 비율'(Youden 지수와 같은 꼴)이 가장 큰 것.
    출발점: HCI:Urban(Scott 외 2016)도 쾌적 기온 + 비를 크게 본다. 정식 학습(여러 도시·로지스틱)은 다음 단계 데이터분석팀.
    오사카 결과(2026-12-17): 16~29℃, 낮 비 5mm 미만(점수 0.510). 비 기준은 후보 끝(5mm)에서 골라졌다 —
    비 기준을 느슨하게 할수록 점수가 조금씩 오른다(10mm 0.529, 비 조건 없음 0.547). 즉 '추천월 구분'만 보면
    비는 거의 도움이 안 된다. 여행자에게 비는 중요하므로(HCI:Urban) 5mm 상한을 일부러 둔 것. 다음 단계에서 다시 볼 것.
    """
    locked(era5)
    rec = era5["date"].dt.month.isin(months)
    best = None
    for lo in range(10, 21):
        for hi in range(22, 33):
            for r in (0.5, 1, 2, 5):
                c = dict(tmax_lo=lo, tmax_hi=hi, day_rain_lt=r)
                g = good(era5, c)
                score = g[rec].mean() - g[~rec].mean()
                if best is None or score > best[0] + 1e-12:
                    best = (score, c, g[rec].mean(), g[~rec].mean())
    score, c, a, b = best
    return dict(c, score=round(score, 4), rate_rec_months=round(a, 4), rate_other_months=round(b, 4),
                basis=f"ERA5 {min(CLIM_YEARS)}~{max(CLIM_YEARS)}, 공식 추천월 {months}")


# ---------- 이벤트 목적(벚꽃·눈·축제·행사) — 기획서 6-4: 하루 확률 = 기간 안이면 날씨 조건 확률, 밖이면 0 ----------
EVENTS = HERE / "이벤트표.csv"   # 선호표 계절이벤트 값으로 손으로 만든 표(출처 열 포함)
EVENT_PURPOSES = ("벚꽃", "눈", "축제·행사")
# 눈 목적 하루 조건: 真冬日(최고기온 0℃ 미만 = 하루 종일 영하라 쌓인 눈·눈 조각이 안 녹는 날). 기온 범위·비 조건은 안 씀.
# 근거: 일본 기상청 예보용어 '真冬日: 日最高気温が0℃未満の日' https://www.jma.go.jp/jma/kishou/know/yougo_hp/kion.html
SNOW = dict(tmax_lo=-99, tmax_hi=-0.1, day_rain_lt=1e9, 점수=float("nan"),
            근거="눈 목적: 真冬日(최고기온 0℃ 미만, 일본 기상청 예보용어) 하루 조건 + 이벤트표 기간. 출처 https://www.jma.go.jp/jma/kishou/know/yougo_hp/kion.html")


def base_purpose(purpose):
    return "도시 관광" if purpose in ("벚꽃", "축제·행사") else purpose


def events(city=None, purpose=None):
    t = pd.read_csv(EVENTS, encoding="utf-8-sig", dtype=str)
    if city:
        t = t[t.city == city]
    if purpose:
        t = t[t.목적 == purpose]
    return t.reset_index(drop=True)


def in_event(row, day):
    """그날이 이벤트 기간(첫날·끝날 포함) 안인가. 연도='평년'이면 매년 같은 월-일(12월→2월처럼 해를 넘겨도 됨)."""
    day = pd.Timestamp(day)
    s, e = (tuple(map(int, x.split("-"))) for x in (row["시작"], row["끝"]))
    if row["연도"] == "평년":
        md = (day.month, day.day)
        return s <= md <= e if s <= e else (md >= s or md <= e)
    y = int(row["연도"])
    start, end = pd.Timestamp(y, *s), pd.Timestamp(y, *e)
    if end < start:
        end = pd.Timestamp(y + 1, *e)
    return start <= day <= end


def event_names(city, dates, purpose=None):
    """날짜마다 그 도시 이벤트 이름('·'로 이음, 없으면 '')."""
    ev = events(city, purpose)
    return [" · ".join(r["이름"] for _, r in ev.iterrows() if in_event(r, d)) for d in dates]


def criteria():
    """데이터분석팀 기준표(17줄): city, purpose, tmax_lo, tmax_hi, day_rain_lt, 점수(빈 칸 = 근거 약함·공통 규칙), 근거."""
    return pd.read_csv(CRIT_TABLE, encoding="utf-8-sig")


def criterion(city="osaka", purpose="도시 관광"):
    """기준표에서 그 도시·목적 한 줄(dict). 옛 outputs/기준_osaka.json(make_criterion 결과)은 남겨 두되 안 씀 — 값은 같음(16~29℃, 5mm).
    이벤트 목적: 벚꽃·축제·행사 = 그 도시 '도시 관광' 줄 그대로, 눈 = SNOW(기온 범위·비 조건 없이 真冬日만)."""
    if purpose == "눈":
        return dict(SNOW, city=city, purpose="눈")
    purpose = base_purpose(purpose)
    t = criteria()
    r = t[(t.city == city) & (t.purpose == purpose)]
    assert len(r) == 1, f"기준표에 {city}·{purpose} 줄이 없어요"
    return r.iloc[0].to_dict()


def tables(city, purpose="도시 관광"):
    """(평년 확률표, 보정표)를 outputs/에 캐시. 2015~2024 ERA5 · 2024 Previous Runs만(🔒 locked). 기준표가 더 새로우면 다시 만든다."""
    purpose = base_purpose(purpose)  # 벚꽃·축제·행사는 도시 관광 표를 같이 씀
    crit = criterion(city, purpose)
    tag = f"{city}_{purpose.replace(' ', '')}"
    fc, ft = OUT / f"평년확률_{tag}.csv", OUT / f"보정표_{tag}.csv"
    if not (ft.exists() and ft.stat().st_mtime > CRIT_TABLE.stat().st_mtime):
        era5 = load_era5(city, CLIM_YEARS)
        prev24 = load_prev(city, [2024])
        OUT.mkdir(exist_ok=True)
        climatology(era5, crit).to_csv(fc)
        calibration(prev24[prev24.date <= CALIB_END], era5[era5.date.dt.year == 2024], crit).to_csv(ft, index=False)
    return pd.read_csv(fc, index_col="doy"), pd.read_csv(ft)


# ---------- (A) 평년 확률 ----------
def climatology(era5, crit, window=7):
    """하루 1~366(윤년 포함) 날짜마다, 과거 해의 같은 날짜 ±window일 안에서 조건을 맞춘 날의 비율과 표본 수."""
    locked(era5)
    g = good(era5, crit).to_numpy()
    doy = era5["date"].dt.day_of_year.to_numpy()
    rows = []
    for d in range(1, 367):
        dist = np.abs(doy - d)
        m = np.minimum(dist, 366 - dist) <= window
        rows.append((d, g[m].mean(), int(m.sum())))
    return pd.DataFrame(rows, columns=["doy", "p", "n"]).set_index("doy")


# ---------- (C) 보정표 ----------
def calibration(prev, era5, crit):
    """리드 1~7 × 예보 판정(0/1) × 분기 → 실제 충족률과 표본 수.
    확률은 (맞은 수+1)/(표본+2)로 살짝 당긴다: 표본이 적은 칸이 0%·100%로 튀지 않게(라플라스 보정)."""
    locked(prev)
    locked(era5)
    m = prev.assign(fc=good(prev, crit)).merge(era5.assign(obs=good(era5, crit))[["date", "obs"]], on="date")
    m["q"] = m["date"].dt.quarter
    t = m.groupby(["lead", "fc", "q"])["obs"].agg(k="sum", n="count").reset_index()
    t["p"] = (t["k"] + 1) / (t["n"] + 2)
    return t


def calib_lookup(table, lead, fc, q):
    """보정표에서 (확률, 표본 수). 칸이 비면 같은 리드·판정의 전체 비율."""
    r = table[(table.lead == lead) & (table.fc == fc) & (table.q == q)]
    if len(r):
        return float(r.p.iloc[0]), int(r.n.iloc[0])
    r = table[(table.lead == lead) & (table.fc == fc)]
    k, n = r.k.sum(), r.n.sum()
    return (k + 1) / (n + 2), int(n)


# ---------- N박 ----------
def trip_sum(p, start, nights):
    """N박 여행 = N+1일(도착일~떠나는 날). 하루 확률을 더한 '기대 충족 일수'. 날마다 독립이라고 가정(한계)."""
    return float(np.sum(p[start:start + nights + 1]))


def brier(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    return float(np.mean((p - y) ** 2))

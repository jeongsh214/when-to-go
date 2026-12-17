"""오늘 기준 날마다 '조건이 맞을 확률'과 N박 출발일 TOP5.

- 1~7일 뒤: Open-Meteo Forecast(ECMWF ifs025) 판정 → 보정표(2024년으로 만든 것)로 확률   [배지: 보정 예보]
- 8~14일 뒤: Open-Meteo Ensemble(ECMWF ifs025, 51개 멤버) 중 조건을 맞춘 멤버 비율       [배지: 앙상블(검증 안 됨)]
- 그 뒤: 평년 확률(2015~2024 같은 날짜 ±7일)                                              [배지: 평년]
실행 확인: python recommend.py [도시 영문] [목적]   예) python recommend.py bangkok "도시 관광"
"""
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd

import core
import fetch

FC_URL = "https://api.open-meteo.com/v1/forecast"
ENS_URL = "https://ensemble-api.open-meteo.com/v1/ensemble"


def _city(city):
    return next(fetch.cities().query("영문 == @city").itertuples())


def local_today(city, now=None):
    """그 도시 시간대(cities.csv)의 오늘 날짜. now = 시각(시간대 있는 datetime, 시험용)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    return now.astimezone(ZoneInfo(_city(city).시간대)).date()


def _hourly(url, c, days):
    j = fetch.get(url, dict(latitude=c.위도, longitude=c.경도, timezone=c.시간대, models="ecmwf_ifs025",
                            hourly="temperature_2m,precipitation", forecast_days=days), n_vars=2, days=days)
    h = pd.DataFrame(j["hourly"])
    h["time"] = pd.to_datetime(h["time"])
    return h


def _daily(h, t="temperature_2m", p="precipitation"):
    """시간값 → 날짜별 tmax, day_rain. 24시간이 다 있는 날만."""
    s = h[["time", t, p]].rename(columns={t: "temperature_2m", p: "precipitation"})
    s = s.assign(date=s["time"].dt.normalize())
    g = s.groupby("date")
    d = pd.DataFrame({"tmax": g["temperature_2m"].max()})
    d = d[g["temperature_2m"].count().eq(24) & g["precipitation"].count().eq(24)]
    return d.join(fetch.day_rain(s[["time", "precipitation"]]), how="inner")


def live(city):
    """그 도시 좌표(cities.csv)로 Forecast(9일)·Ensemble(15일) 시간값. 도시마다 HTTP 2번 — 앱이 1시간 캐시."""
    c = _city(city)
    return _hourly(FC_URL, c, 9), _hourly(ENS_URL, c, 15)


def daily_probs(city="osaka", purpose="도시 관광", today=None, horizon=120, raw=None):
    """날짜별 확률 표: date, lead, p, 출처, 표본, 이벤트. raw = live(city) 결과(없으면 평년만). today 없으면 현지 오늘.
    이벤트 목적(벚꽃·눈·축제·행사)은 그 목적 이벤트 기간 밖의 날 p = 0 (기획서 6-4). 이벤트 열은 목적과 상관없이 그 도시 이벤트 전부."""
    today = pd.Timestamp(today or local_today(city))
    crit = core.criterion(city, purpose)
    clim, table = core.tables(city, purpose)

    fc, ens = {}, {}
    if raw is not None:
        fh, eh = raw
        d = _daily(fh)
        fc = dict(zip(d.index, core.good(d, crit)))
        members = sorted(k.replace("temperature_2m", "") for k in eh if k.startswith("temperature_2m"))
        votes = [core.good(_daily(eh, "temperature_2m" + m, "precipitation" + m), crit) for m in members]
        v = pd.concat(votes, axis=1)
        ens = {k: (float(r.mean()), int(r.count())) for k, r in v.iterrows()}

    rows = []
    for lead in range(1, horizon + 1):
        day = today + pd.Timedelta(days=lead)
        if lead <= 7 and day in fc:
            p, n = core.calib_lookup(table, lead, int(fc[day]), day.quarter)
            src = "보정 예보"
        elif lead <= 14 and day in ens:
            p, n = ens[day]
            src = "앙상블(검증 안 됨)"
        else:
            p, n = float(clim.loc[day.day_of_year, "p"]), int(clim.loc[day.day_of_year, "n"])
            src = "평년"
        rows.append(dict(date=day, lead=lead, p=p, 출처=src, 표본=n))
    out = pd.DataFrame(rows)
    out["이벤트"] = core.event_names(city, out.date)
    if purpose in core.EVENT_PURPOSES:
        inside = [bool(x) for x in core.event_names(city, out.date, purpose)]
        out["p"] = out.p.where(inside, 0.0)
    return out


# 수식 검토(2026-12-18, 계획비교_축제항공.md): 코덱스 "행사 2배는 과함(날씨 49% 행사 날이 95% 날을 이김)·감점 10%로",
# Gemini "감점 50%로" → 행사 날 좋은 날 1.5배, 연휴 출발 최대 15% 감점(운임이 아니라 추정치라 중간값).
EVENT_W = 0.5   # 행사 날의 조건 확률에 더 얹는 비율
PRICE_W = 0.15  # 항공권 부담(연휴·요일 추정)이 점수를 깎는 최대 비율


def price_burden(dates, kr_days):
    """출발일마다 항공권 부담 0～1(추정 — 키 없이 받을 수 있는 실제 운임 자료가 없어서 수요가 몰리는 날로 대신).
    1 = 한국 연휴(토·일·한국 공휴일이 3일 이상 이어짐) 첫날 전날～끝 전날 출발(다들 떠나는 날),
    0.4 = 그 밖의 금·토 출발, 0 = 나머지. 화면에는 '연휴·요일 기반 추정'으로 표시. kr_days = 한국 공휴일 날짜들(Nager.Date KR)."""
    dates = pd.to_datetime(pd.Series(list(dates)))
    rest = set(pd.to_datetime(list(kr_days)))
    span = pd.date_range(dates.min() - pd.Timedelta(days=7), dates.max() + pd.Timedelta(days=7))
    peak, run = set(), []
    for d in [*span, None]:
        if d is not None and (d.weekday() >= 5 or d in rest):
            run.append(d)
            continue
        if len(run) >= 3:
            peak |= set(pd.date_range(run[0] - pd.Timedelta(days=1), run[-1] - pd.Timedelta(days=1)))
        run = []
    return [1.0 if d in peak else 0.4 if d.weekday() in (4, 5) else 0.0 for d in dates]


def top_departures(probs, nights=3, first=None, last=None, k=5, events=False, burden=None):
    """출발 가능 기간 [first, last] 안의 출발일마다 기대 충족 일수(N+1일 합). 큰 순서 TOP k.
    events=True(2026-12-18 대표 지시 '기간 안 행사 자동 반영'): 추천 점수 = 기대 충족 일수 + EVENT_W × 행사 날의 조건 확률 합
    (행사 날의 좋은 날은 1.5배로 침, 날씨 나쁜 행사 날은 점수 안 오름). 행사일수 = 여행 날 중 이벤트 열이 빈칸 아닌 날 수.
    burden = {출발일: 항공권 부담 0～1}(price_burden). 있으면 점수 = (위 점수) × (1 − PRICE_W × 부담)."""
    p = probs.reset_index(drop=True)
    first = pd.Timestamp(first) if first else p.date.min()
    last = pd.Timestamp(last) if last else p.date.max()
    ev = (p["이벤트"] != "").to_numpy() if events else None
    rows = []
    for i in range(len(p) - nights):
        if not (first <= p.date[i] <= last):
            continue
        part = p.iloc[i:i + nights + 1]
        s = core.trip_sum(p.p.to_numpy(), i, nights)
        bonus = EVENT_W * core.trip_sum(p.p.to_numpy() * ev, i, nights) if events else 0.0
        rows.append(dict(출발=p.date[i], 기대충족일수=s, 일수=nights + 1,
                         출처=" · ".join(f"{s_} {n}일" for s_, n in part["출처"].value_counts().items()),
                         최소표본=int(part["표본"].min()), 행사일수=int(ev[i:i + nights + 1].sum()) if events else 0,
                         가격부담=burden.get(p.date[i], 0.0) if burden else 0.0,
                         점수=(s + bonus) * (1 - PRICE_W * (burden.get(p.date[i], 0.0) if burden else 0.0))))
    return pd.DataFrame(rows).sort_values("점수", ascending=False, kind="stable").head(k).reset_index(drop=True)

if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    city = a[0] if a else "osaka"
    purpose = a[1] if len(a) > 1 else "도시 관광"
    pr = daily_probs(city, purpose, raw=live(city))
    print(pr.head(16).to_string(index=False))
    print(top_departures(pr).to_string())
    print("HTTP 요청", fetch.STATS["requests"], "번")

"""Open-Meteo에서 12곳 자료를 받아 data/에 저장한다. 파일이 이미 있으면 다시 부르지 않는다.

받는 것
- ERA5(Archive, models=era5) 2015-01-01~2025-12-31 일자료 + 시간별 강수(낮 강수 계산용) → data/era5/<도시>_<연도>.csv
- Previous Runs(ECMWF ifs025) 2024-02-04~2025-12-31, 1~7일 전 예보 시간값 → data/prev_raw/<도시>_<연도>.parquet
  → 현지 날짜별 일값으로 묶은 것 → data/prev/<도시>_<연도>.csv (lead 1~7 긴 표)
  ⚠ 근사: `<변수>_previous_dayN`은 "그 시각보다 N일 앞선 발표 회차"의 값이라, 하루 24시간이 서로 다른
    발표 회차(00/06/12/18 UTC 등)에서 섞여 나온다. 그래서 'N일 전 예보의 일값'은 정확히 한 회차의 일값이 아니다.

실행: python fetch.py   (끝에 HTTP 요청 수와 어림 호출 수를 출력)
"""
import time
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).parent
DATA = HERE / "data"
ERA5_URL = "https://archive-api.open-meteo.com/v1/archive"
PREV_URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
ERA5_DAILY = ["temperature_2m_max", "temperature_2m_min", "apparent_temperature_max", "precipitation_sum",
              "precipitation_hours", "relative_humidity_2m_mean", "wind_speed_10m_max", "cloud_cover_mean"]
PREV_VARS = ["temperature_2m", "apparent_temperature", "precipitation", "cloud_cover", "wind_speed_10m"]
LEADS = range(1, 8)
PREV_START = "2024-02-04"  # ECMWF IFS Previous Runs 시작일(기획서 5절, 오사카에서 2024-02-04부터 값이 차는 것 확인)
DAY_HOURS = range(9, 21)   # '낮' = 현지 09:00~20:59 (12시간)

STATS = {"requests": 0, "weight": 0.0}
_log = []  # (시각, 어림 호출 수)


def cities():
    return pd.read_csv(HERE / "cities.csv")


def _weight(n_vars, days):
    # Open-Meteo는 '변수 10개·2주'를 넘는 요청을 여러 번 호출로 센다(요금 안내의 분할 호출 규칙, 어림).
    return max(1.0, n_vars / 10) * max(1.0, days / 14)


def _pace(w, per_min=500, per_hour=4500):
    # 무료 한도(분 600·시간 5,000·하루 10,000)보다 조금 낮게 기다렸다 부른다.
    while True:
        now = time.time()
        m = sum(x for t, x in _log if now - t < 60)
        h = sum(x for t, x in _log if now - t < 3600)
        if m + w <= per_min and h + w <= per_hour:
            return
        time.sleep(5)


def get(url, params, n_vars, days, tries=5):
    w = _weight(n_vars, days)
    err = ""
    for i in range(tries):
        _pace(w)
        _log.append((time.time(), w))
        STATS["requests"] += 1
        STATS["weight"] += w
        try:
            r = requests.get(url, params=params, timeout=180)
            if r.status_code == 200:
                return r.json()
            err = f"{r.status_code} {r.text[:200]}"
        except requests.RequestException as e:
            err = str(e)
        wait = 120 * (i + 1) if "429" in err else 10 * (i + 1)
        print(f"  다시 시도 {i + 1}/{tries} ({wait}s 뒤): {err}")
        time.sleep(wait)
    raise RuntimeError(f"받기 실패: {url} {err}")


def day_rain(hourly):
    """시간별 강수(time, precipitation) → 날짜별 낮 강수합·낮 강수 시간(≥0.1mm). 24시간 다 있어야 값."""
    h = hourly.copy()
    h["date"] = h["time"].dt.normalize()
    day = h[h["time"].dt.hour.isin(DAY_HOURS)]
    g = day.groupby("date")["precipitation"]
    out = pd.DataFrame({"day_rain": g.sum(min_count=len(DAY_HOURS)),
                        "day_rain_hours": g.apply(lambda s: (s >= 0.1).sum() if s.notna().all() else float("nan"))})
    ok = day.groupby("date")["precipitation"].count() == len(DAY_HOURS)
    return out.loc[ok]


def fetch_era5(c, year):
    f = DATA / "era5" / f"{c.영문}_{year}.csv"
    if f.exists():
        return f
    days = 366 if year % 4 == 0 else 365
    j = get(ERA5_URL, dict(latitude=c.위도, longitude=c.경도, start_date=f"{year}-01-01", end_date=f"{year}-12-31",
                           timezone=c.시간대, models="era5", daily=",".join(ERA5_DAILY), hourly="precipitation"),
            n_vars=len(ERA5_DAILY) + 1, days=days)
    d = pd.DataFrame(j["daily"]).rename(columns={"time": "date"})
    d["date"] = pd.to_datetime(d["date"])
    h = pd.DataFrame(j["hourly"])
    h["time"] = pd.to_datetime(h["time"])
    d = d.merge(day_rain(h), left_on="date", right_index=True, how="left")
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(f, index=False)
    return f


def prev_daily(raw):
    """Previous Runs 시간값 → 날짜·리드별 일값. 그날 24시간이 다 있어야 남긴다."""
    raw = raw.copy()
    raw["date"] = raw["time"].dt.normalize()
    rows = []
    for n in LEADS:
        s = raw[["time", "date"] + [f"{v}_previous_day{n}" for v in PREV_VARS]].rename(
            columns={f"{v}_previous_day{n}": v for v in PREV_VARS})
        g = s.groupby("date")
        d = pd.DataFrame({
            "tmax": g["temperature_2m"].max(), "tmin": g["temperature_2m"].min(),
            "atmax": g["apparent_temperature"].max(), "rain": g["precipitation"].sum(min_count=24),
            "cloud_mean": g["cloud_cover"].mean(), "wind_max": g["wind_speed_10m"].max(),
        })
        full = g["temperature_2m"].count().eq(24) & g["precipitation"].count().eq(24)
        d = d[full].join(day_rain(s[["time", "precipitation"]]), how="inner")
        d["lead"] = n
        rows.append(d)
    return pd.concat(rows).reset_index().sort_values(["date", "lead"])


def fetch_prev(c, year):
    f = DATA / "prev" / f"{c.영문}_{year}.csv"
    if f.exists():
        return f
    start = PREV_START if year == 2024 else f"{year}-01-01"
    days = (pd.Timestamp(f"{year}-12-31") - pd.Timestamp(start)).days + 1
    hv = [f"{v}_previous_day{n}" for v in PREV_VARS for n in LEADS]
    j = get(PREV_URL, dict(latitude=c.위도, longitude=c.경도, start_date=start, end_date=f"{year}-12-31",
                           timezone=c.시간대, models="ecmwf_ifs025", hourly=",".join(hv)),
            n_vars=len(hv), days=days)
    raw = pd.DataFrame(j["hourly"])
    raw["time"] = pd.to_datetime(raw["time"])
    (DATA / "prev_raw").mkdir(parents=True, exist_ok=True)
    raw.to_parquet(DATA / "prev_raw" / f"{c.영문}_{year}.parquet", index=False)
    d = prev_daily(raw)
    f.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(f, index=False)
    return f


def main():
    cs = cities()
    cs = pd.concat([cs[cs.영문 == "osaka"], cs[cs.영문 != "osaka"]])  # 오사카 먼저
    for c in cs.itertuples():
        for y in range(2015, 2026):
            fetch_era5(c, y)
        for y in (2024, 2025):
            fetch_prev(c, y)
        print(f"{c.도시} 끝 · 지금까지 HTTP 요청 {STATS['requests']}번, 어림 호출 {STATS['weight']:.0f}번", flush=True)
    print(f"모두 끝. 이번 실행 HTTP 요청 {STATS['requests']}번, 어림 호출 {STATS['weight']:.0f}번(0이면 전부 캐시)")


if __name__ == "__main__":
    main()

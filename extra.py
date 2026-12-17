"""참고 정보 — 공휴일·참고 날씨·태풍 경고. 여기 값은 확률·순위·평가 숫자에 쓰지 않는다(보여 주기만).

- 공휴일: Nager.Date(키 없음) 2026·2027 → data/holidays/<나라>_<연도>.json 캐시. 빠진 것은 공휴일보충.csv(선호표 현지연휴 값).
- 참고 날씨: Open-Meteo Forecast(16일)·Marine(해변, 8일)·Air Quality(PM2.5, 5일). 예보 없는 날은 ERA5 2015~2024 같은 날짜 ±7일 평균('평년').
- 태풍: 태풍달.csv(선호표 태풍_열대저기압 값에서 고른 달) + 선호표 원문·출처.
API가 실패하면 그 정보만 '받지 못함'으로 두고 앱은 계속한다(한 번만 시도, 짧은 시간 제한).
"""
import json

import numpy as np
import pandas as pd
import requests

import core
import fetch

HOL = core.DATA / "holidays"
NAGER = "https://date.nager.at/api/v3/PublicHolidays/{y}/{cc}"
YEARS = (2026, 2027)
# Nager.Date 나라 코드. None = Nager 미지원(2026-12-17 AvailableCountries로 확인: TH·TW·GU 없음, 괌은 미국령이라 US 연방 공휴일)
COUNTRY = {"tokyo": "JP", "osaka": "JP", "fukuoka": "JP", "sapporo": "JP", "naha": "JP", "danang": "VN",
           "nhatrang": "VN", "bangkok": None, "cebu": "PH", "taipei": None, "guam": "US", "rome": "IT"}
PREF = core.team_file("자료조사팀/작업/2026-12-17_해외여행지", "여행지선호표.csv")  # 읽기만

FC_URL = "https://api.open-meteo.com/v1/forecast"
MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
# 화면 이름: (Forecast daily 변수, ERA5 열 — 평년 있으면)
DAILY = {"체감최고(℃)": ("apparent_temperature_max", "apparent_temperature_max"),
         "습도(%)": ("relative_humidity_2m_mean", "relative_humidity_2m_mean"),
         "자외선": ("uv_index_max", None),
         "최대풍속(km/h)": ("wind_speed_10m_max", "wind_speed_10m_max"),
         "구름(%)": ("cloud_cover_mean", "cloud_cover_mean")}
STATS = {"requests": 0}


def _get(url, params, timeout=20):
    """한 번만 부르고 실패하면 None(앱은 계속)."""
    STATS["requests"] += 1
    try:
        r = requests.get(url, params=params, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


# ---------- 공휴일 ----------
def nager(cc, year):
    """Nager.Date 공휴일 목록(global=True만). 캐시 파일 있으면 안 부름. 실패하면 None."""
    f = HOL / f"{cc}_{year}.json"
    if not f.exists():
        j = _get(NAGER.format(y=year, cc=cc), {})
        if j is None:
            return None
        HOL.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    return [h for h in json.loads(f.read_text(encoding="utf-8")) if h.get("global", True)]


def _supplement(city):
    t = pd.read_csv(core.HERE / "공휴일보충.csv", encoding="utf-8-sig", dtype=str)
    rows = []
    for r in t[t.city == city].itertuples():
        for y in (YEARS if r.연도 == "평년" else [int(r.연도)]):
            for d in pd.date_range(f"{y}-{r.시작}", f"{y}-{r.끝}"):
                rows.append(dict(date=d, 이름=r.이름, 구분="현지", 출처=r.출처))
    return rows


def holidays(city):
    """(표[date, 이름, 구분(현지/한국), 출처], 상태{현지, 한국}). 실패·미지원이면 상태에 적고 빈 채로 계속."""
    rows, state = [], {}
    for kind, cc in (("현지", COUNTRY[city]), ("한국", "KR")):
        if cc is None:
            state[kind] = "Nager.Date 미지원"
            continue
        got = [nager(cc, y) for y in YEARS]
        state[kind] = f"Nager.Date {cc}" if all(g is not None for g in got) else f"Nager.Date {cc} 받지 못함"
        for g in got:
            for h in g or []:
                rows.append(dict(date=pd.Timestamp(h["date"]), 이름=h["localName"], 구분=kind, 출처=f"Nager.Date {cc}"))
    sup = _supplement(city)
    if sup:
        state["현지"] += " + 선호표 보충"
        rows += sup
    if COUNTRY[city] is None and not sup:
        state["현지"] = "정보 없음(Nager.Date 미지원, 선호표 현지연휴에 날짜 없음)"
    t = pd.DataFrame(rows, columns=["date", "이름", "구분", "출처"])
    return t.drop_duplicates(["date", "구분"]).sort_values("date").reset_index(drop=True), state


def marks(dates, ev_names, hol, mine=None):
    """달력 기호: ★ 고른 목적의 이벤트 · ☆ 다른 목적 이벤트(흐리게, 이 목적 확률과 상관없음) · ◆ 현지 공휴일 · ● 한국 공휴일.
    mine = 날짜마다 고른 목적 이벤트 이름(None이면 ev_names를 모두 고른 목적으로 봄)."""
    loc = set(hol[hol.구분 == "현지"].date)
    kr = set(hol[hol.구분 == "한국"].date)
    mine = ev_names if mine is None else mine
    return ["".join(s for s, on in (("★", bool(m)), ("☆", bool(e) and not m), ("◆", d in loc), ("●", d in kr)) if on)
            for d, e, m in zip(pd.to_datetime(dates), ev_names, mine)]


# ---------- 참고 날씨 ----------
def is_beach(city):
    t = core.criteria()
    return bool(((t.city == city) & (t.purpose == "해변")).any())


def ref_live(city):
    """도시마다 HTTP 2~3번(Forecast·Air Quality, 해변이면 Marine). 실패한 것은 None."""
    c = next(fetch.cities().query("영문 == @city").itertuples())
    p = dict(latitude=c.위도, longitude=c.경도, timezone=c.시간대)
    out = {"예보": _get(FC_URL, dict(p, daily=",".join(v[0] for v in DAILY.values()), forecast_days=16)),
           "대기질": _get(AIR_URL, dict(p, hourly="pm2_5", forecast_days=5))}
    if is_beach(city):
        out["해양"] = _get(MARINE_URL, dict(p, daily="wave_height_max", hourly="sea_surface_temperature", forecast_days=8))
    return out


def ref_normals(city):
    """ERA5 2015~2024 같은 날짜 ±7일 평균(🔒 2025 안 씀). outputs/참고평년_<도시>.csv 캐시."""
    f = core.OUT / f"참고평년_{city}.csv"
    if f.exists():
        return pd.read_csv(f, index_col="doy")
    era5 = core.locked(core.load_era5(city, core.CLIM_YEARS))
    doy = era5["date"].dt.day_of_year.to_numpy()
    rows = []
    for d in range(1, 367):
        dist = np.abs(doy - d)
        m = np.minimum(dist, 366 - dist) <= 7
        rows.append({"doy": d, **{k: round(float(era5.loc[m, v[1]].mean()), 1) for k, v in DAILY.items() if v[1]}})
    t = pd.DataFrame(rows).set_index("doy")
    t.to_csv(f)
    return t


def _hourly_daily(j, var, how):
    if not j or "hourly" not in j:
        return {}
    h = pd.DataFrame(j["hourly"])
    h["date"] = pd.to_datetime(h["time"]).dt.normalize()
    s = h.groupby("date")[var].agg(how)
    return s.dropna().round(1).to_dict()


def reference(city, dates, raw):
    """날짜별 참고 날씨 표 + 상태. raw = ref_live 결과(None이면 전부 평년/없음)."""
    raw = raw or {}
    beach = is_beach(city)
    dates = pd.to_datetime(pd.Series(list(dates)))
    t = pd.DataFrame({"date": dates})
    fc = raw.get("예보")
    fd = pd.DataFrame(fc["daily"]).assign(date=lambda x: pd.to_datetime(x.time)).set_index("date") if fc else None
    norm = ref_normals(city)
    for k, (fv, ev) in DAILY.items():
        vals = []
        for d in dates:
            if fd is not None and d in fd.index and pd.notna(fd.loc[d, fv]):
                vals.append(fd.loc[d, fv])
            elif ev:
                vals.append(norm.loc[d.day_of_year, k])
            else:
                vals.append(np.nan)
        t[k] = vals
    src = ["예보" if fd is not None and d in fd.index else "평년" for d in dates]
    if beach:
        wave, m = {}, raw.get("해양")
        if m and "daily" in m:
            wave = pd.Series(m["daily"]["wave_height_max"], index=pd.to_datetime(m["daily"]["time"])).dropna().to_dict()
        sst = _hourly_daily(m, "sea_surface_temperature", "mean")
        t["파고(m)"] = [wave.get(d, np.nan) for d in dates]
        t["수온(℃)"] = [sst.get(d, np.nan) for d in dates]
    pm = _hourly_daily(raw.get("대기질"), "pm2_5", "mean")
    t["PM2.5(㎍/㎥)"] = [pm.get(d, np.nan) for d in dates]
    t["참고출처"] = src
    state = {"예보(체감·습도·자외선·풍속·구름)": "받음" if fc else "받지 못함(평년만)",
             "대기질(PM2.5)": "받음" if raw.get("대기질") else "받지 못함"}
    if beach:
        state["해양(파고·수온)"] = "받음" if raw.get("해양") else "받지 못함"
    return t, state


# ---------- 태풍 ----------
def typhoon(city):
    """(경고할 달 set, 선호표 원문, 출처 URL)."""
    t = pd.read_csv(core.HERE / "태풍달.csv", encoding="utf-8-sig", dtype=str).set_index("city")
    months = {int(m) for m in str(t.loc[city, "달"]).split(";") if m.strip().isdigit()}
    name = fetch.cities().set_index("영문").도시[city]
    pref = pd.read_csv(PREF, encoding="utf-8-sig").set_index("도시")
    url = pref.loc[name, "태풍_URL"]
    return months, str(pref.loc[name, "태풍_열대저기압"]), ("" if pd.isna(url) else str(url))

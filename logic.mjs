// 언제 떠날까 — 계산(파이썬 core.py·recommend.py·extra.py·landmarks.py를 그대로 옮김, 2026-12-18).
// 브라우저(app.mjs)와 Node 대조 시험(../대조_웹.mjs)이 같이 씀. 날짜는 모두 'YYYY-MM-DD' 글자(현지 날짜, 시간대 계산 없음).

export const FC_URL = "https://api.open-meteo.com/v1/forecast";
export const ENS_URL = "https://ensemble-api.open-meteo.com/v1/ensemble";
const AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality";
const MARINE_URL = "https://marine-api.open-meteo.com/v1/marine";
const DAY_HOURS = [9, 20];  // 낮 = 현지 09:00～20:59 (fetch.DAY_HOURS)

// ---------- 날짜 ----------
const D = (s) => new Date(s + "T00:00:00Z");
export const iso = (d) => d.toISOString().slice(0, 10);
export const addDays = (s, n) => { const d = D(s); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
export const weekday = (s) => (D(s).getUTCDay() + 6) % 7;  // 월 0 … 일 6 (pandas weekday)
export const doy = (s) => Math.round((D(s) - Date.UTC(+s.slice(0, 4), 0, 1)) / 864e5) + 1;
const quarter = (s) => Math.floor((+s.slice(5, 7) - 1) / 3) + 1;
export const month = (s) => +s.slice(5, 7);
export function localToday(tz, now = new Date()) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

// ---------- 조건 ----------
export const good = (d, c) => (d.tmax >= c.tmax_lo && d.tmax <= c.tmax_hi && d.rain < c.day_rain_lt ? 1 : 0);

/** 시간값 → {날짜: {tmax, rain}}. 24시간(기온·강수) 다 있는 날만. rain = 낮 12시간 강수합. (recommend._daily + fetch.day_rain) */
export function daily(h, t = "temperature_2m", p = "precipitation") {
  const g = {};
  h.time.forEach((tm, i) => {
    const day = tm.slice(0, 10), hr = +tm.slice(11, 13);
    const o = (g[day] ??= { nt: 0, np: 0, tmax: -Infinity, rain: 0 });
    const tv = h[t][i], pv = h[p][i];
    if (tv != null) { o.nt++; o.tmax = Math.max(o.tmax, tv); }
    if (pv != null) { o.np++; if (hr >= DAY_HOURS[0] && hr <= DAY_HOURS[1]) o.rain += pv; }
  });
  const out = {};
  for (const [k, o] of Object.entries(g)) if (o.nt === 24 && o.np === 24) out[k] = { tmax: o.tmax, rain: o.rain };
  return out;
}

export function calibLookup(table, lead, fc, q) {
  const r = table.find((x) => x.lead === lead && x.fc === fc && x.q === q);
  if (r) return [r.p, r.n];
  const rs = table.filter((x) => x.lead === lead && x.fc === fc);
  const k = rs.reduce((a, x) => a + x.k, 0), n = rs.reduce((a, x) => a + x.n, 0);
  return [(k + 1) / (n + 2), n];
}

// ---------- 행사 ----------
function inEvent(r, day) {
  const s = r.시작.split("-").map(Number), e = r.끝.split("-").map(Number);
  if (r.연도 === "평년") {
    const md = [month(day), +day.slice(8, 10)], le = (a, b) => a[0] < b[0] || (a[0] === b[0] && a[1] <= b[1]);
    return le(s, e) ? le(s, md) && le(md, e) : le(s, md) || le(md, e);
  }
  const y = +r.연도, pad = (n) => String(n).padStart(2, "0");
  const start = `${y}-${pad(s[0])}-${pad(s[1])}`;
  let end = `${y}-${pad(e[0])}-${pad(e[1])}`;
  if (end < start) end = `${y + 1}-${pad(e[0])}-${pad(e[1])}`;
  return start <= day && day <= end;
}
export const eventNames = (events, dates) => dates.map((d) => events.filter((r) => inEvent(r, d)).map((r) => r.이름).join(" · "));

// ---------- 날짜별 확률 (recommend.daily_probs) ----------
export function dailyProbs(c, today, raw = null, horizon = 120) {
  const crit = c.crit;
  const fc = {}, ens = {};
  if (raw) {
    for (const [d, v] of Object.entries(daily(raw.fc.hourly))) fc[d] = good(v, crit);
    const eh = raw.ens.hourly;
    const members = Object.keys(eh).filter((k) => k.startsWith("temperature_2m")).map((k) => k.replace("temperature_2m", "")).sort();
    const votes = {};
    for (const m of members)
      for (const [d, v] of Object.entries(daily(eh, "temperature_2m" + m, "precipitation" + m))) (votes[d] ??= []).push(good(v, crit));
    for (const [d, v] of Object.entries(votes)) ens[d] = [v.reduce((a, b) => a + b, 0) / v.length, v.length];
  }
  const out = [];
  for (let lead = 1; lead <= horizon; lead++) {
    const day = addDays(today, lead);
    let p, n, src;
    if (lead <= 7 && day in fc) { [p, n] = calibLookup(c.calib, lead, fc[day], quarter(day)); src = "보정 예보"; }
    else if (lead <= 14 && day in ens) { [p, n] = ens[day]; src = "앙상블(검증 안 됨)"; }
    else { p = c.clim.p[doy(day) - 1]; n = c.clim.n[doy(day) - 1]; src = "평년"; }
    out.push({ date: day, lead, p, 출처: src, 표본: n });
  }
  const ev = eventNames(c.events, out.map((r) => r.date));
  out.forEach((r, i) => (r.이벤트 = ev[i]));
  return out;
}

// ---------- 점수 (recommend.price_burden · top_departures) ----------
export function priceBurden(dates, krDays) {
  const rest = new Set(krDays);
  const lo = addDays(dates.reduce((a, b) => (a < b ? a : b)), -7), hi = addDays(dates.reduce((a, b) => (a > b ? a : b)), 7);
  const peak = new Set();
  let run = [];
  for (let d = lo; ; d = addDays(d, 1)) {
    const end = d > hi;
    if (!end && (weekday(d) >= 5 || rest.has(d))) { run.push(d); continue; }
    if (run.length >= 3) for (let x = addDays(run[0], -1); x <= addDays(run.at(-1), -1); x = addDays(x, 1)) peak.add(x);
    run = [];
    if (end) break;
  }
  return dates.map((d) => (peak.has(d) ? 1.0 : [4, 5].includes(weekday(d)) ? 0.4 : 0.0));
}

/** 출발할 수 있는 모든 날의 점수 풀이(달력 말풍선도 이것을 그대로 씀 — 순위와 숫자가 어긋나지 않게). */
export function scoreAll(p, nights, burden, EVENT_W, PRICE_W) {
  const rows = [];
  for (let i = 0; i < p.length - nights; i++) {
    const d = p[i].date;
    const part = p.slice(i, i + nights + 1);
    const s = part.reduce((a, r) => a + r.p, 0);
    const bonus = EVENT_W * part.reduce((a, r) => a + (r.이벤트 !== "" ? r.p : 0), 0);
    const b = burden[d] ?? 0;
    rows.push({ 출발: d, 기대충족일수: s, 일수: nights + 1, 행사일수: part.filter((r) => r.이벤트 !== "").length,
                행사가산: bonus, 가격부담: b, 점수: (s + bonus) * (1 - PRICE_W * b) });
  }
  return rows;
}

export function topDepartures(p, nights, first, last, k, burden, EVENT_W, PRICE_W) {
  return scoreAll(p, nights, burden, EVENT_W, PRICE_W).filter((r) => first <= r.출발 && r.출발 <= last)
    .sort((a, b) => b.점수 - a.점수).slice(0, k);  // 정렬은 안정(같은 점수면 이른 날 먼저 — pandas stable과 같음)
}

// ---------- 달력 기호 (extra.marks) ----------
export function marks(p, holidays) {
  const loc = new Set(holidays.filter((h) => h.구분 === "현지").map((h) => h.date));
  const kr = new Set(holidays.filter((h) => h.구분 === "한국").map((h) => h.date));
  return p.map((r) => (r.이벤트 ? "★" : "") + (loc.has(r.date) ? "◆" : "") + (kr.has(r.date) ? "●" : ""));
}

// ---------- 예보 받기 (브라우저) ----------
const q = (url, o) => url + "?" + new URLSearchParams(o).toString();
async function getJson(url, timeout = 20000) {
  const ac = new AbortController(), t = setTimeout(() => ac.abort(), timeout);
  try { const r = await fetch(url, { signal: ac.signal }); if (!r.ok) throw new Error(r.status); return await r.json(); }
  finally { clearTimeout(t); }
}
export function live(c) {  // recommend.live: Forecast 9일 · Ensemble 15일 (ECMWF ifs025 시간값)
  const base = { latitude: c.lat, longitude: c.lon, timezone: c.tz, models: "ecmwf_ifs025", hourly: "temperature_2m,precipitation" };
  return Promise.all([getJson(q(FC_URL, { ...base, forecast_days: 9 }), 60000), getJson(q(ENS_URL, { ...base, forecast_days: 15 }), 60000)])
    .then(([fc, ens]) => ({ fc, ens }));
}
const REF_DAILY = { "체감최고(℃)": "apparent_temperature_max", "습도(%)": "relative_humidity_2m_mean", "자외선": "uv_index_max",
                    "최대풍속(km/h)": "wind_speed_10m_max", "구름(%)": "cloud_cover_mean" };
export async function refLive(c) {  // extra.ref_live — 실패한 것은 null
  const p = { latitude: c.lat, longitude: c.lon, timezone: c.tz }, safe = (u) => getJson(u).catch(() => null);
  const [fc, air, sea] = await Promise.all([
    safe(q(FC_URL, { ...p, daily: Object.values(REF_DAILY).join(","), forecast_days: 16 })),
    safe(q(AIR_URL, { ...p, hourly: "pm2_5", forecast_days: 5 })),
    c.beach ? safe(q(MARINE_URL, { ...p, daily: "wave_height_max", hourly: "sea_surface_temperature", forecast_days: 8 })) : null]);
  return { fc, air, sea };
}
function hourlyMean(j, v) {
  if (!j?.hourly) return {};
  const g = {};
  j.hourly.time.forEach((t, i) => { const x = j.hourly[v][i]; if (x != null) (g[t.slice(0, 10)] ??= []).push(x); });
  return Object.fromEntries(Object.entries(g).map(([d, a]) => [d, Math.round((a.reduce((s, x) => s + x, 0) / a.length) * 10) / 10]));
}
/** extra.reference: 날짜별 참고 날씨(예보 없으면 평년). */
export function reference(c, dates, raw) {
  const fd = raw?.fc?.daily, idx = fd ? Object.fromEntries(fd.time.map((t, i) => [t, i])) : {};
  const norm = Object.fromEntries(c.refNormals.map((r) => [r.doy, r]));
  const pm = hourlyMean(raw?.air, "pm2_5"), sst = hourlyMean(raw?.sea, "sea_surface_temperature");
  const wave = raw?.sea?.daily ? Object.fromEntries(raw.sea.daily.time.map((t, i) => [t, raw.sea.daily.wave_height_max[i]])) : {};
  return dates.map((d) => {
    const r = { date: d };
    for (const [k, v] of Object.entries(REF_DAILY)) {
      const x = d in idx ? fd[v][idx[d]] : null;
      r[k] = x ?? norm[doy(d)]?.[k] ?? null;
    }
    if (c.beach) { r["파고(m)"] = wave[d] ?? null; r["수온(℃)"] = sst[d] ?? null; }
    r["PM2.5(㎍/㎥)"] = pm[d] ?? null;
    r.참고출처 = d in idx ? "예보" : "평년";
    return r;
  });
}

// ---------- 네온·효과 (landmarks.py) ----------
export function status(ratio) {
  if (ratio >= 0.8) return ["✓", "좋음", "#3DFFA2", "#3DFFA2"];
  if (ratio >= 0.5) return ["△", "보통", "#FFD54A", "#FFD54A"];
  return ["!", "아쉬움", "#FF5C7A", "#FF7A90"];
}
const DASH = { "보정 예보": "", "앙상블(검증 안 됨)": "12 7", "평년": "3 7" };
export const LINE_NAME = { "": "실선 = 모두 보정 예보", "12 7": "긴 점선 = 앙상블(검증 안 됨)이 섞임", "3 7": "짧은 점선 = 평년 확률이 섞임" };
export const dash = (srcs) => (srcs.includes("평년") ? DASH.평년 : srcs.includes("앙상블(검증 안 됨)") ? DASH["앙상블(검증 안 됨)"] : "");
const SEASON = { 3: "봄", 4: "봄", 5: "봄", 6: "여름", 7: "여름", 8: "여름", 9: "가을", 10: "가을", 11: "가을", 12: "겨울", 1: "겨울", 2: "겨울" };
const SEASON_COLOR = { 봄: "#FF8AD8", 여름: "#3DE8FF", 가을: "#FFA24A", 겨울: "#9FD8FF" };
export const season = (m) => [SEASON[m], SEASON_COLOR[SEASON[m]]];
const COLD = ["tokyo", "osaka", "fukuoka", "sapporo"];
const FX_WORDS = [["fireworks", ["불꽃"]], ["petals", ["벚꽃", "자쿠라", "매화", "철쭉", "튤립", "유채", "장미"]], ["snow", ["눈", "빙도", "스노"]],
                  ["leaves", ["단풍"]], ["lights", ["등불", "천등", "일루미네이션", "일루미나", "러이끄라통", "랜턴", "빛", "라이트", "카운트다운"]]];
export const FX_NAME = { petals: "꽃잎", snow: "눈", fireworks: "불꽃", lights: "불빛", rain: "비", leaves: "낙엽", sparkle: "반짝임" };
export function effect(city, m, events, ratio) {
  for (const [kind, words] of FX_WORDS) if (words.some((w) => events.includes(w))) return kind;
  if (COLD.includes(city) && SEASON[m] === "겨울") return "snow";
  if (ratio < 0.5) return "rain";
  return { 봄: "petals", 여름: "sparkle", 가을: "leaves", 겨울: "sparkle" }[SEASON[m]];
}
export function fx(kind, seed) {  // 위치·속도는 seed로 고정(파이썬과 난수는 다르지만 모양 규칙은 같음)
  let h = 2166136261;
  for (const ch of kind + seed) h = Math.imul(h ^ ch.charCodeAt(0), 16777619);
  const rnd = (a, b) => { h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909); return a + ((h >>> 0) / 4294967296) * (b - a); };
  const n = { rain: 46, snow: 34, petals: 22, leaves: 16, lights: 14, sparkle: 22, fireworks: 5 }[kind];
  const dur = { rain: [0.7, 1.1], snow: [7, 12], petals: [7, 11], leaves: [6, 10], lights: [7, 11], sparkle: [2.4, 4.5], fireworks: [2.6, 3.6] }[kind];
  let out = "";
  for (let i = 0; i < n; i++) {
    const d = rnd(...dur), top = ["sparkle", "fireworks"].includes(kind) ? `top:${rnd(6, 60).toFixed(0)}%;` : "";
    out += `<i style="left:${rnd(0, 98).toFixed(1)}%;${top}--s:${rnd(0.6, 1.3).toFixed(2)};animation-duration:${d.toFixed(2)}s;animation-delay:-${rnd(0, d).toFixed(2)}s"></i>`;
  }
  if (kind === "rain") for (let i = 0; i < 7; i++) out += `<b style="left:${rnd(5, 90).toFixed(0)}%;animation-delay:-${rnd(0, 1.6).toFixed(2)}s"></b>`;
  return `<div class="fx ${kind}" aria-hidden="true">${out}</div>`;
}

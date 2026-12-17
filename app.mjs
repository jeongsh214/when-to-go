// 언제 떠날까 — 화면(app.py를 그대로 옮김, 2026-12-18). 계산은 logic.mjs, 안 바뀌는 자료는 data/*.json(build_web.py).
import * as L from "./logic.mjs";

const $ = (id) => document.getElementById(id);
const WEEK = "월화수목금토일";
const BADGE = { "보정 예보": "🟢 보정 예보", "앙상블(검증 안 됨)": "🟡 앙상블(검증 안 됨)", "평년": "⚪ 평년" };
const MARK_COLOR = { "★": "#FFD54A", "◆": "#7DD3FC", "●": "#FDA4AF" };
const DAY_COLOR = { 5: "#93C5FD", 6: "#FDA4AF" };
const HOR = 120;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const link = (s) => esc(s).replace(/https?:\/\/[^\s;,)]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener">${u}</a>`);
const md_ = (d) => `${L.month(d)}/${+d.slice(8, 10)}`;
const pct = (x) => `${Math.round(x * 100)}%`;
const markHtml = (s) => [...s].map((ch) => `<span style="color:${MARK_COLOR[ch]}">${ch}</span>`).join("");
const range = (d, n) => Array.from({ length: n }, (_, i) => L.addDays(d, i));

/** 표 그리기: rows = [{열: 값}], wrap = 줄바꿈할 열들 */
function table(rows, cols = rows.length ? Object.keys(rows[0]) : [], wrap = []) {
  const f = (v) => (v == null ? "없음" : typeof v === "number" ? (Number.isInteger(v) ? v : v.toFixed(v < 1 ? 4 : 1)) : link(v));
  return `<div class="tw"><table class="t"><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>` +
    rows.map((r) => `<tr>${cols.map((c) => `<td${wrap.includes(c) ? ' class="wrapc"' : ""}>${f(r[c])}</td>`).join("")}</tr>`).join("") + "</table></div>";
}

// ---------- 자료 ----------
const common = await (await fetch("data/common.json")).json();
const cache = {};  // 도시 자료 · 예보(1시간)
const cityData = async (city) => (cache[city] ??= await (await fetch(`data/${city}.json`)).json());
async function forecast(c, key, get) {
  const k = `${key}_${c.city}`, hit = cache[k];
  if (hit && Date.now() - hit.t < 3600e3) return hit.v;
  const v = await get(c);
  cache[k] = { t: Date.now(), v };
  return v;
}

// ---------- 처음 도시: 주소 ?city= → 브라우저 기억 → 랜덤 ----------
const names = common.cities.map((c) => c.name);
const KEY = "언제떠날까_city";
const want = new URLSearchParams(location.search).get("city") || localStorage.getItem(KEY);
$("city").innerHTML = common.cities.map((c) => `<option value="${c.city}">${esc(c.name)}</option>`).join("");
$("city").value = common.cities[names.includes(want) ? names.indexOf(want) : Math.floor(Math.random() * names.length)].city;
$("nights").innerHTML = [1, 2, 3, 4, 5, 6, 7].map((n) => `<option value="${n}"${n === 3 ? " selected" : ""}>${n}박 ${n + 1}일</option>`).join("");

for (const [b, other] of [["tab1", "tab2"], ["tab2", "tab1"]])
  $(b).onclick = () => {
    $(b).setAttribute("aria-selected", "true"); $(other).setAttribute("aria-selected", "false");
    $(b === "tab1" ? "t1" : "t2").hidden = false; $(b === "tab1" ? "t2" : "t1").hidden = true;
  };

let resetRange = true, busy = 0;
$("city").onchange = () => { resetRange = true; run(); };
$("nights").onchange = () => { resetRange = true; run(); };
$("first").onchange = $("last").onchange = () => run();

async function run() {
  const my = ++busy;
  $("neon").classList.add("stale");  // 계산하는 동안 네온이 차례로 꺼짐
  const c = await cityData($("city").value);
  const nights = +$("nights").value, today = L.localToday(c.tz);
  history.replaceState(null, "", `?city=${encodeURIComponent(c.name)}`);
  localStorage.setItem(KEY, c.name);
  const lo = L.addDays(today, 1), hi = L.addDays(today, HOR - nights);
  for (const el of [$("first"), $("last")]) { el.min = lo; el.max = hi; }
  if (resetRange) { $("first").value = lo; $("last").value = L.addDays(today, 60); resetRange = false; }
  let first = $("first").value || lo, last = $("last").value || first;
  if (first < lo) first = lo; if (last > hi) last = hi; if (last < first) last = first;

  const warn = [];
  let raw = null;
  try { raw = await forecast(c, "live", L.live); }
  catch (e) { warn.push(`지금 예보를 못 받아서 평년 확률만 써요 (${esc(e.message || e)})`); }
  const refRaw = await forecast(c, "ref", L.refLive).catch(() => null);
  if (my !== busy) return;  // 그사이 다른 걸 골랐으면 버림
  const p = L.dailyProbs(c, today, raw, HOR);
  const marks = L.marks(p, c.holidays);
  p.forEach((r, i) => (r.기호 = marks[i]));
  const kr = c.holidays.filter((h) => h.구분 === "한국").map((h) => h.date);
  const bv = L.priceBurden(p.map((r) => r.date), kr), burden = Object.fromEntries(p.map((r, i) => [r.date, bv[i]]));
  const top = L.topDepartures(p, nights, first, last, 3, burden, common.EVENT_W, common.PRICE_W);
  if (!top.length) { $("warn").innerHTML = `<div class="warn">출발 가능 기간을 다시 골라 주세요.</div>`; $("neon").classList.remove("stale"); return; }
  render(c, p, top, nights, today, warn, refRaw);
  setTip(c, p, nights, first, last, burden);
}

function render(c, p, top, nights, today, warn, refRaw) {
  const by = Object.fromEntries(p.map((r) => [r.date, r]));
  const r0 = top[0], days0 = range(r0.출발, nights + 1), trip0 = days0.map((d) => by[d]).filter(Boolean);
  const ratio0 = r0.기대충족일수 / r0.일수;
  const [sym0, word0, line0, txt0] = L.status(ratio0);
  const [season0, scol0] = L.season(L.month(r0.출발));
  const fx0 = L.effect(c.city, L.month(r0.출발), trip0.map((r) => r.이벤트).join(" "), ratio0);
  const hol = (days, kind) => c.holidays.filter((h) => h.구분 === kind && days.includes(h.date)).map((h) => `${md_(h.date)} ${esc(h.이름)}`).join(" · ");
  const evText = (days) => {
    const n = [...new Set(days.flatMap((d) => (by[d]?.이벤트 || "").split(" · ")).filter(Boolean))].sort();
    return n.length ? ` <span style="color:#FFD54A">· ★ ${esc(n.join(" · "))}</span>` : "";
  };
  const fare = (b) => (!b ? "" : b >= 1 ? ' <span class="muted">· ✈ 한국 연휴 출발(항공권 비쌀 수 있음·추정)</span>' : ' <span class="muted">· ✈ 주말 출발</span>');

  $("today").textContent = `${c.name} 현지 오늘 ${today}(${WEEK[L.weekday(today)]})`;
  const weak = !String(c.crit.근거).startsWith("근거 약함") ? "" :  // 2026-12-18 대표 지시: 추천 바로 아래
    `<div class="warn">⚠ 근거 약함 — ${c.crit.점수 == null ? "공식 추천월이 없어 다른 곳 공통 규칙을 써요(이 도시로 검증 안 됨)" : "공식 출처끼리 추천월이 달라 근거가 약해요"}.</div>`;
  $("warn").innerHTML = warn.map((w) => `<div class="warn">${w}</div>`).join("");

  // ---------- 네온(맨 위, 탭을 바꿔도 그대로) ----------
  const d = L.dash(trip0.map((r) => r.출처));
  const alt = `${c.neon.land} 네온, ${sym0} ${word0}, 바닥선 ${L.LINE_NAME[d]}`;
  const glow = `filter:drop-shadow(0 0 3px ${scol0}) drop-shadow(0 0 10px ${scol0})`;
  const svg = (vb, shapes, ground, i, a) =>
    `<svg class="ly ly${i}" viewBox="${vb}" style="${glow}" ${a ? `role="img" aria-label="${esc(a)}"` : 'aria-hidden="true"'}>` +
    `<g fill="none" stroke="${scol0}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">${shapes.join("")}</g>` +
    (ground ? `<line x1="20" y1="278" x2="880" y2="278" stroke="${scol0}" stroke-width="3" stroke-linecap="round"${d ? ` stroke-dasharray="${d}"` : ""}/>` : "") + "</svg>";
  const neon = [["pc-only", "0 0 900 290"], ["ph-only", "250 0 450 290"]].map(([cls, vb]) =>
    `<div class="${cls}"><div class="lm">${c.neon.groups.map((g, i) => svg(vb, g, false, i, i === 0 ? alt : "")).join("")}${svg(vb, [], true, 6, "")}</div></div>`).join("");
  const el = $("neon");
  el.classList.remove("stale");
  el.innerHTML = L.fx(fx0, c.city) +
    `<div class="row"><span class="eyebrow" style="color:${scol0}">${c.city.toUpperCase()} · ${season0} · ${nights}박 ${nights + 1}일</span>` +
    `<span class="pill" style="border-color:${line0};color:${txt0};box-shadow:0 0 12px ${line0}66">${sym0} ${word0} · ${pct(ratio0)}</span></div>` +
    neon + `<div class="foot muted"><span>${esc(c.neon.land)} · ${L.FX_NAME[fx0]} 효과</span><span>${esc(c.neon.credit)}</span></div>`;

  // ---------- 추천 ----------
  const d0 = r0.출발;
  let h = `<div class="best"><div class="muted">1위</div><div class="big">${L.month(d0)}월 ${+d0.slice(8, 10)}일 (${WEEK[L.weekday(d0)]}) 출발</div>` +
    `<div class="line">${r0.일수}일 중 <b style="color:${txt0}">${r0.기대충족일수.toFixed(1)}일</b>이 좋은 날${evText(days0)}${fare(r0.가격부담)}</div></div>`;
  top.slice(1).forEach((r, i) => {
    const [s, , , tc] = L.status(r.기대충족일수 / r.일수);
    h += `<div class="rank"><div class="r1"><span><span class="muted">${i + 2}위</span> · ${md_(r.출발)} (${WEEK[L.weekday(r.출발)]}) 출발` +
      `${evText(range(r.출발, nights + 1))}${fare(r.가격부담)}</span><b style="color:${tc}">${s} ${r.기대충족일수.toFixed(1)}일</b></div></div>`;
  });
  h += weak;
  const hit0 = [...new Set(days0.map(L.month))].filter((m) => c.typhoon.months.includes(m)).sort((a, b) => a - b);
  if (hit0.length) h += `<p class="cap">⚠ 1위 여행이 태풍 시기(${hit0.join("·")}월)예요. 자세한 건 맨 아래 기준.</p>`;
  $("t1").innerHTML = h;

  // ---------- 달력 ----------
  const tripSet = new Set(days0), glowB = `border-color:${line0};box-shadow:0 0 14px ${line0}55`;
  const cell = (r) => { const [, , lc, tc] = L.status(r.p);
    return `<div style="color:${DAY_COLOR[L.weekday(r.date)] || "#CBD5E1"}">${md_(r.date)}</div><div class="v" style="color:${tc}">${pct(r.p)}</div>` +
      `<div class="bar"><i style="width:${pct(r.p)};background:${lc}"></i></div><div style="min-height:16px">${markHtml(r.기호)}</div>`; };
  let rows = "";
  for (let w = L.addDays(p[0].date, -L.weekday(p[0].date)); w <= p.at(-1).date; w = L.addDays(w, 7))
    rows += "<tr>" + range(w, 7).map((x) => (!by[x] ? '<td class="e"></td>' : `<td tabindex="0" data-d="${x}"${tripSet.has(x) ? ` style="border:2px solid;${glowB}"` : ""}>${cell(by[x])}</td>`)).join("") + "</tr>";
  const pc = `<div class="pc-only"><table class="cal"><tr>${[...WEEK].map((x, i) => `<th style="color:${DAY_COLOR[i] || "#CBD5E1"}">${x}</th>`).join("")}</tr>${rows}</table></div>`;
  const li = (r) => { const [, , lc, tc] = L.status(r.p);
    return `<div class="li" tabindex="0" data-d="${r.date}"><span style="color:${DAY_COLOR[L.weekday(r.date)] || "#E2E8F0"}">${md_(r.date)} ${WEEK[L.weekday(r.date)]}</span>` +
      `<div class="bar" style="margin:0;height:8px"><i style="height:8px;width:${pct(r.p)};background:${lc};box-shadow:0 0 6px ${lc}"></i></div>` +
      `<span style="font-weight:700;text-align:right;color:${tc}">${pct(r.p)}</span><span>${markHtml(r.기호)}</span></div>`; };
  let ph = "", mon = "", inTrip = false;
  for (const r of p) {
    if (tripSet.has(r.date) && !inTrip) {
      ph += `<div class="trip" style="${glowB}"><div style="font-size:12px;font-weight:700;color:${txt0};padding:2px 6px 6px">${sym0} 1위 여행 · ${md_(r0.출발)} 출발 ${nights}박</div>`;
      inTrip = true;
    } else if (inTrip && !tripSet.has(r.date)) { ph += "</div>"; inTrip = false; }
    if (r.date.slice(0, 7) !== mon && !inTrip) { mon = r.date.slice(0, 7); ph += `<div class="mh">${+mon.slice(0, 4)}년 ${L.month(r.date)}월</div>`; }
    ph += li(r);
  }
  if (inTrip) ph += "</div>";
  let cal = `<h3>달력 — 날마다 조건이 맞을 확률</h3>${pc}<div class="ph-only">${ph}</div>` +
    `<p class="cap">날짜 칸에 마우스를 올리거나 누르면 그날 점수에 들어간 요인이 보여요. 기호: ★ 행사 기간(추천 점수에 자동 반영 — 행사 날의 좋은 날은 1.5배로 셈) · ◆ 현지 공휴일 · ● 한국 공휴일 · 네온 테두리 = 1위 여행 날들. ` +
    `글자 색: ✓ 80% 이상 초록 · △ 50% 이상 노랑 · ! 50% 미만 빨강. 1～7일 뒤 = 보정 예보, 8～14일 뒤 = 앙상블(검증 안 됨), 그 뒤 = 평년(2015～2024 같은 날짜 ±7일)</p>` +
    `<p class="cap">공휴일: 현지 = ${esc(c.hstate.현지)} · 한국 = ${esc(c.hstate.한국)}</p>`;
  const refs = L.reference(c, p.slice(0, 21).map((r) => r.date), refRaw);
  const t21 = p.slice(0, 21).map((r, i) => ({ 날짜: md_(r.date), "며칠 뒤": r.lead, 확률: pct(r.p), 배지: BADGE[r.출처], 표본: r.표본, 이벤트: r.이벤트,
    공휴일: c.holidays.filter((x) => x.date === r.date).map((x) => (x.구분 === "현지" ? "◆" : "●") + x.이름).join(" · "),
    ...Object.fromEntries(Object.entries(refs[i]).filter(([k]) => k !== "date")) }));
  cal += `<details><summary>앞으로 21일 — 확률 + 참고 정보 표 (참고 정보는 확률·순위에 안 씀)</summary><div>${table(t21)}</div></details>`;
  const near = {};
  for (const r of p) if (r.이벤트) (near[r.이벤트] ??= []).push(r.date);
  if (Object.keys(near).length) {
    cal += `<p><b>120일 안의 행사</b> (★ 추천 점수에 자동 반영)</p>`;
    for (const [e, ds] of Object.entries(near).sort()) {
      const src = c.events.filter((x) => e.split(" · ").includes(x.이름)).map((x) => x.출처).join(" ; ");
      cal += `<p class="cap">★ ${esc(e)}: ${ds[0].slice(5).replace("-", "/")}～${ds.at(-1).slice(5).replace("-", "/")} · 출처 ${link(src)}</p>`;
    }
  }
  const hh = c.holidays.filter((x) => x.date >= p[0].date && x.date <= p.at(-1).date);
  if (hh.length) cal += `<p><b>120일 안의 공휴일</b></p>` + table(hh.map((x) => ({ 날짜: x.date, 구분: x.구분, 이름: x.이름, 출처: x.출처 })));
  $("t2").innerHTML = cal;

  // ---------- 근거 ----------
  let w = "";
  if (c.purpose === "해변") w += `<div class="warn">해변 목적은 2025 평가 안 함 — 데이터분석팀은 도시 관광만 2025년으로 시험했어요. 아래 12곳 표도 도시 관광 결과예요.</div>`;
  else {
    w += `<p><b>${esc(c.name)} · 2025년 시험(학습에 안 쓴 해) Brier 점수</b> — 낮을수록 좋음</p>` + table(c.eval.brier);
    const worse = c.eval.brier.filter((r) => r.C_보정예보 > r.A_평년).map((r) => r.리드);
    if (worse.length) w += `<div class="warn err">${esc(c.name)}: ${worse.join("·")}일 앞에서 보정 예보(C)가 평년(A)보다 못했어요. 이 도시에선 🟢 보정 예보 확률을 평년보다 더 믿을 근거가 없어요.</div>`;
    const dep = c.eval.dep[0];
    w += `<p><b>3박 출발일 1등의 실제 충족 일수</b> (2025년 '오늘' ${dep.오늘수}일 평균, 4일 중)</p>` + table(c.eval.dep.map(({ 오늘수, ...r }) => r));
  }
  w += `<p><b>12곳 합침 · 도시 관광 · 2025 Brier</b></p>` + table(common.brier12) +
    `<p><b>검정</b> (부호검정 + 7일 묶음 부트스트랩, 미리 정한 대로 한 번)</p>` + table(common.test) +
    `<img class="fig" src="신뢰도_12곳.png" alt="12곳 신뢰도 그림(예보 확률 대 실제 충족률)" loading="lazy">` +
    `<p class="cap">출처: 데이터분석팀 작업/2026-12-17_언제떠날까_12곳/ (run.py, 2026-12-17)</p>`;
  const cal1 = c.calib, qs = [1, 2, 3, 4], cr = [];
  for (const lead of [...new Set(cal1.map((r) => r.lead))])
    for (const fc of [0, 1]) {
      const row = { lead, 예보판정: fc ? "맞음" : "안 맞음" };
      for (const q of qs) { const x = cal1.find((r) => r.lead === lead && r.fc === fc && r.q === q); row[`실제충족률 ${q}분기`] = x ? pct(x.p) : null; }
      for (const q of qs) { const x = cal1.find((r) => r.lead === lead && r.fc === fc && r.q === q); row[`n ${q}분기`] = x ? x.n : null; }
      cr.push(row);
    }
  w += `<p><b>${esc(c.name)} · ${esc(c.purpose)} 보정표</b> (2024-02-04～2024-12-31, ECMWF 예보 vs ERA5) — 예보가 '맞음/안 맞음'이라 했을 때 실제로 맞은 비율</p>` + table(cr);
  $("why").lastElementChild.innerHTML = w;

  // ---------- 기준 ----------
  const k = c.crit, temp = k.tmax_lo > 0 ? `${k.tmax_lo}～${k.tmax_hi}℃` : `${k.tmax_hi}℃ 이하`;
  let g = `<p><b>추천 점수</b> = (여행 날 조건 확률 합 + ${common.EVENT_W} × 행사 날 조건 확률 합) × (1 − ${common.PRICE_W} × 항공권 부담)<br>` +
    "항공권 부담 = 연휴·요일 기반 추정(한국 연휴 출발 1 · 금·토 출발 0.4 · 그 밖 0). 실시간 운임은 무료·키 없이 받을 수 있는 곳이 없어 수요가 몰리는 날로 대신해요. " +
    "색(✓△!)은 날씨만 봐요. 수식은 코덱스·Gemini 검토를 거쳐 정함</p>" +
    `<ul><li>이번 조건: <b>최고기온 ${temp} 그리고 낮(09～21시) 비 ${k.day_rain_lt}mm 미만</b> (점수 ${k.점수 == null ? "없음(근거 약함 · 공통 규칙)" : k.점수})<br>근거: ${link(k.근거)}</li></ul>`;
  if (c.events.length) g += `<p><b>이벤트표</b> (연도 '평년' = 매년 같은 날로 봄)</p>` + table(c.events, ["목적", "이름", "시작", "끝", "연도", "근거", "출처"], ["근거", "출처"]);
  g += "<ul>" + Object.entries(c.pref).map(([kk, v]) => `<li><b>${esc(kk)}</b>: ${link(v.값)}<br>출처: ${link(v.출처)}</li>`).join("") + "</ul>" +
    `<p class="cap">출처: 조건 = 데이터분석팀 기준표.csv · 이벤트 = 이벤트표.csv · 나머지 = 자료조사팀 여행지선호표.csv (2026-12-17) · 자료 굽기 ${common.built}</p>`;
  $("rule").lastElementChild.innerHTML = g;
}

// ---------- 달력 말풍선: 그날 점수 요인(2026-12-18 대표 지시, 계획비교_달력요인.md) ----------
// PC = 마우스 올리면 칸 옆(누르면 고정), 핸드폰 = 누르면 화면 아래 상자. Esc·바깥 누르기·✕로 닫힘. 점수는 순위와 같은 scoreAll.
const tip = document.createElement("div");
tip.id = "tip"; tip.hidden = true; tip.setAttribute("role", "dialog"); tip.setAttribute("aria-label", "그날 점수 요인");
document.body.append(tip);
let tipHtml = () => "", pinned = null;
function setTip(c, p, nights, first, last, burden) {
  const by = Object.fromEntries(p.map((r) => [r.date, r]));
  const all = L.scoreAll(p, nights, burden, common.EVENT_W, common.PRICE_W), sc = Object.fromEntries(all.map((r) => [r.출발, r]));
  const rank = Object.fromEntries(all.filter((r) => first <= r.출발 && r.출발 <= last).sort((a, b) => b.점수 - a.점수).map((r, i) => [r.출발, i + 1]));
  const n2 = (x) => x.toFixed(2);
  tipHtml = (d) => {
    const r = by[d], s = sc[d], hol = c.holidays.filter((h) => h.date === d);
    const [sym, , , tc] = L.status(r.p);
    let h = `<button class="x" aria-label="닫기">✕</button><b>${md_(d)} (${WEEK[L.weekday(d)]})</b>` +
      `<div>날씨 조건 확률 <b style="color:${tc}">${sym} ${pct(r.p)}</b> · ${BADGE[r.출처]} · 표본 ${r.표본}</div>`;
    if (r.이벤트) h += `<div style="color:#FFD54A">★ ${esc(r.이벤트)}<br><span class="muted">행사 날 → 좋은 날 1.5배(+${common.EVENT_W}×${pct(r.p)} = +${n2(common.EVENT_W * r.p)}일)</span></div>`;
    for (const x of hol) h += `<div>${x.구분 === "현지" ? "◆ 현지" : "● 한국"} 공휴일: ${esc(x.이름)} <span class="muted">(확률엔 안 씀${x.구분 === "한국" ? " · 한국 연휴는 항공권 부담에 반영" : ""})</span></div>`;
    if (!s) return h + `<div class="muted sep">이날 출발하면 ${nights}박이 120일 범위를 넘어 계산 안 해요.</div>`;
    const fare = s.가격부담 >= 1 ? "한국 연휴 출발" : s.가격부담 > 0 ? "주말(금·토) 출발" : "없음";
    return h + `<div class="sep"><b>이날 출발 ${nights}박 ${nights + 1}일이면</b></div>` +
      `<div>좋은 날 합 ${n2(s.기대충족일수)}일 + 행사 가산 ${n2(s.행사가산)}</div>` +
      `<div>✈ 항공권 부담: ${fare}${s.가격부담 ? ` (×${n2(1 - common.PRICE_W * s.가격부담)})` : ""}</div>` +
      `<div>= 점수 <b>${n2(s.점수)}</b> · ${rank[d] ? `출발 가능 기간 안 ${rank[d]}위` : "출발 가능 기간 밖"}</div>`;
  };
  hideTip();
}
function showTip(el, pin) {
  tip.innerHTML = tipHtml(el.dataset.d);
  tip.hidden = false;
  pinned = pin ? el : null;
  if (matchMedia("(max-width:640px)").matches) { tip.style.left = tip.style.top = ""; return; }  // 핸드폰: CSS로 화면 아래
  const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
  const left = r.right + 8 + w < innerWidth ? r.right + 8 : Math.max(8, r.left - 8 - w);
  tip.style.left = left + scrollX + "px";
  tip.style.top = Math.min(Math.max(8, r.top), innerHeight - h - 8) + scrollY + "px";
}
function hideTip() { tip.hidden = true; pinned = null; }
const cellOf = (e) => e.target.closest?.("[data-d]");
$("t2").addEventListener("pointerover", (e) => { const el = cellOf(e); if (el && e.pointerType === "mouse" && !pinned) showTip(el, false); });
$("t2").addEventListener("pointerout", (e) => { const el = cellOf(e);
  if (el && e.pointerType === "mouse" && !pinned && !el.contains(e.relatedTarget)) hideTip(); });
$("t2").addEventListener("click", (e) => { const el = cellOf(e); if (el) pinned === el ? hideTip() : showTip(el, true); });
$("t2").addEventListener("focusin", (e) => { const el = cellOf(e); if (el && e.target.matches(":focus-visible")) showTip(el, false); });
$("t2").addEventListener("keydown", (e) => { const el = cellOf(e); if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); showTip(el, true); } });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !tip.hidden) { const back = pinned; hideTip(); back?.focus(); } });
document.addEventListener("click", (e) => { if (!tip.hidden && (e.target.closest(".x") || (!tip.contains(e.target) && !cellOf(e)))) hideTip(); });

run();

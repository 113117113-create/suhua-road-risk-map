"use strict";
(() => {
const $ = (s, r = document) => r.querySelector(s);
// 建立元素：文字一律用 textContent，試算表的內容不會變成程式碼
function el(tag, props = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null) continue;
    if (k === "on") for (const [n, f] of Object.entries(v)) e.addEventListener(n, f);
    else if (k === "css") Object.assign(e.style, v);
    else if (k in e && !k.startsWith("aria")) e[k] = v; else e.setAttribute(k, v);
  }
  e.append(...kids.filter(x => x != null)); return e;
}
const put = (e, ...kids) => e.replaceChildren(...kids.filter(x => x != null));
const ICON = {
  risk: '<path d="M3 17c4-9 8 3 14-14"/>',
  hazard: '<path d="M2 17h16L11 4z"/><path d="M10.5 9v3.5M10.5 14.6v.1"/>',
  camera: '<rect x="2.5" y="6" width="15" height="10" rx="2"/><circle cx="10" cy="11" r="2.6"/><path d="M7 6l1-2h4l1 2"/>',
  work: '<path d="M7.5 3h5L16 17H4zM3 17h14M6.3 8.5h7.4M5.2 13h9.6"/>',
  tunnel: '<path d="M3 17V10a7 7 0 0114 0v7M7 17v-6a3 3 0 016 0v6"/>',
  facility: '<circle cx="10" cy="10" r="7.5"/><path d="M10 6v5M10 13.6v.1"/>',
  service: '<rect x="3.500" y="3" width="8" height="14" rx="1"/><path d="M3 17h9M6 6.500h3M11.500 9h2v5a1.500 1.500 0 003 0V7.500L14 5"/>',
  med: '<path d="M7.500 3h5v4.500H17v5h-4.500V17h-5v-4.500H3v-5h4.500z"/>',
  help: '<path d="M10 2.500l6.500 2.300v4.700c0 4-2.700 6.700-6.500 8-3.800-1.300-6.500-4-6.500-8V4.800z"/>',
  wc: '<circle cx="6" cy="4" r="1.500"/><circle cx="14" cy="4" r="1.500"/><path d="M6 7.500v9M4 8v4M8 8v4M14 7.500L11.500 13h5zM14 13v3.500M10 3v14"/>',
  sight: '<path d="M2 16l5-8 4 5 2-3 5 6z"/><circle cx="14.5" cy="5" r="1.7"/>',
  event: '<path d="M10 2l2 5 5-1-3 4 3 4-5-1-2 5-2-5-5 1 3-4-3-4 5 1z"/>',
  mine: '<path d="M10 18s6-5.500 6-10A6 6 0 004 8c0 4.500 6 10 6 10z"/><circle cx="10" cy="8" r="2"/>'
};
const svg = t => `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[t]}</svg>`;
const TYPES = { risk: "事故路段", hazard: "落石坍方", work: "施工", camera: "測速", event: "重大事故", tunnel: "隧道", facility: "道路提醒", service: "沿線設施", sight: "景點", mine: "大家加的" };
const LEVELS = [[1, 2, "#eda58c", 4], [3, 5, "#dc6a45", 6], [6, 9, "#b5391a", 8], [10, 999, "#6f1a08", 10]];
const level = n => LEVELS.findIndex(l => n >= l[0] && n <= l[1]);
const PLACE = { "台9線": [[107, "蘇澳"], [112, "東澳隧道"], [117, "東澳到新澳隧道"], [121, "新澳隧道"], [128, "南澳"], [136, "觀音隧道"], [142, "谷風隧道"], [149, "和平"], [154, "中仁隧道"], [155, "和仁"], [158, "仁水隧道"], [161, "大清水"], [163, "匯德"], [999, "崇德"]],
  "台9丁線": [[14, "蘇澳到東澳"], [20, "東澳"], [32, "南澳"], [52, "觀音到澳花"], [58, "和平"], [999, "和中到和仁"]] };
const place = (road, km) => PLACE[road].find(p => km < p[0])[1];
const segName = s => `${s.road} ${s.km}K–${s.km + 1}K`;
const phone = matchMedia("(max-width:820px)"), calm = matchMedia("(prefers-reduced-motion:reduce)");
const today = new Date(Date.now() + 8 * 36e5).toISOString().slice(0, 10);      // 台灣日期
const S = { on: new Set(["risk", "hazard", "work", "event", "mine"]), tab: "risk", q: "", all: false, sel: null, mine: [], pick: false, from: null, groups: new Set(["mine", "work", "event"]) };
let segs, marks, meta, roads, map, sel;
const layers = {}, segLine = new Map(), pins = new Map();

const say = t => { $("#live").textContent = t; };
const load = async n => { const r = await fetch(`data/${n}.json`, { cache: "no-cache" }); if (!r.ok) throw Error(n); return r.json(); };
const workState = m => today < m.start ? `${+m.start.slice(5, 7)}/${+m.start.slice(8)} 開始` : today > m.end ? "公告期間已過" : "公告期間內";
const allMarks = () => marks.concat(S.mine);

// ---------- 地圖 ----------
function initMap() {
  const tile = (l, max) => L.tileLayer(`https://wmts.nlsc.gov.tw/wmts/${l}/default/GoogleMapsCompatible/{z}/{y}/{x}`, { maxZoom: 18, maxNativeZoom: max, attribution: '底圖 <a href="https://maps.nlsc.gov.tw/" target="_blank" rel="noopener">國土測繪中心</a>，道路 © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> 貢獻者' });
  const gray = tile("EMAP01", 18).setOpacity(.36), photo = tile("PHOTO2", 18);
  map = L.map("map", { layers: [gray], zoomControl: false, minZoom: 9, zoomSnap: .5, fadeAnimation: !calm.matches, zoomAnimation: !calm.matches });
  map.attributionControl.setPrefix(false);
  L.control.zoom({ position: "topright", zoomInTitle: "放大", zoomOutTitle: "縮小" }).addTo(map);
  for (const t in TYPES) layers[t] = L.layerGroup();
  const casing = L.layerGroup().addTo(map);
  for (const r in roads) { L.polyline(roads[r], { color: "#fff", weight: 7, interactive: false }).addTo(casing); L.polyline(roads[r], { color: "#77777c", weight: 2.5, interactive: false, dashArray: r === "台9丁線" ? "7 6" : null }).addTo(casing); }
  for (const s of [...segs].reverse()) {
    const [, , color, weight] = LEVELS[level(s.n)];
    const line = L.polyline(s.path, { color, weight, lineCap: "butt" }), hit = L.polyline(s.path, { color: "#000", opacity: 0, weight: 24 });
    hit.bindTooltip(`${segName(s)}，${s.n} 件`, { sticky: true }).on("click", () => S.pick || open(s.id));
    layers.risk.addLayer(line).addLayer(hit); segLine.set(s.id, line);
  }
  for (const [r, list] of Object.entries({ "台9線": [105, 110, 115, 120, 130, 140, 150, 160, 165], "台9丁線": [5, 10, 40, 50, 60] })) for (const k of list) {
    const p = kmPoint(r, k); if (p) L.marker(p, { interactive: false, keyboard: false, icon: L.divIcon({ className: "km", html: `${r.slice(0, -1)} ${k}K`, iconSize: null, iconAnchor: r === "台9線" ? [72, 8] : [-14, 8] }) }).addTo(casing);
  }
  drawPins(); for (const t of S.on) layers[t].addTo(map);
  const size = () => $("#map").classList.toggle("far", map.getZoom() < 12.5); map.on("zoomend", size);
  fit(false); size();
  map.on("click", e => { if (S.pick) picked(e.latlng); });
  $("#fit").onclick = () => fit(true);
  $("#base").onclick = e => { const on = map.hasLayer(gray); (on ? photo : gray).addTo(map); map.removeLayer(on ? gray : photo); e.currentTarget.textContent = on ? "一般地圖" : "衛星圖"; };
}
function kmPoint(road, k) { const s = segs.find(x => x.road === road && x.km === k); if (s) return s.path[0]; const b = segs.find(x => x.road === road && x.km === k - 1); return b ? b.path[b.path.length - 1] : null; }
function fit(anim) { const tight = !phone.matches && map.getSize().x < 620; map.fitBounds(L.latLngBounds(Object.values(roads).flat()), { paddingTopLeft: [24, phone.matches ? 60 : tight ? 156 : 72], paddingBottomRight: [24, phone.matches ? 122 : tight ? 136 : 40], animate: anim && !calm.matches }); }
function drawPins() {
  for (const t in TYPES) if (t !== "risk") layers[t].clearLayers();
  pins.clear();
  for (const m of allMarks()) {
    const c = L.marker([m.lat, m.lng], { title: `${TYPES[m.type]}：${m.name}`, alt: `${TYPES[m.type]}：${m.name}`, riseOnHover: true, icon: L.divIcon({ className: "", iconSize: [28, 28], html: `<span class="pin${m.type === "mine" ? " mine" : ""}">${svg(m.icon || m.type)}</span>` }) });
    c.on("click", e => S.pick ? picked(e.latlng) : open(m.id)); layers[m.type].addLayer(c); pins.set(m.id, c);
  }
}
function focusOn(item, isSeg) {
  if (sel) { map.removeLayer(sel); sel = null; }
  document.querySelectorAll(".pin.on").forEach(p => p.classList.remove("on"));
  if (!item) return;
  const t = isSeg ? "risk" : item.type;
  if (!S.on.has(t)) toggle(t, true);
  const path = item.path;
  if (path) sel = L.layerGroup([L.polyline(path, { color: "#fff", weight: 20, interactive: false }), L.polyline(path, { color: "#0066cc", weight: 14, interactive: false })]).addTo(map);
  if (isSeg) segLine.get(item.id).bringToFront(); else pins.get(item.id)?.getElement()?.firstChild.classList.add("on");
  const o = { animate: !calm.matches, duration: .5 };
  path ? map.fitBounds(L.latLngBounds(path), { maxZoom: 14, padding: [60, 90], ...o }) : map.setView([item.lat, item.lng], Math.max(map.getZoom(), 15), o);
}
function chips() {
  $("#chips").replaceChildren(...Object.keys(TYPES).filter(t => t !== "mine" || S.mine.length).map(t => {
    const b = el("button", { type: "button", "aria-pressed": S.on.has(t), on: { click: () => toggle(t) } }); b.innerHTML = svg(t); b.dataset.t = t; b.append(TYPES[t]); return b;
  }));
}
function toggle(t, on = !S.on.has(t)) { on ? S.on.add(t) : S.on.delete(t); on ? layers[t].addTo(map) : map.removeLayer(layers[t]); $(`#chips [data-t=${t}]`)?.setAttribute("aria-pressed", on); }

// ---------- 清單 ----------
function segRow(s, max) {
  return el("li", {}, el("button", { className: "row", type: "button", id: "r-" + s.id, on: { click: () => open(s.id) } },
    el("b", {}, segName(s)), el("small", {}, place(s.road, s.km) + (s.deaths ? `，${s.deaths} 人死亡` : "")),
    el("span", { className: "n" }, String(s.n), el("i", {}, "件")),
    el("span", { className: "bar", css: { width: s.n / max * 100 + "%", background: LEVELS[level(s.n)][2] } })));
}
function markRow(m) {
  const sub = m.type === "sight" ? m.desc.split("。")[0] + "。" : [m.type === "event" ? m.date.replace(/-/g, "/") : "", [m.road, m.km].filter(Boolean).join(" "), m.type === "work" ? workState(m) : ""].filter(Boolean).join("，");
  return el("li", {}, el("button", { className: "row" + (m.photo ? " has-photo" : ""), type: "button", id: "r-" + m.id, on: { click: () => open(m.id) } }, el("b", {}, m.name), el("small", {}, sub || m.desc),
    m.photo ? el("img", { src: `photos/small/${m.photo.file}`, alt: "", loading: "lazy", width: 72, height: 54 }) : null));
}
function find(q) {
  const t = q.trim().replace(/臺/g, "台").toLowerCase(), k = t.match(/^(台9丁?線?)?\s*(\d{1,3}(?:\.\d+)?)\s*k?(?:\+\d*)?$/);
  if (k) {
    const n = parseFloat(k[2]), okRoad = r => !k[1] || (k[1].includes("丁") === (r === "台9丁線"));
    return { s: segs.filter(s => okRoad(s.road) && s.km === Math.floor(n)), m: allMarks().filter(m => m.k != null && okRoad(m.road) && Math.abs(m.k - n) <= 1), k: true };
  }
  const has = x => t.split(/\s+/).every(w => x.toLowerCase().includes(w));
  return { s: segs.filter(s => has(segName(s) + place(s.road, s.km) + s.causes.map(c => c[0]).join())), m: allMarks().filter(m => has([m.name, m.road, m.km, m.desc, TYPES[m.type]].join(" "))) };
}
function view() {
  const v = $("#view"), max = segs[0].n;
  document.querySelectorAll("[role=tab]").forEach(b => { const on = b.id === "tab-" + S.tab; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; });
  v.setAttribute("aria-labelledby", "tab-" + S.tab);
  if (S.q.trim()) {
    const r = find(S.q); say(`找到 ${r.s.length} 個路段、${r.m.length} 個標記`);
    if (!r.s.length && !r.m.length) return put(v, el("p", { className: "note" }, r.k ? "這個里程沒有傷亡事故紀錄，附近也沒有標記。" : "找不到。可以試試地名，例如「東澳」，或里程，例如「117K」。"));
    return put(v, ...(r.s.length ? [el("h2", { className: "group" }, `路段 ${r.s.length}`), el("ul", {}, ...r.s.map(s => segRow(s, max)))] : []), ...(r.m.length ? [el("h2", { className: "group" }, `標記 ${r.m.length}`), el("ul", {}, ...r.m.map(markRow))] : []));
  }
  if (S.tab === "risk") {
    const list = S.all ? segs : segs.slice(0, 10);
    put(v, el("p", { className: "note" }, "每 1 公里算一段，依傷亡事故件數排序。件數多也可能是車多，不代表開過去一定危險。點一段看原因和時段。"), el("ol", {}, ...list.map(s => segRow(s, max))),
      el("button", { className: "more", type: "button", on: { click: () => { S.all = !S.all; view(); } } }, S.all ? "只看前 10 段" : `看全部 ${segs.length} 段`));
  } else if (S.tab === "marks") {
    const order = { event: (a, b) => b.date.localeCompare(a.date), sight: (a, b) => b.lat - a.lat, service: (a, b) => b.lat - a.lat };
    put(v, el("p", { className: "note" }, "點類別展開。同一類從蘇澳往花蓮排，重大事故從最近的開始。"), ...["mine", "event", "hazard", "work", "camera", "facility", "tunnel", "service", "sight"].map(t => {
      const l = allMarks().filter(m => m.type === t).sort(order[t] || ((a, b) => a.road.localeCompare(b.road) || (a.k ?? 999) - (b.k ?? 999))); if (!l.length) return null;
      const head = el("summary", {}, el("span", {}, TYPES[t]), el("span", { className: "count" }, String(l.length))), d = el("details", { className: "fold", open: S.groups.has(t) }, head, el("ul", {}, ...l.map(markRow)));
      d.addEventListener("toggle", () => d.open ? S.groups.add(t) : S.groups.delete(t)); return d; }));
  } else if (S.tab === "edit") editView(v); else aboutView(v);
}

// ---------- 詳細 ----------
const ext = (href, text) => el("a", { href, target: "_blank", rel: "noopener" }, text);
const list = rows => el("ul", { className: "list" }, ...rows.map(r => el("li", {}, el("span", {}, r[0]), el("span", {}, r[1]))));
function open(id, push = true) {
  const s = segs.find(x => x.id === id), m = !s && allMarks().find(x => x.id === id); if (!s && !m) return false;
  if (!S.sel) S.from = { id: document.activeElement?.id, top: $("#panel").scrollTop, y: scrollY };
  S.sel = id; if (push) history.replaceState(null, "", "#" + encodeURIComponent(id));
  const d = $("#detail"); put(d, el("button", { className: "back", type: "button", on: { click: close } }, "回到清單"), ...(s ? segDetail(s) : markDetail(m)));
  $("#home").hidden = $("#lead").hidden = true; d.hidden = false; focusOn(s || m, !!s);
  if (phone.matches) scrollTo({ top: 0, behavior: calm.matches ? "auto" : "smooth" }); else $("#panel").scrollTop = 0;
  const h = $("h2", d); h.tabIndex = -1; h.focus({ preventScroll: true }); return true;
}
function close() {
  S.sel = null; history.replaceState(null, "", location.pathname + location.search); $("#detail").hidden = true; $("#home").hidden = $("#lead").hidden = false; focusOn(null);
  const f = S.from || {}; $("#panel").scrollTop = f.top || 0; if (phone.matches) scrollTo(0, f.y || 0);
  ((f.id && document.getElementById(f.id)) || $("#q")).focus({ preventScroll: true });
}
function segDetail(s) {
  const ys = Object.keys(meta.by_year), top = Math.max(...ys.map(y => s.years[y] || 0));
  const near = allMarks().filter(m => m.road === s.road && m.k != null && m.k < s.km + 1 && (m.kEnd ?? m.k) >= s.km && m.type !== "sight");
  const known = s.causes.filter(c => !/尚未發現|不明原因/.test(c[0]));
  const rest = s.n - known.reduce((a, c) => a + c[1], 0);
  return [el("h2", {}, segName(s)),
    el("p", { className: "desc" }, `${place(s.road, s.km)}。五年來有 ${s.n} 件傷亡事故，${s.deaths ? `${s.deaths} 人死亡、` : ""}${s.injuries} 人受傷，在 ${segs.length} 段裡排第 ${s.rank}。`),
    el("h3", {}, "每年件數"),
    el("ul", { className: "years" }, ...ys.map(y => el("li", {}, el("b", {}, String(s.years[y] || 0)), el("span", { css: { height: (s.years[y] || 0) / top * 64 + "px" } }), y))),
    el("p", { className: "note" }, `${meta.last.slice(0, 4)} 年還沒滿一年。`),
    ...(known.length ? [el("h3", {}, "警方記錄的主要原因"), list([...known.map(c => [c[0], c[1] + " 件"]), ...(rest ? [["其他或原因不明", rest + " 件"]] : [])])] : []),
    el("h3", {}, "最常見的事故型態"), list(s.types.filter(t => t[0] !== "其他").map(t => [t[0], t[1] + " 件"])),
    el("h3", {}, "當時的情況"), list([["下雨或路面濕", s.wet + " 件"], ["晚上 6 點到清晨 6 點", s.dark + " 件"]]),
    ...(near.length ? [el("h3", {}, "這一段還有"), el("ul", {}, ...near.map(markRow))] : []),
    el("p", { className: "meta" }, `資料來源：警政署 A1、A2 交通事故資料，${meta.first} 到 ${meta.a2_until}。${s.conflict ? `其中 ${s.conflict} 件的座標和里程對不上，以警方記錄的里程為準。` : ""}`)];
}
function markDetail(m) {
  const sub = [TYPES[m.type], m.road, m.km].filter(Boolean).join("，");
  const p = m.photo;
  return [el("h2", {}, m.name), el("p", { className: "note" }, sub),
    p ? el("figure", { className: "photo" }, el("img", { src: `photos/${p.file}`, alt: `${m.name}的照片`, width: p.w, height: p.h }), el("figcaption", {}, "攝影：", ext(p.page, p.author), "，", ext(p.licurl, p.license), "，已縮小")) : null,
    el("p", { className: "desc" }, m.desc),
    m.type === "work" ? list([["公告期間", `${m.start} 到 ${m.end}`], ["今天", workState(m)]]) : null,
    el("p", { className: "meta" }, "資料來源：", m.url ? ext(m.url, m.source) : (m.source || "沒有填寫"), m.date ? `，${m.date}` : ""),
    m.type === "mine" ? el("p", { className: "meta" }, "這是大家加的標記，沒有經過官方確認。") : el("p", { className: "meta" }, m.where ? m.where : m.position === "推估" ? "位置是依里程或地標推估的，可能差幾百公尺。" : "位置是官方公布的座標。")];
}

// ---------- 一起編輯 ----------
const cfg = window.SUHUA_CONFIG || {}, sheetOk = /^[\w-]{20,}$/.test(cfg.sheetId || "");
const HEAD = ["類型", "名稱", "緯度", "經度", "說明", "來源", "日期"];
function editView(v) {
  put(v, el("h2", {}, "把你知道的危險路段加上地圖"),
    el("p", { className: "desc" }, sheetOk ? "標記放在一份共用的 Google 試算表。有編輯權的人改表格，地圖大約一分鐘後就會更新。" : "共用的 Google 試算表還沒有開放。現在可以先下載範本，把想加的地點記下來。"),
    el("ol", { className: "steps" }, el("li", {}, "在地圖上選位置，複製那一列資料。"), el("li", {}, sheetOk ? "貼到試算表最下面的空白列。" : "貼到範本最下面的空白列。"), el("li", {}, "補上名稱、說明和來源。")),
    el("button", { className: "primary", type: "button", on: { click: startPick } }, "在地圖上選位置"),
    sheetOk ? el("a", { className: "second primary-link", href: `https://docs.google.com/spreadsheets/d/${cfg.sheetId}/edit`, target: "_blank", rel: "noopener" }, "打開試算表") : el("a", { className: "second", href: "data/shared-map-template.csv", download: "蘇花地圖共編表格.csv" }, "下載表格範本"),
    el("h3", {}, S.mine.length ? `大家加的 ${S.mine.length}` : "大家加的"),
    S.mine.length ? el("ul", {}, ...S.mine.map(markRow)) : el("p", { className: "note" }, sheetOk ? "表格裡還沒有標記。" : "還沒有標記。"),
    S.badRows ? el("p", { className: "note" }, `有 ${S.badRows} 列缺名稱或座標不在蘇花範圍，沒有放上地圖。`) : null,
    sheetOk ? el("p", { className: "note" }, "表格是公開的，請不要填姓名、電話或車牌。") : null);
  v.querySelectorAll("a.second").forEach(a => { a.style.display = "inline-block"; a.style.textDecoration = "none"; });
}
function startPick() {
  S.pick = true; $("#map").style.cursor = "crosshair"; const p = $("#pick"); p.hidden = false;
  p.replaceChildren(el("p", {}, "點一下地圖上的位置。"), el("button", { type: "button", on: { click: endPick } }, "取消"));
  if (phone.matches) scrollTo(0, 0); say("點一下地圖上的位置"); $("button", p).focus({ preventScroll: true });
}
function endPick() { S.pick = false; $("#map").style.cursor = ""; $("#pick").hidden = true; if (S.dot) { map.removeLayer(S.dot); S.dot = null; } }
function picked(ll) {
  if (S.dot) map.removeLayer(S.dot);
  S.dot = L.circleMarker(ll, { radius: 9, color: "#fff", weight: 3, fillColor: "#0066cc", fillOpacity: 1, interactive: false }).addTo(map);
  const row = ["落石坍方", "", ll.lat.toFixed(6), ll.lng.toFixed(6), "", "實地觀察", today].join("\t"), p = $("#pick");
  const copy = el("button", { type: "button", on: { click: async () => {
    try { await navigator.clipboard.writeText(row); msg.textContent = "已複製。貼到試算表的空白列。"; }
    catch { const t = el("textarea", { value: row, readOnly: true }); p.append(t); t.select(); msg.textContent = "請按 Ctrl+C 複製下面這一列。"; }
    say(msg.textContent); } } }, "複製這一列");
  const msg = el("p", {}, `緯度 ${ll.lat.toFixed(5)}，經度 ${ll.lng.toFixed(5)}`);
  p.replaceChildren(msg, copy, el("button", { type: "button", on: { click: endPick } }, "完成"));
}
function parseCSV(t) {
  const out = [[""]]; let q = false;
  for (let i = 0; i < t.length; i++) {
    const c = t[i], r = out[out.length - 1];
    if (q) { if (c === '"') { if (t[i + 1] === '"') { r[r.length - 1] += '"'; i++; } else q = false; } else r[r.length - 1] += c; }
    else if (c === '"') q = true; else if (c === ",") r.push(""); else if (c === "\n") out.push([""]); else if (c !== "\r") r[r.length - 1] += c;
  }
  return out;
}
function readSheet(text) {
  const [h, ...rows] = parseCSV(text.replace(/^\uFEFF/, "")), ix = HEAD.map(n => h.findIndex(x => x.trim() === n)); if (ix[1] < 0 || ix[2] < 0 || ix[3] < 0) throw Error("表頭不符");
  let bad = 0; const list = [];
  rows.forEach((r, i) => {
    if (!r.some(x => x.trim())) return;
    const [type, name, la, ln, desc, src, date] = ix.map(k => (r[k] || "").trim().slice(0, 300)), lat = parseFloat(la), lng = parseFloat(ln);
    if (!name || !(lat > 24 && lat < 24.75 && lng > 121.4 && lng < 122)) { bad++; return; }
    const link = /^https:\/\/\S+$/.test(src) ? src : null;
    list.push({ id: "m-" + (i + 2), type: "mine", road: type || "其他", km: "", name, lat, lng, desc: desc || "沒有說明。", source: link ? new URL(link).hostname : src, url: link, date });
  });
  return { list: list.slice(0, 500), bad };
}
async function sync() {
  if (!sheetOk || document.hidden) return;
  try {
    const r = await fetch(`https://docs.google.com/spreadsheets/d/${cfg.sheetId}/gviz/tq?tqx=out:csv&headers=1`, { cache: "no-store" }); if (!r.ok) throw Error(r.status);
    const { list, bad } = readSheet(await r.text()), sig = JSON.stringify([list, bad]); if (sig === S.sig) return;
    S.sig = sig; S.mine = list; S.badRows = bad; drawPins(); chips();
    if (!S.sel) { const a = document.activeElement?.id; view(); if (a) document.getElementById(a)?.focus({ preventScroll: true }); }
  } catch (e) { console.info("共用表格暫時讀不到，地圖照常顯示。", e.message); }
}

// ---------- 說明 ----------
function aboutView(v) {
  const D = n => ext("https://data.gov.tw/dataset/" + n, "資料集 " + n);
  put(v, el("div", { className: "text" }, el("h2", {}, "數字怎麼來的"),
    el("p", {}, `警政署公開的 A1（24 小時內有人死亡）和 A2（有人受傷，或超過 24 小時才死亡）事故，從 ${meta.first} 到 ${meta.a2_until}。A2 是每月公布，最近幾週的件數可能還會增加。`),
    el("p", {}, "一件事故不管有幾輛車都只算一次。先看警方記錄的里程，沒有里程才用座標。"),
    el("p", {}, `有 ${meta.conflict} 件的座標和里程差超過 1 公里，這裡以里程為準。隧道裡的定位常常不準，也有幾十件被填成同一個座標。另有 ${meta.skipped["沒有里程，座標離道路超過 60 公尺"] || 0} 件找不到確切位置，沒有算進來。`),
    el("p", {}, "沒有每段的車流量，所以不能換算成「每輛車的風險」。只有財物損失的事故（A3）也不在內。"),
    el("h3", {}, "資料來源"),
    el("ul", {}, el("li", {}, "A1 事故 ", D(12818), "，A2 事故 ", D(13139)), el("li", {}, "歷年事故 ", D(161199), "、", D(167905), "、", D(172969), "、", D(177136)), el("li", {}, "測速點 ", D(7320), "，2026-12-31 下載"), el("li", {}, `落石、施工、重大事故：公路局公告、新聞和警政署資料，每個標記都附連結。施工公告 ${meta.workChecked} 查核，過期的自動收起來`), el("li", {}, "景點：交通部觀光署 ", D(7777), "，介紹經過改寫"), el("li", {}, "隧道洞口和沿線設施：© OpenStreetMap 貢獻者"), el("li", {}, "網友提醒：騎士遊記和環島攻略，是個人經驗，不是官方規定"), el("li", {}, "道路線形 © OpenStreetMap 貢獻者，ODbL 授權"), el("li", {}, "底圖：內政部國土測繪中心")),
    el("p", { className: "note" }, "政府資料依「政府資料開放授權條款第 1 版」使用。"),
    el("h3", {}, "照片授權"), el("p", {}, "景點照片來自維基共享資源，作者都以下列授權開放使用。照片只有縮小，清單裡的小圖另外裁成同樣比例；採 CC BY-SA 授權的照片，縮小後的版本也用同一個授權分享。"),
    el("ul", { className: "credits" }, ...marks.filter(m => m.photo).sort((a, b) => b.lat - a.lat).map(m => el("li", {}, m.name + "：", ext(m.photo.page, m.photo.author), "，", ext(m.photo.licurl, m.photo.license)))),
    el("h3", {}, "全部路段的數字"), el("p", {}, el("a", { href: "data/segments.csv", download: "" }, "下載表格（CSV）"))));
}

// ---------- 開始 ----------
async function start() {
  try { const [a, b, c] = await Promise.all([load("segments"), load("markers"), load("roads")]); segs = a.segments; meta = { ...a.meta, workChecked: b.meta.work_checked }; roads = c;
    marks = b.markers.filter(m => m.type !== "work" || today <= m.end); }      // 過期的施工自動收起來
  catch { $("#lead").textContent = "資料讀取失敗，請重新整理。"; $("#home").hidden = true; return; }
  for (const m of marks) if (m.km.includes("–")) { const e = m.km.split("–")[1].match(/(\d+)K\+(\d+)/); m.kEnd = +e[1] + e[2] / 1000; }
  const bike = meta.vehicles.find(x => x[0] === "機車")[1];
  $("#lead").textContent = `蘇澳到崇德，${meta.first.slice(0, 4)} 年到 ${meta.a2_until.slice(0, 4)} 年 ${+meta.a2_until.slice(5, 7)} 月初的傷亡事故，不是即時路況。至少 ${Math.floor(bike / meta.total * 100)}% 的事故有機車牽涉在內。`;
  $("#stats").append(...[["傷亡事故", meta.total], ["死亡", meta.deaths], ["受傷", meta.injuries]].map(([t, n]) => el("div", {}, el("dt", {}, t), el("dd", {}, String(n)))));
  $("#legend").innerHTML = '<p>五年來每公里的傷亡事故</p><ul><li><i class="l1"></i>1–2</li><li><i class="l2"></i>3–5</li><li><i class="l3"></i>6–9</li><li><i class="l4"></i>10 以上</li></ul><p class="key"><i class="dot"></i>其他標記，放大會顯示圖示</p>';
  initMap(); chips(); view();
  $("#q").addEventListener("input", e => { S.q = e.target.value; view(); });
  const tabs = [...document.querySelectorAll("[role=tab]")], go = b => { S.tab = b.id.slice(4); if (S.q) { S.q = ""; $("#q").value = ""; } view(); };
  tabs.forEach((b, i) => { b.onclick = () => go(b); b.onkeydown = e => { const n = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key]; if (n == null) return; e.preventDefault(); const t = tabs[(n + tabs.length) % tabs.length]; go(t); t.focus(); }; });
  addEventListener("keydown", e => { if (e.key === "Escape") S.pick ? endPick() : S.sel && close(); });
  addEventListener("hashchange", () => { const id = decodeURIComponent(location.hash.slice(1)); if (id && id !== S.sel) open(id, false); });
  phone.addEventListener("change", () => setTimeout(() => map.invalidateSize(), 100));
  await sync(); setInterval(sync, Math.max(30, cfg.refreshSeconds || 60) * 1000); document.addEventListener("visibilitychange", sync);
  const id = decodeURIComponent(location.hash.slice(1)); if (id) open(id, false);
}
start();
window.SUHUA_TEST = { parseCSV, readSheet };
})();

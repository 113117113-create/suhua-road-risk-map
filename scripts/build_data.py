"""從官方原始檔產生 data/*.json。
用法：python scripts/build_data.py <原始檔資料夾>
原始檔（下載網址見 README）：a1_now.csv、a2_*.zip（當年）、y111.zip～y114.zip（歷年）、speed.csv、roads.json、orig_rows.json
"""
import csv, glob, heapq, io, json, math, re, sys, zipfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KX, KY = 111320 * math.cos(math.radians(24.4)), 110900
RANGE = {"台9線": (103, 168), "台9丁線": (2, 64)}      # 蘇澳端到崇德端
KEEP_DIST, CONFLICT_KM = 60, 1.0

def dist(a, b): return math.hypot((a[0] - b[0]) * KY, (a[1] - b[1]) * KX)

# ---------- 道路里程軸 ----------
class Axis:
    """把 OpenStreetMap 路段接成一條線，再用公路監視器的里程點校正成公路里程。"""
    def __init__(self, ways, ref, start, end, control, extra=()):
        G, ends = defaultdict(list), set()
        for w in ways:
            refs, name = w["tags"].get("ref", "").split(";"), w["tags"].get("name", "")
            if "國道" in name: continue
            pen = 1 if ref in refs else 3 if {"9", "9丁"} & set(refs) or "舊蘇花" in name else None
            if pen is None: continue
            g = [tuple(p) for p in w["geometry"]]
            for a, b in zip(g, g[1:]):
                c = dist(a, b) * pen; G[a].append((b, c)); G[b].append((a, c))
            ends |= {g[0], g[-1]}
        ends = sorted(ends)
        for i, a in enumerate(ends):
            for b in ends[i + 1:]:
                c = dist(a, b)
                if c < 600: G[a].append((b, c * 8 + 20)); G[b].append((a, c * 8 + 20))
        s, t = (min(G, key=lambda p: dist(p, q)) for q in (start, end))
        D, prev, q = {s: 0}, {}, [(0, s)]
        while q:
            c, u = heapq.heappop(q)
            if u == t: break
            if c > D[u]: continue
            for v, w in G[u]:
                if c + w < D.get(v, 9e9): D[v] = c + w; prev[v] = u; heapq.heappush(q, (c + w, v))
        p = [t]
        while p[-1] != s: p.append(prev[p[-1]])
        self.p = p[::-1]; ch = [0]
        for a, b in zip(self.p, self.p[1:]): ch.append(ch[-1] + dist(a, b) / 1000)
        self.ch = ch
        cal = sorted([(self._proj((la, lo), ch)[1], k) for k, la, lo in control] + list(extra))
        self.km = [self._cal(c, cal) for c in ch]
    @staticmethod
    def _cal(c, cal):
        off = [(x, k - x) for x, k in cal]
        if c <= off[0][0]: return c + off[0][1]
        for (x0, o0), (x1, o1) in zip(off, off[1:]):
            if c <= x1: return c + o0 + (o1 - o0) * (c - x0) / max(x1 - x0, 1e-9)
        return c + off[-1][1]
    def _proj(self, q, val=None):
        val = val or self.km; best = (9e9, 0, None)
        for i in range(len(self.p) - 1):
            a, b = self.p[i], self.p[i + 1]
            ax, ay, bx, by = (a[1]-q[1])*KX, (a[0]-q[0])*KY, (b[1]-q[1])*KX, (b[0]-q[0])*KY
            dx, dy = bx - ax, by - ay; L = dx*dx + dy*dy
            t = 0 if not L else max(0, min(1, -(ax*dx + ay*dy) / L))
            d = math.hypot(ax + t*dx, ay + t*dy)
            if d < best[0]: best = (d, val[i] + t*(val[i+1]-val[i]), (a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1])))
        return best
    def locate(self, lat, lng): return self._proj((lat, lng))
    def at(self, km):
        for i in range(len(self.km) - 1):
            if self.km[i] <= km <= self.km[i+1]:
                t = (km - self.km[i]) / max(self.km[i+1] - self.km[i], 1e-9); a, b = self.p[i], self.p[i+1]
                return [round(a[0]+t*(b[0]-a[0]), 6), round(a[1]+t*(b[1]-a[1]), 6)]
        return None
    def part(self, k0, k1):
        mid = [[round(p[0], 6), round(p[1], 6)] for p, k in zip(self.p, self.km) if k0 < k < k1]
        return [x for x in [self.at(k0), *mid, self.at(k1)] if x]

# ---------- 讀原始檔 ----------
def read_one(job):
    f, n = job
    fh = open(f, "rb") if f.endswith(".csv") else zipfile.ZipFile(f).open(n)
    out, last = [], ""
    for r in csv.DictReader(io.TextIOWrapper(fh, "utf-8-sig", errors="replace")):
        if r.get("當事者順位") != "1": continue           # 一件事故有多列（每位當事者一列），只取第一列
        last = max(last, r["發生日期"])
        try: y, x = float(r["緯度"]), float(r["經度"])
        except (ValueError, TypeError): y = x = 0
        place = r["發生地點"].replace("臺", "台").replace(" ", "")
        near = 24.1 < y < 24.65 and 121.55 < x < 121.95
        named = re.search(r"(蘇澳鎮|南澳鄉|秀林鄉|新城鄉).*(台9(線|丁)|蘇花)", place)
        # 警方有些事故的座標填成範圍外的同一個點，文字里程才是對的，所以有里程就留下
        if named and (near or not y or text_km(place) is not None):
            m = re.search(r"死亡(\d+);受傷(\d+)", r["死亡受傷人數"])
            out.append(dict(place=place, lat=y, lng=x, date=r["發生日期"], time=r["發生時間"].zfill(6)[:4], cls=r["事故類別名稱"],
                            deaths=int(m[1]), injuries=int(m[2]), cause=r["肇因研判子類別名稱-主要"], type=r["事故類型及型態子類別名稱"],
                            vehicle=r["當事者區分-類別-大類別名稱-車種"], weather=r["天候名稱"], surface=r["路面狀況-路面狀態名稱"]))
    return out, last

def text_km(s):
    m = re.search(r"台9丁?線?(\d+(?:\.\d+)?)公里(?:(\d+(?:\.\d+)?)公尺)?", s)
    return float(m[1]) + (float(m[2]) / 1000 if m[2] else 0) if m else None

def main(raw):
    ways = json.load(open(raw / "roads.json", encoding="utf8"))
    orig = json.load(open(raw / "orig_rows.json", encoding="utf8"))["referenceRows"]
    ctl = {"台9線": [], "台9丁線": []}
    for r in orig:                                         # 校正點：公路監視器公布的里程與座標
        m = re.match(r"(\d+)K\+(\d+)", r["km"] or "")
        if r["type"] == "tunnel" and m and "推估" not in r["name"] and r["id"] != "tunnel-heren":
            ctl[r["road"]].append((int(m[1]) + int(m[2]) / 1000, r["lat"], r["lng"]))
    ctl["台9丁線"] += [(43.49, 24.369555, 121.779183), (44.18, 24.36662, 121.77495)]
    # 台9丁線北段沒有監視器點：用警方里程與座標相符的事故，取每 2 公里的中位偏差（沿線距離, 里程）
    extra = [(1.05, 3), (3.0, 5), (6.95, 9), (8.91, 11), (10.9, 13), (12.8, 15), (26.62, 29), (38.58, 41)]
    AX = {"台9線": Axis(ways, "9", (24.6155, 121.8213), (24.13, 121.643), ctl["台9線"]),
          "台9丁線": Axis(ways, "9丁", (24.596, 121.8545), (24.2203, 121.6895), ctl["台9丁線"], extra)}

    # ---------- 事故 ----------
    jobs = [(str(raw / "a1_now.csv"), "")]
    for f in sorted(glob.glob(str(raw / "*.zip"))):
        jobs += [(f, n) for n in zipfile.ZipFile(f).namelist() if "交通事故" in n or "NPA_TMA" in n]
    with ProcessPoolExecutor(6) as ex: res = list(ex.map(read_one, jobs))
    rows = [r for o, _ in res for r in o]
    last_a1, last_a2 = res[0][1], max(l for (f, n), (_, l) in zip(jobs, res) if "NPA_TMA2" in n)
    out, skip, seen = [], Counter(), set()
    for r in rows:
        road = "台9丁線" if "台9丁" in r["place"] else "台9線" if "台9線" in r["place"] else None
        k = text_km(r["place"]) if road else None
        loc = {n: a.locate(r["lat"], r["lng"]) for n, a in AX.items()} if r["lat"] else {}
        if not road:
            if not loc: skip["沒有里程也沒有座標"] += 1; continue
            road = min(loc, key=lambda n: loc[n][0])
        g = loc.get(road, (9e9, 0, None)); lo, hi = RANGE[road]
        if k is not None: km, basis = k, "里程" if g[0] < 9e9 and abs(g[1] - k) <= CONFLICT_KM else "里程（與座標不一致）"
        elif g[0] <= KEEP_DIST: km, basis = g[1], "座標"
        else: skip["沒有里程，座標離道路超過 60 公尺"] += 1; continue
        if not lo <= km < hi: skip["不在蘇澳到崇德範圍"] += 1; continue
        pt = AX[road].at(km)
        if road == "台9丁線":                              # 南澳一帶兩線共用路面，併入台9線
            d9 = AX["台9線"].locate(*pt)
            if d9[0] < 15 and lo + 1 < km < 40 and 103 <= d9[1] < 168: road, km = "台9線", d9[1]
        km = round(km, 3); key = (r["date"], r["time"], road, km)
        if key in seen: skip["重複"] += 1; continue
        seen.add(key)
        rain = "雨" in r["weather"] or r["surface"] in ("濕潤", "泥濘")
        out.append(dict(road=road, km=km, lat=pt[0], lng=pt[1], date=f'{r["date"][:4]}-{r["date"][4:6]}-{r["date"][6:]}', time=r["time"][:2] + ":" + r["time"][2:],
                        cls=r["cls"], deaths=r["deaths"], injuries=r["injuries"], cause=r["cause"], type=r["type"], vehicle=r["vehicle"],
                        wet=rain, dark=not "06" <= r["time"][:2] < "18", basis=basis))
    out.sort(key=lambda a: (a["road"], a["km"], a["date"]))
    groups = defaultdict(list)
    for a in out: groups[(a["road"], int(a["km"]))].append(a)
    segs = []
    for (road, k), v in groups.items():
        segs.append(dict(id=("9d" if "丁" in road else "9") + f"-{k}", road=road, km=k, n=len(v), a1=sum(a["cls"] == "A1" for a in v),
            deaths=sum(a["deaths"] for a in v), injuries=sum(a["injuries"] for a in v), years=dict(sorted(Counter(a["date"][:4] for a in v).items())),
            causes=Counter(a["cause"] for a in v).most_common(3), types=Counter(a["type"] for a in v).most_common(3),
            wet=sum(a["wet"] for a in v), dark=sum(a["dark"] for a in v), conflict=sum("不一致" in a["basis"] for a in v), path=AX[road].part(k, k + 1)))
    segs.sort(key=lambda s: (-s["n"], -s["deaths"], -s["injuries"], s["id"]))
    for i, s in enumerate(segs): s["rank"] = i + 1
    f = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"
    meta = dict(total=len(out), deaths=sum(a["deaths"] for a in out), injuries=sum(a["injuries"] for a in out), first=min(a["date"] for a in out),
                last=max(a["date"] for a in out), a1_until=f(last_a1), a2_until=f(last_a2), skipped=dict(skip),
                by_year=dict(sorted(Counter(a["date"][:4] for a in out).items())), causes=Counter(a["cause"] for a in out).most_common(8),
                types=Counter(a["type"] for a in out).most_common(8), hours=[sum(int(a["time"][:2]) == h for a in out) for h in range(24)],
                vehicles=Counter(a["vehicle"] for a in out).most_common(6), wet=sum(a["wet"] for a in out), conflict=sum("不一致" in a["basis"] for a in out))
    (ROOT / "data").mkdir(exist_ok=True)
    def save(n, o): (ROOT / "data" / n).write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")), "utf-8", newline="\n")
    save("segments.json", dict(meta=meta, segments=segs)); save("accidents.json", dict(accidents=out))
    with open(ROOT / "data" / "segments.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh); w.writerow(["排名", "道路", "起點里程", "終點里程", "件數", "死亡", "受傷", *sorted(meta["by_year"]), "雨天或濕路面", "晚上6點到清晨6點", "最多的原因"])
        for s in segs: w.writerow([s["rank"], s["road"], s["km"], s["km"] + 1, s["n"], s["deaths"], s["injuries"], *[s["years"].get(y, 0) for y in sorted(meta["by_year"])], s["wet"], s["dark"], s["causes"][0][0]])
    save("roads.json", {r: AX[r].part(*RANGE[r]) for r in AX})
    from markers import build
    save("markers.json", build(raw, AX, orig))
    print(json.dumps(meta, ensure_ascii=False)); print(len(rows), "列符合地名")
    for s in segs[:14]: print(s["rank"], s["id"], s["n"], s["deaths"], s["injuries"], s["causes"][:2], s["conflict"])
    print(Counter(s["n"] for s in segs))

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent)); main(Path(sys.argv[1]))

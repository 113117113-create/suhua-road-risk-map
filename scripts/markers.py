"""整理標記：測速點用警政署目前公布的版本；其他沿用原作業，逐筆核對後留下、更正、合併或不放。"""
import csv, json, re
from pathlib import Path
from places import *
SNAP = "2026-12-31"
SPEED_URL = "https://data.gov.tw/dataset/7320"
PLAN = "https://www.thb.gov.tw/News_Content_table.aspx?n=12181&s=283702"
THB = "公路局東區養護工程分局"

def km(s): return "–".join(f"{int(x)}K+{round((x % 1) * 1000):03d}" for x in (s if isinstance(s, (list, tuple)) else [s]))

def build(raw, AX, orig):
    M, review = [], []
    def add(id, type, road, k, name, desc, source, url, date, position="推估", at=None, **x):
        rng = k if isinstance(k, (list, tuple)) else None
        c = at or AX[road].at(sum(rng) / 2 if rng else k)
        m = dict(id=id, type=type, road=road, km=km(k) if k else "", name=name, lat=round(c[0], 6), lng=round(c[1], 6), desc=desc, source=source,
                 url=url, date=date, position=position, **x)
        if k: m["k"] = rng[0] if rng else k
        if rng: m["path"] = AX[road].part(*rng)
        M.append(m)
    def note(id, result): review.append(dict(id=id, name=next(o["name"] for o in ALL if o["id"] == id), result=result))

    extra = [dict(id=i, name=n) for i, n in [("poi-daqingshui", "大清水遊憩區"), ("poi-huide", "匯德休憩區／匯德步道"), ("poi-chongde", "崇德休憩區"),
        ("poi-huide-view", "清水斷崖／匯德觀景點"), ("poi-guanyin-stone", "蘇花觀音石／觀音亭"), ("poi-nanfangao-viewpoint", "南方澳觀景台"), ("poi-wuyan-jiao", "烏岩角觀景處"),
        ("poi-9d-13k4-viewpoint", "台9丁線13K觀景台"), ("work-9d-43k800-20261227", "觀音路段邊坡掛網施工"), ("work-9d-61k200-550-20261227", "和中路段邊坡工程"), ("work-9-114k285-350-20261227", "東澳路段邊坡刷坡工程")]]
    ALL = orig + extra
    O = {o["id"]: o for o in ALL}

    # ---------- 測速：警政署 ----------
    cams = {}
    with open(raw / "speed.csv", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[2:]
    for city, town, addr, dept, sub, lng, lat, direct, limit in rows:
        if town not in ("蘇澳鎮", "南澳鄉", "秀林鄉"): continue
        a = addr.upper().replace("臺", "台").replace("Ｋ", "K").replace("Ｍ", "M")
        named = {"仁水隧道": (155.122, 157.976), "中仁隧道": (149.156, 153.987)}
        hit = next((v for n, v in named.items() if n in a), None)
        if not hit and not re.search(r"台9(丁)?線", a): continue
        road = "台9丁線" if "台9丁" in a else "台9線"
        nums = [float(x) + (float(y) / 1000 if y else 0) for x, y in re.findall(r"(\d+(?:\.\d+)?)K(?:\+(\d+)M?)?", a)]
        k = hit or (tuple(sorted(nums[:2])) if len(nums) > 1 else nums[0])
        lo = k[0] if isinstance(k, tuple) else k
        if not (road == "台9丁線" or 100 <= lo < 168): continue
        if road == "台9線" and lo < 103: continue
        area = isinstance(k, tuple)
        place = re.search(r"(東澳隧道|新澳隧道|觀音隧道|谷風隧道|中仁隧道|仁水隧道|南澳段)", a)
        name = (place[1] if place else f"{road} {km(k)} ") + ("區間測速" if area else "固定測速")
        desc = f"{direct}，速限 {limit} 公里。" + ("系統計算全段的平均速度。" if area else "") + "實際速限以現場標誌為準。"
        if abs(lo - 123.57) < .01: desc += "實地回報曾見速限 40 公里的標誌，請多留意。"
        cid = f"cam-{'9d' if '丁' in road else '9'}-{round(lo * 1000)}"
        add(cid, "camera", road, k, name, desc, "警政署測速執法設置點", SPEED_URL, SNAP, "官方座標", at=(float(lat), float(lng)), limit=int(limit))
        cams[(road, lo)] = cid
    def cam(road, k): return min(((abs(x - k), c) for (r, x), c in cams.items() if r == road and abs(x - k) < .35), default=(0, None))[1]
    for o in orig:
        if o["type"] != "camera": continue
        i, sk = o["id"], o.get("station_km")
        if "-ban-" in i:
            t = o["km"]; r = {"東澳隧道": (107.924, 111.308), "觀音隧道": (128.66, 135.842), "谷風隧道": (137.211, 141.76)}[t]
            add(i, "camera", "台9線", r, f"{t}普通重型機車禁行執法", "取締普通重型機車行駛公告禁行的隧道路段。", "宜蘭縣政府警察局設備清冊", None, "2024-08-26")
            note(i, "保留，日期標為清冊的 2024-08-26"); continue
        if i == "police-hl-147k-mobile":
            add(i, "camera", "台9線", 147, "147K 彎道機動測速", "警方常在這個彎道用手持設備取締，不是固定設備。", "實地回報", None, "2026-12"); note(i, "保留，標明是實地回報"); continue
        rng = [float(a) + float(b or 0) / 1000 for a, b in re.findall(r"(\d+(?:\.\d+)?)K(?:\+(\d+))?", o["km"])]
        k = min(rng) if len(rng) > 1 else sk
        c = cam(o["road"], k) or (cam("台9線", 129.404) if "guanyin" in i else None)
        note(i, f"改用警政署目前公布的資料（{c}）" if c else "警政署目前公布的清單沒有這一筆，所以不放")

    # ---------- 落石、坍方 ----------
    H = lambda *a, **x: add(a[0], "hazard", *a[1:], **x)
    H("hz-116", "台9線", 116, "東澳 116K 落石", "2025 年 6 月 15 日下午，邊坡落石砸中車輛，沒有人受傷。公路局研判和地震、大雨有關。", THB, "https://www.thb.gov.tw/News_Content_Table.aspx?n=7839&s=273748", "2025-06-16")
    H("hz-117", "台9線", (117.1, 117.4), "東澳 117K 落石，多次發生", "2025 年 7 月 21 日上午落石砸中小客車，2 人受傷。原作業另整理出 2022 年 5 月、10 月和 2023 年 11 月的落石紀錄。", THB, "https://thbu4.thb.gov.tw/News_Content_table.aspx?n=5066&s=275931", "2025-07-21")
    H("hz-148", "台9線", (147.7, 148.4), "和平路段邊坡坍方", "2024 年 0403 地震造成大規模坍方。已設 8 道防落石網和 4 處擋石牆。", THB, PLAN, "2025-10-29")
    H("hz-158", "台9線", (158.3, 158.6), "仁水隧道南口到下清水橋", "2024 年 0403 地震造成邊坡大規模坍方。隧道口已設 2 道防落石網。", THB, PLAN, "2025-10-29")
    H("hz-159", "台9線", 159.4, "大清水明隧道落石", "2026 年 4 月 26 日凌晨，約 3 公尺的巨石砸壞明隧道頂板，和仁到崇德一度封閉。", "中央社", "https://www.cna.com.tw/news/ahel/202604260032.aspx", "2026-04-26")
    H("hz-160", "台9線", 160.71, "小清水溪橋落石", "橋邊邊坡容易掉落石，經過時留意上方。", "實地回報", None, "2026-12")
    H("hz-161", "台9線", 161.3, "匯德隧道北口坍方、土石流", "2024 年 0403 地震大規模坍方，石公溪也曾發生土石流。公路局正在擴大排水箱涵。", THB, PLAN, "2025-10-29")
    H("hz-162", "台9線", (162.8, 162.9), "匯德與崇德隧道之間坍方", "2025 年 5 月 20 日豪雨造成坍方，道路中斷。800 公尺以上的高處岩壁仍然破碎。", THB, PLAN, "2025-10-29")
    H("hz-164", "台9線", (164.2, 164.5), "崇德路段土石流", "曾發生土石流，公路局已加固蛇籠並改建排水。", THB, PLAN, "2025-10-29")
    H("hz-9d38", "台9丁線", 38, "台9丁線 38K 落石", "常有落石，請減速並保持車距。", "實地回報", None, "2026-12")
    H("hz-9d51", "台9丁線", (51.63, 51.9), "澳花隧道北口落石", "曾多次看到落石，兩個方向都有。", "實地回報", None, "2026-12")
    for i, r in {"user-hazard-aohua-north-approach": "保留為 hz-9d51，改用里程定位", "legacy-hazard-eastao-116": "原座標離 116K 約 2 公里；和 2025 年同一地點的紀錄合併為 hz-116",
                 "legacy-hazard-daqingshui-1594": "改成 2026 年 4 月有新聞可查的事件（hz-159）", "hazard-huide-north-0403": "保留為 hz-161，依公路局公告改寫",
                 "hazard-huide-chongde-between": "保留為 hz-162，依公路局公告改寫", "hazard-eastao-116-2025-06": "保留為 hz-116", "hazard-eastao-117-cluster": "保留為 hz-117",
                 "hazard-9d-38k": "保留為 hz-9d38，改用里程定位", "hazard-xiaoqingshui-bridge-160k": "保留為 hz-160"}.items(): note(i, r)

    # ---------- 重大事故：警政署資料中有人死亡或 5 人以上受傷的，加上有新聞可查的 ----------
    A = json.loads((Path(__file__).resolve().parent.parent / "data" / "accidents.json").read_text("utf-8"))["accidents"]
    for x in sorted(A, key=lambda x: x["date"]):
        if not x["deaths"] and x["injuries"] < 5: continue
        src, url, more = NEWS.get(x["date"], ("警政署交通事故資料", "https://data.gov.tw/dataset/12818" if x["deaths"] else "https://data.gov.tw/dataset/13139", ""))
        hurt = "、".join([f"{x['deaths']} 人死亡"] * bool(x["deaths"]) + [f"{x['injuries']} 人受傷"] * bool(x["injuries"]))
        kind = "" if x["type"] == "其他" else re.sub(r"\(.*?\)|路上", "", x["type"])
        cause = "" if re.search("尚未發現|不明原因|無法釐清", x["cause"]) else f"警方記錄的主要原因是「{x['cause']}」。"
        veh = re.sub(r"\(.*?\)", "", x["vehicle"])
        add("ev-" + x["date"], "event", x["road"], x["km"], f"{veh}{kind or '事故'}，{hurt}", f"{x['date'][:4]} 年 {int(x['date'][5:7])} 月 {int(x['date'][8:])} 日 {x['time']}，{hurt}。{more}{cause}", src, url, x["date"])
    add("ev-2014", "event", "台9線", None, "新澳隧道逆向對撞", "2014 年 8 月 14 日，小客車逆向撞上砂石車，1 人死亡、1 人重傷。報導沒有寫明里程，圖釘放在隧道北口附近。", "民視新聞（Yahoo 轉載）", O["accident-xinao-2014-wrong-way"]["source_url"], "2014-08-14", at=(24.4909, 121.8313))
    for e in EVENTS: add(e["id"], "event", e["road"], e.get("k"), e["name"], e["desc"], e["source"], e["url"], e["date"], at=e.get("at"))
    for i, r in {"accident-xinao-2014-wrong-way": "保留為 ev-2014", "accident-xinao-2023-dumptruck": "保留為 ev-2023-10-24，傷亡人數改用警政署資料",
                 "legacy-accident-suao-eastao": "不放：沒有件數也沒有來源網址，改用警政署事故資料", "legacy-accident-guanyin-old-road": "不放：里程是舊制，沒有來源網址，改用警政署事故資料"}.items(): note(i, r)

    # ---------- 隧道：每一座都有北洞口和南洞口 ----------
    for name, slug, road, n, s, length in TUNNELS:
        closed = road is None; road = road or "台9丁線"
        long = f"{length / 1000:.1f} 公里" if length >= 1000 else f"{round(length, -1)} 公尺"
        for end, c, way in (("n", n, "北洞口"), ("s", s, "南洞口")):
            tip = "這段舊路已經廢止，禁止進入。" if closed else TUNNEL_TIP.get(slug, "進隧道前開頭燈、保持車距。")
            add(f"tunnel-{slug}-{end}", "tunnel", road, None if closed else round(AX[road].locate(*c)[1], 3), f"{name} {way}" + ("（已廢止）" if closed else ""),
                f"往{'蘇澳' if end == 'n' else '花蓮'}那一側的洞口。隧道長約 {long}。{tip}", OSM, OSM_URL, "2026-12-31", at=c, where="洞口位置取自 OpenStreetMap 的隧道兩端，雙孔隧道標在兩孔中間。")
    # ---------- 設施、道路提醒 ----------
    for i, road, la, ln, n, d in SERVICES:
        add(i, "service", road, None, n, d, OSM, OSM_URL, "2026-12-31", at=(la, ln), where="位置取自 OpenStreetMap，營業和開放時間請以現場為準。", **({} if i.startswith("fuel") else {"icon": {"med": "med", "wc": "wc"}.get(i.split("-")[0], "help")}))
    for t in TIPS: add(t["id"], "facility", t["road"], t.get("k"), t["name"], t["desc"], t["source"], t["url"], t["date"], at=t.get("at"))
    for o in orig:
        i = o["id"]
        if o["type"] == "tunnel": note(i, "改用隧道兩端的座標，每座都標出北洞口和南洞口")
        elif i == "wildlife-9d-8k":
            add(i, "facility", "台9丁線", 8, "注意野生動物", "夜間和清晨請減速，留意突然穿越的動物。", "實地回報", None, "2026-12"); note(i, "保留；原座標偏了約 2 公里，已依里程更正")
        elif i.startswith("closed-"):
            add(i, "facility", "台9丁線", None, o["name"].split("｜")[0].replace("仁水隧道外側", "") + "，禁止進入", "0403 地震後邊坡不穩，已停止通行。請走台9線仁水隧道。", "實地回報", None, "2026-12", at=(o["lat"], o["lng"])); note(i, "保留")

    # ---------- 景點 ----------
    T = "https://www.taroko.gov.tw/ch/sglarticle/recommended-sights"
    A = lambda i, road, k, n, d, s, u, at=None, r="保留": (add(i, "sight", road, k, n, RICHER.get(i, d), s, u, "2026-12", at=at), note(i, r))
    fix = "保留；原座標偏了約 2 公里，已依里程更正"
    A("poi-daqingshui", "台9線", None, "大清水遊憩區", "有觀景平台、停車場和公廁。開放狀況以現場公告為準。", "太魯閣國家公園", T, (24.218833, 121.688999), "保留；原里程是舊制，已拿掉")
    A("poi-huide", "台9線", None, "匯德休憩區（先確認有沒有開放）", "舊蘇花公路改建的步道，可以近看清水斷崖。0403 地震後可能封閉，查不到目前的開放公告，出發前請先問太魯閣國家公園。現場有封閉標示就不要進入。", "花蓮觀光資訊網", "https://hualien.travel/zh-tw/attraction/124/", (24.206972, 121.666694), "保留；原里程是舊制，已拿掉")
    A("poi-huide-view", "台9線", None, "清水斷崖匯德觀景點（先確認有沒有開放）", "受地震和風災影響可能封閉，查不到目前的開放公告，出發前請先問太魯閣國家公園。現場有封閉標示就不要進入。", "花蓮觀光資訊網", "https://hualien.travel/zh-tw/attraction/124/", (24.205056, 121.670944), "保留；原里程是舊制，已拿掉")
    A("poi-chongde", "台9線", None, "崇德休憩區", "可以遠眺清水斷崖和海岸。", "太魯閣國家公園", T, (24.192167, 121.661333), "保留；原里程是舊制，已拿掉")
    A("poi-guanyin-stone", "台9丁線", 44.18, "觀音石和觀音亭", "舊蘇花公路的地標。路窄，不要停在車道上。", "公路監視器位置資料", "https://taiwanok.net/t9d-44k-180/")
    A("poi-nanfangao-viewpoint", "台9丁線", 5, "南方澳觀景台", "可以俯瞰南方澳漁港和太平洋，有停車空間。", "交通部觀光署", "https://www.tad.gov.tw/m1.aspx?id=A12-00585&sNo=0001106", r=fix)
    A("poi-wuyan-jiao", "台9丁線", 10, "烏岩角觀景休息區", "可以看到烏岩角的海岸地景。", "公路局", "https://drivetaiwan.thb.gov.tw/tw/cp-3-10407-c801a-1.html", r=fix)
    A("poi-9d-13k4-viewpoint", "台9丁線", 13, "台9丁線 13K 觀景台", "沿線的觀景點，停車請注意來車。", "公路局", "https://drivetaiwan.thb.gov.tw/tw/cp-2-91-c351d-1.html", r=fix)

    for i, road, la, ln, n, d in SIGHTS: add("poi-" + i, "sight", road, None, n, d, TOUR, TOUR_URL, "2026-12-30", "官方座標", at=(la, ln))
    for i, road, la, ln, n, d in SIGHTS_OSM: add("poi-" + i, "sight", road, None, n, d, OSM, OSM_URL, "2026-12-31", at=(la, ln), where="位置取自 OpenStreetMap。")
    for i, road, k, c, n, d, src, u, date, where in SIGHTS_MORE: add("poi-" + i, "sight", road, k, n, d, src, u, date, at=c, **({"where": where} if where else {}))
    photos = Path(__file__).resolve().parent / "photos.json"
    if photos.exists():
        P = json.loads(photos.read_text("utf-8"))
        for m in M:
            if m["id"] in P: m["photo"] = P[m["id"]]

    # ---------- 施工 ----------
    # 每筆都讀過公路局東區養護工程分局公告原文；過了結束日，網頁會自動收起來
    N = "https://thbu4.thb.gov.tw/News_Content_table.aspx?n=5066&s="
    def W(i, road, k, n, d, s, date, start, end, keep=False):
        add(i, "work", road, k, n, d, THB, N + str(s), date, start=start, end=end)
        if keep: note(i, "保留，已核對公路局公告原文")
    W("work-9d-43k800-20261227", "台9丁線", 43.8, "觀音路段邊坡掛網", "每天 8:00–17:00 封閉，整點放行 10 分鐘，假日不管制。", 312364, "2026-12-08", "2026-12-10", "2026-12-31", True)
    W("work-9d-61k200-550-20261227", "台9丁線", (61.2, 61.55), "和中路段邊坡工程", "每天 8:00–17:00 單線雙向管制。假日照常施工，連假停工。平日有時雙向封閉，每次最多 20 分鐘。", 313070, "2026-12-22", "2026-12-23", "2027-01-12", True)
    W("work-9-114k285-350-20261227", "台9線", (114.285, 114.35), "東澳路段邊坡刷坡", "每天 9:00–16:00 單線雙向管制，有時全線封閉約 20 分鐘。假日不管制。", 312806, "2026-12-17", "2026-12-23", "2027-01-15", True)
    W("work-9d-9k400-202701", "台9丁線", 9.4, "九宮里路段排水工程", "單線雙向通行，全天用紅綠燈管制，看燈號走。假日和連假不施工。", 313151, "2026-12-23", "2026-12-24", "2027-01-31")
    W("work-9d-38k500-202701", "台9丁線", 38.5, "武塔路段邊坡刷坡", "每天 8:00–17:00 管制，只在整點放行 10 分鐘。42.75K 同時施工。假日不管制。", 313538, "2026-12-31", "2027-01-04", "2027-01-20")
    W("work-9d-42k750-202701", "台9丁線", 42.75, "觀音路段邊坡刷坡", "每天 8:00–17:00 管制，只在整點放行 10 分鐘。38.5K 同時施工。假日不管制。", 313538, "2026-12-31", "2027-01-04", "2027-01-20")
    W("work-9d-35k-43k-202701", "台9丁線", (35, 43.2), "武塔到觀音路面修復", "1 月 11 日 8:00–17:00 單線雙向管制，遇雨順延。", 313529, "2026-12-31", "2027-01-11", "2027-01-11")
    W("work-9-xinao-202701", "台9線", (117.617, 118.732), "新澳隧道機電工程", "每天 8:00–18:00。1 月 4、5 日南下線封閉，北上線雙向輪流放行。1 月 6 到 8 日北上線封閉一個車道，另一車道可以走。", 313533, "2026-12-31", "2027-01-04", "2027-01-08")
    W("work-9-158k300-202701", "台9線", (158.3, 158.5), "大清水路段防護網工程", "每天 8:00–17:00 單線雙向管制，在大清水休憩區到大清水隧道之間。假日和連假不管制。", 313427, "2026-12-29", "2027-01-05", "2027-01-31")
    W("work-9-girder-n-202701", "台9線", (113.5, 123.4), "東澳到南澳夜間運送鋼梁", "每晚 23:00 到 00:30 左右，管制北上車道，車隊經過時短暫雙向封閉。實際時間看車隊位置。最後一晚是 2 月 2 日。", 313374, "2026-12-28", "2027-01-04", "2027-02-02")
    W("work-9-girder-s-202701", "台9線", (154.7, 165.7), "和仁到崇德夜間運送鋼梁", "每天凌晨 00:40 到 2:00 左右，管制北上車道，車隊經過時短暫雙向封閉。實際時間看車隊位置。", 313374, "2026-12-28", "2027-01-04", "2027-02-03")
    W("work-9-its-suao-202701", "台9線", (104.183, 113.42), "蘇澳到東澳交控設備維護", "9:00–17:00 封閉緊急車道，主線正常通行。1 月 4 日北上線，1 月 5 日南下線。", 312837, "2026-12-18", "2027-01-04", "2027-01-05")
    W("work-9-its-nanao-202701", "台9線", (124.497, 145.061), "南澳到和平交控設備維護", "9:00–19:00 封閉緊急車道，主線正常通行。1 月 6 日北上線，1 月 7 日南下線。", 312837, "2026-12-18", "2027-01-06", "2027-01-07")
    W("work-9-its-renshui-202701", "台9線", (155.09, 158.038), "仁水隧道交控設備維護", "1 月 11 日單線雙向輪流放行。9:00–12:00 封閉南下線，12:00–15:00 封閉北上線。", 312837, "2026-12-18", "2027-01-11", "2027-01-11")
    W("work-9-its-zhongren-202701", "台9線", (149.117, 153.941), "中仁隧道夜間單向封閉", "1 月 12 日 21:00 到隔天 1:00 封閉北上線，1 月 13 日 21:00 到隔天 1:00 封閉南下線。封閉方向改走台9丁線。", 312837, "2026-12-18", "2027-01-12", "2027-01-14")
    W("work-9-wash-202701", "台9線", 127.872, "多座隧道設施清洗", "8:00–17:00 機動管制，假日不施工。1 月 4、5 日武塔、觀音、谷風。6 日蘇澳、東澳、東岳。7 日武塔到谷風、澳花、和平、和仁、大清水到崇德。8 日仁水、新澳、大清水到崇德。11 日中仁。", 313542, "2026-12-31", "2027-01-04", "2027-01-11")

    return dict(meta=dict(updated=SNAP, work_checked="2027-01-01", original_count=len(ALL), count=len(M)), markers=M, original_review=review)


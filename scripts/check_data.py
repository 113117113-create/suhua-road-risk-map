"""檢查 data/ 的數字能不能重算、網頁裡有沒有不該出現的東西。結束碼 0 = 全部通過。
用法：python scripts/check_data.py"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
bad = []
def check(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok: bad.append(msg)
def load(n): return json.loads((ROOT / "data" / n).read_text("utf-8"))

seg, acc, mk = load("segments.json"), load("accidents.json"), load("markers.json")
S, A = seg["segments"], acc["accidents"]
check(len(A) > 100, f"事故筆數 {len(A)}")
check(sum(s["n"] for s in S) == len(A) == seg["meta"]["total"], "各路段件數加總 = 事故清單 = 總件數")
by = defaultdict(list)
for a in A: by[(a["road"], int(a["km"]))].append(a)
diff = [s["id"] for s in S if len(by[(s["road"], s["km"])]) != s["n"]
        or sum(a["deaths"] for a in by[(s["road"], s["km"])]) != s["deaths"]
        or sum(a["injuries"] for a in by[(s["road"], s["km"])]) != s["injuries"]
        or sum(s["years"].values()) != s["n"]]
check(not diff, f"每段的件數、死亡、受傷、年度可從清單重算 {diff[:3]}")
check(len({s["id"] for s in S}) == len(S), "路段編號沒有重複")
key = Counter((a["date"], a["time"], a["road"], a["km"]) for a in A)
check(max(key.values()) == 1, "沒有重複計算的事故")
check(not ({"age", "sex", "年齡", "性別"} & set(A[0])), "事故清單沒有當事人資料")
M = mk["markers"]
check(len({m["id"] for m in M}) == len(M), f"標記編號沒有重複（{len(M)} 個）")
box = [m["id"] for m in M if not (24.1 < m["lat"] < 24.65 and 121.6 < m["lng"] < 121.9)]
check(not box, f"標記都在蘇花範圍內 {box}")
miss = [m["id"] for m in M if not m.get("source") or not m.get("date") or m.get("position") not in ("官方座標", "推估")]
check(not miss, f"每個標記都有來源、日期、位置依據 {miss[:5]}")
orig = mk["original_review"]
check(len(orig) == mk["meta"]["original_count"] and all(o["result"] for o in orig), f"原作業 {len(orig)} 筆標記都有處理結果")
hits = []
for f in ROOT.rglob("*"):
    if ".git" in f.parts or not f.is_file() or f.name == "check_data.py": continue
    if f.suffix not in (".html", ".js", ".css", ".json", ".md", ".py", ".csv"): continue
    t = f.read_text("utf-8")
    if "vendor" in f.parts: continue
    if f.suffix in (".html", ".js", ".css", ".json") and re.search(r"supabase|type=.password|登入", t, re.I): hits.append(f.name + ": 資料庫或登入")
    if re.search(r"[\w.+-]+@(?:gmail|yahoo|hotmail|outlook)\.\w+", t): hits.append(f.name + ": email")
check(not hits, f"沒有資料庫設定、登入、email {hits}")
print("RESULT:", "PASS" if not bad else f"FAIL {len(bad)}")
sys.exit(1 if bad else 0)

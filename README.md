# 蘇花公路高風險路段地圖

用警政署的事故資料，看蘇花公路從蘇澳到崇德哪一公里最常出事、當時發生了什麼。

網站：https://113117113-create.github.io/suhua-road-risk-map/

不用安裝，也不用帳號，手機和電腦都能看。

## 可以看到什麼

- **危險路段**：每 1 公里一段，依傷亡事故件數上色和排名。點一段會看到每年件數、常見原因、時段和車種。
- **九種圖層**：事故路段、落石坍方、施工、測速、重大事故、隧道、道路提醒、沿線設施、景點。
- **隧道**：每一座都標出北洞口和南洞口。
- **景點**：有介紹，部分附照片，每張都標出攝影者和授權。
- **搜尋**：輸入地名（東澳）或里程（117K）。
- **一起編輯**：大家可以在共用的 Google 試算表加標記，地圖大約每分鐘讀一次。
- **下載**：[全部路段的數字](data/segments.csv)。

這不是即時路況。出發前請看公路局的公告。

## 數字怎麼來的

範圍是台9線 103K–168K 和台9丁線 2K–64K，2022 年 1 月 1 日到 2026 年 12 月 2 日的 A1、A2 事故，共 563 件（最後一件發生在 2026 年 11 月 12 日）。

- A1 是 24 小時內有人死亡，A2 是有人受傷或超過 24 小時才死亡。只有財物損失的 A3 不在內。
- 一件事故不管有幾輛車都只算一次。
- 位置先看警方記錄的里程。沒有里程才用座標，而且座標要在道路 60 公尺內。
- 道路里程用公路監視器的里程點校正。
- 件數多也可能是車多。沒有每段的車流量，所以不能換算成每輛車的風險。

### 已知限制

- 122 件的座標和里程差超過 1 公里，以里程為準。隧道裡的定位常常不準，也有幾十件被填成同一個座標。
- 14 件找不到確切位置，沒有算進來。
- A2 按月公布，最近幾週的件數可能會增加。
- 標示「推估」的標記是依里程或地標換算的，可能差幾百公尺。
- 施工公告是 2027 年 1 月 1 日查的，落石資料是 2026 年 12 月 31 日整理的。新公告不會自動加進來，過期的施工會自動收起來。

## 資料來源

| 資料 | 來源 |
|---|---|
| A1、A2 事故（當年） | 警政署，資料集 [12818](https://data.gov.tw/dataset/12818)、[13139](https://data.gov.tw/dataset/13139) |
| 歷年事故 | 警政署，資料集 [161199](https://data.gov.tw/dataset/161199)（2022）、[167905](https://data.gov.tw/dataset/167905)（2023）、[172969](https://data.gov.tw/dataset/172969)（2024）、[177136](https://data.gov.tw/dataset/177136)（2025） |
| 測速點 | 警政署，資料集 [7320](https://data.gov.tw/dataset/7320) |
| 落石、施工 | 公路局公告與新聞，每個標記都附連結 |
| 重大事故 | 警政署資料中有人死亡或 5 人以上受傷的事故，加上有新聞可查的歷年事故 |
| 景點 | 交通部觀光署，資料集 [7777](https://data.gov.tw/dataset/7777)，介紹經過改寫 |
| 隧道洞口、沿線設施 | © [OpenStreetMap](https://www.openstreetmap.org/copyright) 貢獻者，ODbL 授權 |
| 網友提醒 | 騎士遊記和環島攻略，每則附連結。是個人經驗，不是官方規定 |
| 景點照片 | [維基共享資源](https://commons.wikimedia.org/)，每張的作者、授權和原始頁面在 `scripts/photos.json` |
| 道路線形 | © [OpenStreetMap](https://www.openstreetmap.org/copyright) 貢獻者，ODbL 授權 |
| 底圖 | 內政部[國土測繪中心](https://maps.nlsc.gov.tw/) |
| 原始標記 | 第一版作業 [suhua-high-risk-map](https://github.com/113117113-create/suhua-high-risk-map)，87 筆都重新核對過，結果在 `data/markers.json` 的 `original_review` |

政府資料依「[政府資料開放授權條款第 1 版](https://data.gov.tw/license)」使用。照片依各自的創用 CC 授權使用，只有縮小，清單裡的小圖另外裁成同樣比例；採 CC BY-SA 的照片，縮小後的版本沿用同一個授權。地圖程式是 [Leaflet](https://leafletjs.com/)（BSD-2-Clause）。

## 打開共同編輯

1. 用 Google 帳號建立一份試算表。
2. 選「檔案 → 匯入」，上傳 [`data/shared-map-template.csv`](data/shared-map-template.csv)。
3. 按「共用」，把「知道連結的任何人」設為「檢視者」，再把一起編輯的人加為「編輯者」。
4. 複製網址中 `/d/` 和 `/edit` 之間的那一串，貼到 `js/config.js` 的 `sheetId`。
5. 把 `index.html` 裡的 `?v=8` 改成下一個數字，存檔並上傳，大約一分鐘後生效。

表格是公開的，不要填姓名、電話或車牌。網站只會讀取表格，不會寫入。

## 更新資料

需要 Python 3.10 以上，不用安裝其他套件。

1. 從上表下載檔案，放進同一個資料夾。檔名寫在 `scripts/build_data.py` 開頭。
2. 執行 `python -X utf8 scripts/build_data.py <資料夾>`。
3. 執行 `python -X utf8 scripts/check_data.py`，最後一行要是 `RESULT: PASS`。

在自己電腦上看：`python -m http.server 8000`，再打開 http://localhost:8000/ 。

## 檔案

| 位置 | 內容 |
|---|---|
| `index.html`、`css/`、`js/` | 網頁 |
| `data/` | 算好的資料 |
| `photos/` | 景點照片 |
| `scripts/` | 產生和檢查資料的程式。要加景點、提醒或設施，改 `scripts/places.py` |
| `vendor/leaflet/` | 地圖程式 |

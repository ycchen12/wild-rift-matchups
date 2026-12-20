# Rift Matchups

Rift Matchups 是 **League of Legends: Wild Rift**（《英雄聯盟：激鬥峽谷》）的非官方繁體中文查詢網站。選角時，可以依位置找英雄，看看他擅長對付誰、容易被誰剋制，以及適合和哪些隊友搭配。選好英雄後，也能在同一頁比較 Wild Rift Fire 和 Wild Rift Guides 的出裝、召喚師技能與符文推薦。

**[開啟 Rift Matchups 網站](https://ycchen12.github.io/wild-rift-matchups/)**

## 怎麼用

1. 在首頁用中文或英文搜尋英雄，也可以依上路、打野、中路、雙人路或輔助篩選。首頁採用 Wild Rift Fire 的分級，同一位英雄可能在不同位置有不同評級。
2. 點英雄卡進入詳細頁，英雄頁會先顯示卡片標示的位置。首頁和有多個位置的英雄頁預設為單選，勾選「多選」可同時篩選幾個位置。點 **All** 顯示所有位置。
3. 先看對戰和隊友，再往下比較 **Fire 推薦**與 **Guides 推薦**。兩區各自列出 **Item Build**（出裝）和 **Spells & Runes**（召喚師技能與符文），附上原攻略連結。 [看加里歐輔助頁範例](https://ycchen12.github.io/wild-rift-matchups/champions/galio/index.html?role=support)

## 對戰區塊怎麼看

三個區塊都以你正在查看的英雄為主。

| 英雄頁區塊 | 可以查到什麼 |
| --- | --- |
| **Counters** | 這位英雄比較擅長對付的敵方英雄。 |
| **Countered By** | 容易剋制這位英雄的敵方英雄。 |
| **Synergizes With** | 適合和這位英雄搭配的隊友。 |

對戰卡片上的 `fire` 和 `guides` 分別代表 Wild Rift Fire 和 Wild Rift Guides。若 A 的 **Counters** 列出 B，B 的 **Countered By** 也會列出 A，反向亦然。補上的紀錄保留原資料來源，來源標籤會註明「由對手頁反查」。Guides 的英雄連結可用來定位反向紀錄的頁面區塊。沒有指定位置連結的反向紀錄會列在「未標位置」。兩個剋制方向都出現時，相關卡片會標明是 Fire 互列剋制、兩站判定相反，或位置或形態不同。只有一站提供配置時，另一區會顯示「此位置未列出配置推薦」。

## 資料來源

本網站收錄 **144 位英雄**。首頁評級與 Wild Rift Fire 對戰、配置採用 **7.3h**。Wild Rift Guides 的英雄對戰與配置於 2026-12-20 同步至 **7.3h**。 [Riot 7.3h 版本公告](https://wildrift.leagueoflegends.com/zh-tw/news/game-updates/wild-rift-patch-notes-7-3h/)

首頁集中標示評級、對戰和出裝的資料版本，並分別列出 Fire 和 Guides。兩站版本不同時仍會顯示雙方的紀錄。

賽勒斯和雷珂煞的打野位置已有攻略，首頁依 Fire 分級表標為未評級。慨影在首頁以打野列出，英雄頁分開顯示兩種形態。

- **Wild Rift Fire 對戰。** 從其他英雄的「被誰剋制」名單反查本頁英雄能剋制誰。推薦隊友合併原攻略與其他英雄的反向推薦，依英雄與位置去除重複。評級和位置圖示也來自該站。 [Wild Rift Fire 分級表](https://www.wildriftfire.com/tier-list)
- **Wild Rift Guides 對戰。** 收錄 188 份 7.3h 的英雄位置攻略（含雷珂煞打野與慨影雙形態）。原站的 `Good Matchups`、`英雄名 Counters` 和 `Synergies` 分別對應本網站的 `Counters`、`Countered By` 和 `Synergizes With`。對手或隊友的位置圖示依 Wild Rift Fire 資料顯示。 [對戰快照](data/guides-matchups.json) · [位置攻略清單](https://www.wildriftguides.com/sitemap.xml)
- **出裝、技能與符文。** [Fire 配置快照](data/fire-builds.json)與 [Guides 配置快照](data/guides-builds.json)各涵蓋 144 位英雄，以原站收錄的位置為準。保留各組內的推薦順序、分類、圖示和攻略網址。Guides 採用 Expert Build。情境裝備和符文以「原圖示 → 替換圖示」顯示，滑鼠移至圖示可查看名稱。只有一個圖示的 Build early 代表建議提早購買。 [Fire 原攻略範例](https://www.wildriftfire.com/guide/galio) · [Guides 原攻略範例](https://www.wildriftguides.com/champion/galio/support)
- **中文名與圖片。** 中文英雄名與英雄橫幅採用 Riot《激鬥峽谷》官網資料，方形頭像使用 Wild Rift Fire 攻略引用的圖。 [台灣英雄名單](https://wildrift.leagueoflegends.com/zh-tw/champions/) · [頭像來源](data/avatar-sources.json) · [橫幅來源](data/banner-sources.json)

## 本機重建與預覽

使用 Python 3.9 或更新版本，在儲存庫根目錄執行下列指令。第一行將 `data/` 的資料快照產生為 `docs/` 的靜態網頁，第二行啟動本機伺服器。

```sh
python3 build.py
python3 -m http.server 4173 --bind 127.0.0.1 --directory docs
```

在瀏覽器開啟 [本機首頁](http://127.0.0.1:4173/)。公開網站透過 GitHub Pages 從 `main` 分支的 `docs/` 發布。

## TODO

- [ ] 重新設計更省空間的英雄頁捷徑，包含剋制、被剋制、推薦隊友、出裝，以及慨影的形態入口。

## 驗證對戰資料

重建後執行 `python3 scripts/verify_site.py`，核對英雄頁的雙向剋制、來源、位置、形態與判定標籤。更新時把產生的 `docs/` 一起提交。PR 的 `validate-site` 檢查會重建網站、重跑驗證，並檢查提交的頁面是否與重建結果一致。

Rift Matchups was created under Riot Games’ [Legal Jibber Jabber](https://www.riotgames.com/en/legal) policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.

# Rift Matchups

[開啟 Rift Matchups 網站](https://ycchen12.github.io/wild-rift-matchups/)

《英雄聯盟：激鬥峽谷》的非官方靜態索引。首頁依 WildRiftFire 評級及位置排列英雄。英雄頁顯示剋制、被剋制、推薦隊友，並依位置比較 Wild Rift Fire 和 Wild Rift Guides 的出裝、召喚師技能與符文。

## 本機預覽

在此資料夾執行以下指令，再打開 `http://127.0.0.1:4173/`。

```sh
python3 build.py
python3 -m http.server 4173 --bind 127.0.0.1 --directory docs
```

GitHub Pages 可從 `main` 分支的 `/docs` 發布。網站以靜態 HTML、CSS 和 JavaScript 運作。

## 資料來源

- 評級及原始對戰名單使用 [WildRiftFire 7.3g](https://www.wildriftfire.com/tier-list)。剋制的對手來自其他攻略的被剋制名單。推薦隊友合併直接與反查推薦，依英雄與位置去重。
- `data/guides-matchups.json` 收錄 2026-12-04 查核的 Wild Rift Guides 對戰名單，涵蓋 [187 份英雄位置攻略](https://www.wildriftguides.com/sitemap.xml)（7.3g，含慨影的兩種形態）與 [2 份公開社群攻略](https://www.wildriftguides.com/community-sitemap.xml)（達瑞文 7.2d、悠咪 7.2e）。Good Matchups 對應剋制誰，英雄名稱加 Counters 對應被誰克制，Synergies 對應推薦隊友。
- 對戰卡片逐筆標出來源。Wild Rift Guides 的目標角色連結只用於導覽，卡片上的對手或隊友位置圖示來自 Wild Rift Fire 資料。兩站方向不同的推薦會分別保留。收錄 Wild Rift Guides 資料的位置提供原攻略連結。
- `data/fire-builds.json` 與 `data/guides-builds.json` 分別記錄 [Wild Rift Fire](https://www.wildriftfire.com/guide/galio) 和 [Wild Rift Guides](https://www.wildriftguides.com/champion/galio/support) 的 7.3g 配置。兩份資料各涵蓋 144 位英雄，保留原站的項目順序、分類、圖示和攻略網址。慨影的兩種形態分別列出。
- Rek’Sai 有打野攻略，未列於來源評級頁，因此標為未評級。Kayn 的評級按打野列一次，詳細頁保留形態。
- 中文名採用 [《激鬥峽谷》台灣官網](https://wildrift.leagueoflegends.com/zh-tw/champions/)。方形頭像使用 WildRiftFire 各英雄攻略引用的圖，來源記錄於 `data/avatar-sources.json`。英雄頁的橫幅採用 Riot 官網的原始造型插畫，來源記錄於 `data/banner-sources.json`。
- 雷珂煞的橫幅暫用 [Riot《英雄聯盟》英雄頁](https://www.leagueoflegends.com/zh-tw/champions/reksai/) 的官方插畫，因《激鬥峽谷》官網尚未收錄他的英雄頁。
- 位置圖示使用 [WildRiftFire Tier List](https://www.wildriftfire.com/tier-list) 的位置圖示。

Rift Matchups was created under Riot Games’ [Legal Jibber Jabber](https://www.riotgames.com/en/legal) policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.

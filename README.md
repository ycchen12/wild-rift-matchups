# Rift Matchups

[開啟 Rift Matchups 網站](https://ycchen12.github.io/wild-rift-matchups/)

《英雄聯盟：激鬥峽谷》的非官方靜態索引。首頁依 WildRiftFire 評級及位置排列英雄。個別頁面以英中雙語顯示剋制、被剋制、推薦隊友及原攻略連結。

## 本機預覽

在此資料夾執行以下指令，再打開 `http://127.0.0.1:4173/`。

```sh
python3 build.py
python3 -m http.server 4173 --bind 127.0.0.1 --directory docs
```

GitHub Pages 可從 `main` 分支的 `/docs` 發布。網站以靜態 HTML、CSS 和 JavaScript 運作。

## 資料來源

- 評級及原始對戰名單使用 [WildRiftFire 7.3g](https://www.wildriftfire.com/tier-list)。剋制的對手來自其他攻略的被剋制名單。推薦隊友合併直接與反查推薦，依英雄與位置去重。
- Rek’Sai 有打野攻略，未列於來源評級頁，因此標為未評級。Kayn 的評級按打野列一次，詳細頁保留形態。
- 中文名採用 [《激鬥峽谷》台灣官網](https://wildrift.leagueoflegends.com/zh-tw/champions/)。方形頭像使用 WildRiftFire 各英雄攻略引用的圖，來源記錄於 `data/avatar-sources.json`。英雄頁的橫幅採用 Riot 官網的原始造型插畫，來源記錄於 `data/banner-sources.json`。
- 雷珂煞的橫幅暫用 [Riot《英雄聯盟》英雄頁](https://www.leagueoflegends.com/zh-tw/champions/reksai/) 的官方插畫，因《激鬥峽谷》官網尚未收錄他的英雄頁。
- 位置圖示使用 [WildRiftFire Tier List](https://www.wildriftfire.com/tier-list) 的位置圖示。

Rift Matchups was created under Riot Games’ [Legal Jibber Jabber](https://www.riotgames.com/en/legal) policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.

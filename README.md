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
- 中文名採用 [《激鬥峽谷》台灣官網](https://wildrift.leagueoflegends.com/zh-tw/champions/)。英雄圖像為 Riot Games 資產，原始網址見 `data/portrait-sources.json`。

Rift Matchups was created under Riot Games’ [Legal Jibber Jabber](https://www.riotgames.com/en/legal) policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project.

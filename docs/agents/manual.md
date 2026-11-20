# Manual

這份檔案只記錄這個 repo 專屬的 manual 規則,通用原則留在 `problem-router:problem-router`。這個 repo 是 plugin marketplace,所以 manual 的讀者想知道的是各 plugin 與 skill 做什麼、彼此怎麼依賴、被依賴的對象升級時要注意什麼,而不是研究報告的四段式。

通用的寫法見 `problem-router:linting-a-manual` 的單頁規則與可讀性規則。

## 位置與切法

邊界對齊 plugin。

```
docs/manual/
├── index.md                 入口頁
├── dependencies.md          依賴圖與升級矩陣
└── <plugin>/
    ├── index.md             plugin 頁
    └── <skill>.md           skill 頁,每個 skill 一頁
```

## 章節結構

這個 repo 不使用 Introduction / Problem / Related work / Method 四段式,取捨的理由不寫在 manual,外包給 `docs/adr/`,manual 只連過去。

**入口頁 `docs/manual/index.md`**
1. 這是什麼
2. Plugin 清單
3. 安裝
4. 依賴圖與升級矩陣
5. 發佈與驗證

**plugin 頁 `docs/manual/<plugin>/index.md`**
1. 用途
2. 包含的 skill
3. 依賴
4. 升級注意
5. 與其他 plugin 的關係

**skill 頁 `docs/manual/<plugin>/<skill>.md`**
1. 觸發條件
2. 做什麼
3. 依賴
4. 升級注意
5. 與其他 skill、plugin 的關係 (選填)

「依賴」指缺了就不能運作的需求,「關係」則放其餘的互動,包含合作、牴觸、觸發條件重疊。

只有一個 skill 的第三方 plugin 不另寫 skill 頁，plugin 頁兼當 skill 頁，最後一節改成「與其他 skill、plugin 的關係」，因為那個 skill 的內容在上游，另寫一頁只是在抄上游。

變更紀錄不放在 manual,獨立寫成根目錄的 `CHANGELOG.md`,manual 需要時連過去。manual 寫的是現在的狀態，讀的人要的是直接看懂現況，不需要知道經過，所以「從 X 改成 Y」「某天退回某版」這類歷史只寫進 CHANGELOG。

## 不重複記錄

版本號、第三方項目釘選的 `ref` 或 `sha`、測過的依賴版本都有自己的來源檔案 (plugin 的 `.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`tested-dependencies.json`)。manual 只寫要去哪個檔案看，不抄數值，因為抄過來的數值會在下一次更新時過期

## 錨點與連結

- 錨點是小標題的原文,例如 `docs/manual/foo/bar.md#升級注意`
- 連結一律用標準 Markdown 相對路徑,例如 `[說明](../other-plugin/skill.md#升級注意)`
- 不用絕對路徑,也不用 wikilink,因為要在 GitHub 上直接可點

## 還沒寫完的標記

內文放 `<!-- TODO -->`,需要時附說明,例如 `<!-- TODO: 補升級注意 -->`。

給 `problem-router:linting-a-manual` 的比對字串:`<!-- TODO`

## 連結限制

- **manual 不該指向**：`docs/specs/`、`docs/superpowers/plans/`、`docs/spikes/`,因為它們是凍結的文件
- **允許沒有 inbound link 的頁面**：`docs/manual/index.md`、`docs/manual/dependencies.md`

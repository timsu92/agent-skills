# Manual

這份檔案只記錄這個 repo 專屬的 manual 規則,通用原則留在 `problem-router:problem-router`。

skill 本身放在 `plugins/`,寫給執行它的 agent 看。manual 的讀者是另外兩種人:要決定用不用、出事時要排查的使用者,以及要改 `plugins/` 的維護者 (人或 agent)。所以 manual 只寫**讀 skill 或設定檔讀不到的事**,不使用研究報告的四段式。

通用的寫法見 `problem-router:linting-a-manual` 的單頁規則與可讀性規則。

## 位置與切法

邊界對齊 plugin。

```
docs/manual/
├── index.md                 入口頁,給維護者
├── dependencies.md          依賴圖與升級矩陣
├── testing-skills.md        實際開 Claude Code session 驗收 skill
└── <plugin>/
    ├── index.md             plugin 頁
    └── <skill>.md           skill 頁,每個 skill 一頁
```

## 章節結構

這個 repo 不使用 Introduction / Problem / Related work / Method 四段式,取捨的理由不寫在 manual,外包給 `docs/adr/`,manual 只連過去。

**入口頁 `docs/manual/index.md`**:給維護者的入口。安裝、plugin 清單與開發指令寫在 README,這裡不重複
1. 各 plugin 的頁:只放連結,每個 plugin 做什麼寫在 README 的表
2. 發佈與驗證
3. 依賴圖與升級矩陣 (連到 `dependencies.md`)
4. 測試 skill 的行為 (連到 `testing-skills.md`)

**plugin 頁 `docs/manual/<plugin>/index.md`**
1. 用途:什麼情況用哪一支 skill
2. 維護注意:整個 plugin 共同的,例如調版本、跨 skill 共用的程式

**skill 頁 `docs/manual/<plugin>/<skill>.md`**
1. 什麼時候用:觸發條件,以及要不要人打指令。觸發條件跟別的 skill 重疊時也寫在這裡
2. 會動到什麼:它對檔案、tracker、分支與外部工具造成的改變,一條一行,只列改變什麼,怎麼做指向 SKILL.md
3. 需要什麼:缺了就不能運作的 plugin、CLI、權限與 repo 裡的檔案
4. 維護注意:改它時要一起改的地方、上游 skill 或外部工具變了要看什麼、怎麼驗證改動

**〈維護注意〉指名依賴**:每一條都指名它依賴的檔案或行為,例如「`render-drawio.py` 寫死了 viewer 在外掛裡的位置」,不寫「改的時候要小心」。這樣 `problem-router:linting-a-manual` 的漂移檢查驗得出哪一條過期了,筆記也不會一層層堆著沒人敢刪。

第三方 plugin 不另寫 skill 頁,不論它有幾支 skill,都由 plugin 頁兼當 skill 頁,照 skill 頁的四節寫,因為 skill 的內容在上游,另寫一頁只是在抄上游。

變更紀錄不放在 manual,獨立寫成根目錄的 `CHANGELOG.md`,manual 需要時連過去。manual 寫的是現在的狀態,讀的人要的是直接看懂現況,不需要知道經過,所以「從 X 改成 Y」「某天退回某版」這類歷史只寫進 CHANGELOG。

## 不重複記錄

**判準**:讀 skill 或設定檔就知道的事不寫,因為抄過來的副本會在下一次修改時過期。各種資訊的來源:

- **skill 讓 agent 做什麼、照什麼順序**:`plugins/<plugin>/skills/<skill>/`。manual 不重述步驟,需要時指向那裡
- **每個 plugin 裝出哪些 skill**:README 的表與 `scripts/install_test.sh`
- **為什麼這樣決定**:`docs/adr/`,manual 只連過去
- **經過與歷史**:`CHANGELOG.md`

版本號、第三方項目釘選的 `ref` 或 `sha`、測過的依賴版本都有自己的來源檔案 (plugin 的 `.claude-plugin/plugin.json`、`.claude-plugin/marketplace.json`、`tested-dependencies.json`)。manual 只寫要去哪個檔案看，不抄數值，因為抄過來的數值會在下一次更新時過期

## 錨點與連結

- 錨點是小標題的原文,例如 `docs/manual/foo/bar.md#維護注意`
- 連結一律用標準 Markdown 相對路徑,例如 `[說明](../other-plugin/skill.md#維護注意)`
- 不用絕對路徑,也不用 wikilink,因為要在 GitHub 上直接可點

## 還沒寫完的標記

內文放 `<!-- TODO -->`,需要時附說明,例如 `<!-- TODO: 補維護注意 -->`。

給 `problem-router:linting-a-manual` 的比對字串:`<!-- TODO`

## 連結限制

- **manual 不該指向**：`docs/specs/`、`docs/superpowers/plans/`、`docs/spikes/`,因為它們是凍結的文件
- **允許沒有 inbound link 的頁面**：`docs/manual/index.md`、`docs/manual/dependencies.md`

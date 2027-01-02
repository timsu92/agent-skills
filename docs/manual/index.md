# agent-skills manual

這份 manual 給維護這個 marketplace 的人看，只寫讀 skill 或設定檔讀不到的事，例如改某支 skill 時要一起改哪裡、上游變了要回頭看什麼。安裝、每個 plugin 做什麼與開發指令寫在 [README](../../README.md)，skill 本身在 `plugins/`。這份 manual 怎麼寫，見 [`docs/agents/manual.md`](../agents/manual.md)。

## 各 plugin 的頁

- [`problem-router`](problem-router/index.md)
- [`doc-formats`](doc-formats/index.md)
- [`tools`](tools/index.md)
- [`anatomy`](anatomy/index.md)
- [`pstack`](pstack/index.md)

## 發佈與驗證

一個改動要送到使用者手上，會經過下面四道關卡。前兩道守住這個 repo 自己的 plugin，後兩道讓第三方項目跟上上游：

- **版本號**：Claude Code 只有在 plugin 的 `version` 改變時才會送出更新，所以改了 plugin 就要調版本，規則見 [README 的開發](../../README.md#開發)。CI 會擋下忘記調版本的 PR
- **CI**：每個 PR 和 push 到 `main` 時，跑單元測試、`validate.py`、`claude plugin validate`，再把全部 plugin 實際裝進 Claude Code 和 Codex。兩者都裝最新版，不釘版本
- **第三方的追蹤方式**：第三方項目在 `.claude-plugin/marketplace.json` 裡寫 `ref` 就是追 release，寫 `sha` 就是追預設分支。新增項目時由 `check_third_party.py --track` 決定，上游有發 release 就追 release，沒有才追預設分支，之後不會換成另一種
- **每週檢查**：每週一的 `check-third-party` workflow 比對上游，寫 `ref` 的項目在上游發佈比目前更新的正式 release 時，寫 `sha` 的項目在預設分支有新 commit 時，開 `third-party/<name>` 分支的 PR 改那個值，附上這段期間的 release notes、commit 清單和比較連結。它不會退版，也不理 prerelease，PR 已經開著的話就更新那個 PR。寫了 `path` 的項目只安裝上游 repo 的某個資料夾，所以只有那個資料夾有變動時才開 PR，說明裡也只列動到它的 commit 與檔案，並標出我們點名的 skill 哪些改了。同一個 workflow 也檢查依賴，見[依賴出新版時](dependencies.md#依賴出新版時)。workflow 本身用到的 GitHub Actions 則由 Dependabot 每週檢查，因為 Dependabot 看不懂 plugin marketplace，所以第三方項目和依賴由這個 workflow 自己做

各第三方項目追哪一種、升級時還要注意什麼，見各自的 plugin 頁，例如 [anatomy 的維護注意](anatomy/index.md#維護注意)與 [pstack 的維護注意](pstack/index.md#維護注意)。

## 依賴圖與升級矩陣

這個 marketplace 的 plugin 依賴哪些外部 plugin、依賴出新版時要回頭檢查哪些 skill，以及選用的外部工具，記在[依賴圖與升級矩陣](dependencies.md)。

## 測試 skill 的行為

`tests/` 測的是 skill 附的腳本與它依賴的外部工具行為。要知道 agent 照著 skill 做會不會做對，見[測試 skill 的行為](testing-skills.md)，它寫怎麼開一個 Claude Code session 載入分支上的 skill 來驗收。

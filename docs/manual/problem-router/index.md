# problem-router

## 用途

把一件工作依規模送進對的 skill，並指出沿路哪些上游 skill 的預設做法要被覆寫。它把工作分成三層：

- **釐清層**：弄清楚要解決什麼，用 `mattpocock-skills` 的 grilling 或 wayfinder
- **spec 層**：一份 spec 描述一件要做的事，底下拆成多張 ticket，共用一條 integration branch (這份 spec 的整合分支)
- **ticket 層**：一張 ticket 寫一份 plan (實作計畫)，交給 `superpowers` 執行，做完 merge 回 integration branch

這套流程建立在 `superpowers` 和 `mattpocock-skills` 之上，本身不重寫它們，只負責接起來並補上它們沒管到的地方，例如 plan 做完之後回頭檢查上游文件、定期健檢 manual。

## 包含的 skill

四支 skill 分工如下，`problem-router` 是入口，其他三支是它在特定階段會叫到的：

- [`problem-router`](problem-router.md)：分流與三層流程本身
- [`setup-problem-router`](setup-problem-router.md)：在新 repo 上準備好流程需要的檔案、標籤與 skill，只跑一次
- [`closing-a-plan`](closing-a-plan.md)：一份 plan 做完之後，檢查它有沒有讓 spec、manual 或之後的 ticket 失真
- [`linting-a-manual`](linting-a-manual.md)：定期健檢整份 manual

## 依賴

`.claude-plugin/plugin.json` 宣告依賴 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`，因為 skill 裡直接點名它們的 skill，例如 `superpowers:writing-plans`、`mattpocock-skills:to-spec`。每支 skill 實際用到哪些，寫在各自的 skill 頁。

- **Claude Code**：安裝這個 plugin 時會一起裝好兩個依賴，前提是先加了官方 marketplace，見 [README 的安裝](../../../README.md#Claude%20Code)
- **Codex**：Codex 會忽略 plugin 的依賴，要自己從 `openai-curated-remote` 安裝，見 [README 的安裝](../../../README.md#Codex)

另外，流程需要 repo 裡有 `docs/agents/` 底下的幾份設定檔，由 `setup-problem-router` 準備。

## 升級注意

升級分成兩個方向，自己改這個 plugin 時看第一點，依賴出新版時看後兩點：

- 改了任何一支 skill 都要調高 plugin 的版本，規則見 [README 的開發](../../../README.md#開發)
- 依賴沒有寫版本範圍，新版本會自動送到使用者的機器上。每週檢查的 PR 會列出我們哪些 skill 用到它的哪些 skill，以及那些 skill 有沒有修改或被移除，見[依賴圖與升級矩陣](../index.md#依賴圖與升級矩陣)
- 這個 plugin 的 skill 有好幾處在覆寫上游 skill 的預設行為，例如 plan 的 header 要多兩個欄位、測試步驟改寫測試規格而不是測試程式碼。上游改了那些行為時，覆寫可能失效或變成多餘，所以 review 依賴的升級 PR 時，要連同各 skill 頁的「升級注意」一起看

## 與其他 plugin 的關係

和 `doc-formats`、`anatomy` 互不引用。`linting-a-manual` 認的錨點規則跟 `doc-formats` 的 `writing-obsidian-markdown` 一樣，都是 Obsidian 的寫法 (標題原文)，所以 manual 放在 Obsidian vault 裡時兩者不會互相打架。

# problem-router

## 用途

把一件工作依規模送進對的 skill，並指出沿路哪些上游 skill 的預設做法要被覆寫。它把工作分成三層：

- **釐清層**：弄清楚要解決什麼，用 `mattpocock-skills:grill-with-docs` 或 `mattpocock-skills:wayfinder`
- **spec 層**：一份 spec 描述一件要做的事，底下拆成多張 ticket，共用一條 integration branch (這份 spec 的整合分支)
- **ticket 層**：一張 ticket 寫一份 plan (實作計畫)，交給 `superpowers` 執行，做完 merge 回 integration branch

這套流程建立在 `superpowers` 和 `mattpocock-skills` 之上，本身不重寫它們，只負責接起來並補上它們沒管到的地方，例如 plan 做完之後回頭檢查上游文件、定期健檢 manual。

## 包含的 skill

五支 skill 分工如下，`problem-router` 是入口，其他四支是它在特定階段會叫到的，或是在它之前、之後要跑的：

- [`problem-router`](problem-router.md)：分流與三層流程本身
- [`setup-problem-router`](setup-problem-router.md)：在新 repo 上準備好流程需要的檔案、標籤與 skill，只跑一次
- [`upgrade-problem-router`](upgrade-problem-router.md)：problem-router 更新之後，把已經設定過的 repo 帶到新版
- [`closing-a-plan`](closing-a-plan.md)：一份 plan 做完之後，檢查它有沒有讓 spec、manual 或之後的 ticket 失真
- [`linting-a-manual`](linting-a-manual.md)：定期健檢整份 manual

## 依賴

`plugins/problem-router/.claude-plugin/plugin.json` 宣告依賴 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`，因為 skill 裡直接點名它們的 skill，例如 `superpowers:writing-plans`、`mattpocock-skills:to-spec`。每支 skill 實際用到哪些，寫在各自的 skill 頁。這兩個依賴測過的版本記在根目錄的 `tested-dependencies.json`。

- **Claude Code**：安裝這個 plugin 時會一起裝好兩個依賴，前提是先加了官方 marketplace，見 [README 的安裝](../../../README.md#Claude%20Code)
- **Codex**：Codex 會忽略 plugin 的依賴，要自己從 `openai-curated-remote` 安裝，見 [README 的安裝](../../../README.md#Codex)

另外，流程需要 repo 裡有 `docs/agents/` 底下的幾份設定檔，由 `setup-problem-router` 準備。

## 升級注意

升級分成兩個方向，自己改這個 plugin 時看第一點，依賴出新版時看後兩點：

- 改了任何一支 skill 都要調高 `plugins/problem-router/.claude-plugin/plugin.json` 的 `version`，規則見 [README 的開發](../../../README.md#開發)
- 依賴出新版時每週檢查會開 PR，見[依賴出新版時](../dependencies.md#依賴出新版時)。PR 裡的表格列出我們哪些 skill 用到這次改了的 skill，平常的對照見[升級矩陣](../dependencies.md#升級矩陣)
- 這個 plugin 有好幾處在覆寫上游 skill 的預設行為，上游改了那些行為時，覆寫可能失效或變成多餘，所以 review 依賴的升級 PR 時，要連同各 skill 頁的「升級注意」一起看，覆寫的細節集中在 [`problem-router` 的升級注意](problem-router.md#升級注意)

## 與其他 plugin 的關係

和 `doc-formats`、`anatomy` 互不引用。和 `doc-formats` 有兩處要保持一致，也就是錨點的寫法與缺 PyMuPDF 時的退路，見 [`linting-a-manual` 的關係一節](linting-a-manual.md#與其他%20skill、plugin%20的關係)。

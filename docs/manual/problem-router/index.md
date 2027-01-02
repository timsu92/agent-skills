# problem-router

## 用途

這個 plugin 在 `pstack`、`superpowers` 與 `mattpocock-skills` 之上，把一件工作依規模分成釐清、spec、ticket 三層走到 PR，並覆寫它們沿路不適用的預設。五支 skill 依使用的時機各管一段：

- [`setup-problem-router`](setup-problem-router.md)：一個 repo 第一次用這套流程之前跑一次，由人打指令
- [`problem-router`](problem-router.md)：每件工作的入口，開始一個功能、一次調查或修一個 bug 時用，接手或做完一張 ticket、想推翻已經決定的事、要先暫停時也是它
- [`closing-a-ticket`](closing-a-ticket.md)：一張 ticket 做完、關掉之前，檢查它有沒有讓 spec、manual 或其他還開著的 ticket 失真，並留下交接留言
- [`linting-a-manual`](linting-a-manual.md)：manual 長大了一截或某頁看起來過期時，健檢整份 manual
- [`upgrade-problem-router`](upgrade-problem-router.md)：plugin 更新之後，或重跑 `/mattpocock-skills:setup-matt-pocock-skills` 之後，把已經設定過的 repo 帶到現在的版本並補回不見的內容，由人打指令

plugin 裡還有一個 agent `problem-router:external-model`，任何 agent 都能派它去問 Claude 以外的模型一個問題，或讓那個模型在一個 worktree 裡改檔案，見 [`problem-router` 的什麼時候用](problem-router.md#什麼時候用)。

## 維護注意

- **調版本**：改了 `plugins/problem-router/` 底下任何檔案都要調高 `.claude-plugin/plugin.json` 的 `version`，規則見 [README 的開發](../../../README.md#開發)。這個值也是 `upgrade-problem-router` 比對 repo 版本記錄時的「現在的版本」，所以需要已經設定過的 repo 配合的變更，還要在 `migrations.md` 加上新版本的一節，見 [`upgrade-problem-router` 的維護注意](upgrade-problem-router.md#維護注意)
- **跨 skill 連結的檔案**：下面列的檔案被別支 skill 用相對路徑直接連，所以五支要留在同一個 plugin，搬家、改檔名或改被引用的小標題時，連過來的地方一起改：
  - `linting-a-manual` 的 `page-rules.md` 與 `readability.md`，`problem-router` 的 `SKILL.md`、`acceptance.md`、`clarify.md`、`ticket-layer.md` 連到它們，`setup-problem-router` 的 Step 5 引用 `page-rules.md`〈未完成的地方標在內文〉，`upgrade-problem-router` 的 `migrations.md` 逐節讀它們
  - `upgrade-problem-router` 的 `version-record.md`，`problem-router` 的 `SKILL.md` 與 `setup-problem-router` 的 Step 4 照它讀寫版本記錄
  - `upgrade-problem-router` 的 `resume-old-work.md`，`problem-router` 的 `SKILL.md` 分岔表連到它
  - `setup-problem-router` 的 `pending-questions.md`、`pull-requests.md` 與 `local-tracker.md`，`upgrade-problem-router` 的 `migrations.md` 照它們改 repo
  - `problem-router` 的 `ticket-layer.md`、`spec-layer.md`、`progress-file.md`、`pausing.md` 與 `clarify.md`，`closing-a-ticket` 的 `SKILL.md` 連到它們
  - `problem-router` 的 `SKILL.md`、`main-session.md`、`progress-file.md`、`ticket-layer.md`、`spec-layer.md` 與 `worktree-leftovers.sh`，`upgrade-problem-router` 的 `resume-old-work.md` 與 `migrations.md` 照它們轉換以前開始的工作，`setup-problem-router` 的 Step 1 也用 `progress-file.md` 找 plugin 的安裝路徑
- **上游的覆寫**：好幾支 skill 覆寫 `pstack`、`superpowers` 與 `mattpocock-skills` 的預設，上游一改，覆寫就可能失效或變成多餘。每週檢查在依賴出新版時開的 PR (見[依賴圖與升級矩陣](../dependencies.md)) 要連同每支 skill 頁的〈維護注意〉一起看，覆寫最多的在 [`problem-router` 的維護注意](problem-router.md#維護注意)
- **Codex CLI 與 Gemini 的 `agy`**：它們是選用的外部工具，不在每週檢查裡，改版時要重測什麼見 [`problem-router` 的維護注意](problem-router.md#維護注意)
- **與 `doc-formats` 的一致**：錨點的寫法與缺 PyMuPDF 時的 `uv` 退路兩處要跟 `doc-formats` 保持一致，見 [`linting-a-manual` 的維護注意](linting-a-manual.md#維護注意)
- **測試**：`tests/problem-router/` 只測 skill 附的腳本，其他檔案都是給 agent 讀的 markdown，只有 `scripts/validate.py` 的結構檢查。它不檢查 `agents/` 底下的 frontmatter，那要用 `claude plugin validate`，CI 也會跑。改了步驟之後 agent 會不會照著做，怎麼驗證看[測試 skill 的行為](../testing-skills.md)

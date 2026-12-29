# upgrade-problem-router

## 什麼時候用

一個用 [`setup-problem-router`](setup-problem-router.md) 設定過的 repo，在 problem-router 更新之後要跟上新版時。版本已經是最新、而 `docs/agents/issue-tracker.md` 的〈待決問題的操作〉或〈PR 的操作〉不見了的時候也跑它，例如重跑 `setup-matt-pocock-skills` 蓋掉了那份檔案之後，這時它只補缺的段落 (本地 markdown 的 tracker 整份被蓋掉時，換回 problem-router 的本地版)。它設了 `disable-model-invocation`，Claude Code 的模型不會自己叫它，要由人打 `/problem-router:upgrade-problem-router`。Codex 照樣把它列在給模型看的 skill 清單裡 (Codex CLI 0.180.0)，所以這個設定擋不住 Codex 的模型自己叫它。下面兩種情況 [`problem-router`](problem-router.md) 會提醒你來跑：

- `docs/agents/workflow.md` 的版本記錄 (repo 上次設定或升級時的 problem-router 版本) 比 plugin 舊，或根本沒有版本記錄
- 要暫停一張 ticket，而 `docs/agents/issue-tracker.md` 沒有〈待決問題的操作〉一節

repo 還沒有 `docs/agents/workflow.md` 時，它會請你改跑 `setup-problem-router`。

## 會動到什麼

- 改動之前先列出一張表請你確認，沒列在表上的不改
- `docs/agents/` 底下的檔案、`CLAUDE.md`、`AGENTS.md`，spec、plan、spike、ADR 不動
- tracker 每個 repo 上的標籤，可能新建、改名或補貼到還開著的 issue
- `docs/agents/workflow.md` 的版本記錄改成現在的版本，只補段落時不變
- 0.5.0 以前開始、還沒做完的 spec 或 ticket 只列給你看，issue、branch 與 worktree 都不動。等你叫 agent 接著做某一份時，[`problem-router`](problem-router.md) 才照 `resume-old-work.md` 轉換，那時會把 spec 全文搬進 issue 的本文、把 plan 與 ledger 的進度抄進進度檔，你說做完了而 branch 還沒 merge 的 ticket 會重新打開
- 要你自己做的事只會寫給你看，不替你執行，例如更新依賴的指令，以及以前的流程留下的 worktree 與文件資料夾要不要刪
- 不 commit，留給你照 repo 的慣例處理

## 需要什麼

下面三項在用到時缺不得：

- **`docs/agents/workflow.md`**：沒有它就當成還沒設定過
- **`mattpocock-skills:setup-matt-pocock-skills`**：遷移項目要改的 `issue-tracker.md` 不存在時，它會請你先跑這支補齊
- **tracker 的寫入權限**：遷移項目要在 tracker 上建標籤、改名或貼標籤時才需要

## 維護注意

- 這支要寫到 sonnet 也能做對，不必用到 opus，所以改了 `plugins/problem-router/skills/upgrade-problem-router/` 底下任何檔案之後，照[測試 skill 的行為](../testing-skills.md)用 sonnet 跑一次，結果正確才算完成。材料這樣準備：用 `git archive` 取出舊版的 plugin，照它的 `setup-problem-router` 設定一個用完就丟的 repo，升級之後跟直接用新版設定的比。另外一定要拿一份使用者手改過很多的 `workflow.md` 試，因為照範本寫的句子看不出它會不會改掉使用者自己的規則。版本相同而段落不見是另一條路，改到它時拿一個已經是最新版、`issue-tracker.md` 再被 `setup-matt-pocock-skills` 蓋掉的 repo 試
- Step 1 在版本相同時還要看兩節在不在，前提是 `mattpocock-skills:setup-matt-pocock-skills` 重跑時會重寫 `issue-tracker.md`，蓋掉 [`setup-problem-router`](setup-problem-router.md) 補的節。它改成保留那些節時，這條路可以重新評估
- 遷移項目怎麼加，也就是每次發版一節、改了舊項目的做法時在新版本加一項重查，規則見 [README 的開發](../../../README.md#開發)。`migrations.md` 的節以版本號為準，所以需要 repo 配合的變更，發版時 `plugin.json` 的 `version` 要跟新的那一節對得上
- 版本記錄那一行的格式寫在 `version-record.md`，[`setup-problem-router`](setup-problem-router.md) 的 Step 4 照它寫，`problem-router` 的 `SKILL.md` 照它比對，改格式時三處一起改，而且舊格式的 repo 要有遷移項目接得上
- `version-record.md` 用 `<skill-dir>/../../.claude-plugin/plugin.json` 讀現在的版本，依賴 Claude Code 與 Codex 都把整個 plugin 複製進快取。哪一邊改成只複製 skill 目錄，就讀不到版本
- 好幾個遷移項目的改法寫成「照 setup Step 幾」，也直接用 `setup-problem-router` 的 `pending-questions.md`、`pull-requests.md` 與 `local-tracker.md`，所以改 setup 的步驟或這幾份檔案，等於同時改了升級的結果
- 0.4.0 處理 `docs/agents/manual.md` 的那一項逐節讀 [`linting-a-manual`](linting-a-manual.md) 的 `page-rules.md` 與 `readability.md`，刪掉跟它們說得一樣的句子，所以改這兩份規則也改變了升級會刪什麼
- 0.4.4 改寫本地 tracker 覆寫句的那一項，理由是 `mattpocock-skills:code-review` 會到 `.scratch/` 找 spec。`code-review` 找 spec 的地方改了，要重看覆寫句還需不需要涵蓋那種情況
- `resume-old-work.md` 認得 superpowers 照計畫派工時寫的 ledger 放在 worktree 的 `.superpowers/sdd/` 底下，並靠其中的 `complete`、`Ruling:`、`paused` 判斷，也寫出 [`problem-router`](problem-router.md) 的進度檔要記哪幾種列、ticket 層是第幾步，那兩邊改了要一起改
- 哪些工作要轉換，由 `problem-router` 的 `SKILL.md` 分岔表看 issue、branch 與進度檔現在的樣子決定，升級時不留清單，因為清單漏了哪一件，那一件就不會轉換，而轉換完還要另外 commit 才拿得掉。所以轉換的每一步都要能重做一次而不弄壞東西，例如 spec issue 的本文已經是全文就不再搬。轉換到一半的靠進度檔的 `convert` 有沒有 `closed` 認出來。刻意把 spec 存成檔案的 repo 只在升級過之後才算，因為 0.4.7 的 setup 本來就會在 `workflow.md` 寫 spec 存在哪裡，還沒升級的看不出是不是刻意的
- `migrations.md` 0.5.0 提到不再使用的 superpowers skill 時不寫 `superpowers:` 前綴，因為寫了全名，[依賴對照表](../dependencies.md#升級矩陣)會把它們列成我們用到的 skill
- Step 2 把要改什麼寫進問題本身，因為 Claude Code 的 AskUserQuestion 對話框會蓋住前面的表，而表不放進問題，因為問題會被截短。這個工具的呈現方式改了，Step 2 的寫法要重看

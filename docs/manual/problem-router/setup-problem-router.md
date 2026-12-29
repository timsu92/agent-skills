# setup-problem-router

## 什麼時候用

一個 repo 第一次要用 [`problem-router`](problem-router.md) 之前跑一次。它設了 `disable-model-invocation`，Claude Code 的模型不會自己叫它，要由人打 `/problem-router:setup-problem-router`。Codex 照樣把它列在給模型看的 skill 清單裡 (Codex CLI 0.180.0)，所以這個設定擋不住 Codex 的模型自己叫它。`problem-router` 發現缺設定檔或標籤時會請你來跑。

之後只在三種情況重跑，其他設定直接改 `docs/agents/` 底下的檔案：

- 換 issue tracker
- 想從頭來過
- tracker 是本地 markdown，而你重跑了 `/mattpocock-skills:setup-matt-pocock-skills`，因為那支會把 `CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊改回指向 `.scratch/`

已經設定過、只是 plugin 更新了的 repo 改跑 [`upgrade-problem-router`](upgrade-problem-router.md)。

## 會動到什麼

- `docs/agents/issue-tracker.md` 缺〈待決問題的操作〉一節時，在最後附上 `pending-questions.md` 裡對應 tracker 的那一版。tracker 是 GitHub 或 GitLab 時，缺〈PR 的操作〉也從 `pull-requests.md` 附上
- tracker 是本地 markdown 時，`docs/agents/issue-tracker.md` 整份換成 `local-tracker.md`，mattpocock 本地版沒有的小節先問你要不要保留
- tracker 是本地 markdown 時，`.scratch/` 底下的 issue 問過你之後搬到新的位置，指向它們的連結一起改
- tracker 是本地 markdown 時，`CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊與 `docs/agents/` 其他檔案裡描述 tracker 位置的句子被改寫
- `docs/agents/triage-labels.md` 加上 `## Additional labels` 一節
- tracker 的每個 repo 上建出缺少的 triage、`wayfinder:*` 與 `spec`、`ticket` 標籤，意思相同、名字不同的舊標籤改名，已經貼了它的 issue 跟著換
- 新建 `docs/agents/workflow.md`，標題下方有版本記錄，有 manual 的 repo 另外新建 `docs/agents/manual.md`
- `CLAUDE.md` 或 `AGENTS.md` 加一節 `### Workflow`，兩個都沒有時問你要建哪一個

## 需要什麼

下面每一項都缺不得：

- **`mattpocock-skills:setup-matt-pocock-skills`**：產生 `issue-tracker.md`、`triage-labels.md`、`domain.md`，缺了這三份時它會請你先跑
- **tracker 的寫入權限**：在 GitHub 或 GitLab 上建標籤與改名，用的是 `gh` 或 `glab`

## 維護注意

- Step 1 用 `grep` 從 [`problem-router`](problem-router.md)、`closing-a-ticket` 與 `linting-a-manual` 的文字找出點名的 skill，指令寫死了這三個資料夾與五個 plugin 的名稱，所以多依賴一個 plugin，或多一支會點名別人的 skill 時，指令要跟著改
- Step 1 寫死了 `git` 要 2.36 以上，以及哪個 plugin 在哪個 marketplace。`problem-router` 用到更新的 git 功能，或某個依賴搬家時要一起改
- Step 4 的題目對應到 `problem-router` 去 `workflow.md` 找的東西：第 2 題的 branch 名稱由 `progress-file.md` 拿來當進度檔的檔名，所以題目要求最後一段不重複。第 8 題要寫出「整份 spec 只跑一次」這幾個字，因為 `spec-layer.md` 與 `ticket-layer.md` 用它認出那些測試
- Step 4 不問 spec、plan、spike 的路徑，因為 `workflow.md` 會覆寫 skill，寫了路徑 agent 就會多寫一份檔案
- Step 2 依賴 `mattpocock-skills:setup-matt-pocock-skills` 產出的樣子，也就是 `issue-tracker.md` 第一行的 `# Issue tracker: <種類>`、本地版的 `.scratch/<feature-slug>/` 與 `Status:`、`Type:` 行，以及 `## Agent skills` 區塊。這些一變，判斷就會失準
- 改寫 `## Agent skills` 區塊，是因為 `mattpocock-skills:implement`、`mattpocock-skills:triage`、`mattpocock-skills:code-review` 不寫出 tracker 檔的檔名，靠這個每個 turn 都載入的區塊找到它。它們改成直接寫出檔名時，這一步可以重新評估
- `mattpocock-skills:to-tickets` 寫到 `.scratch/`、`mattpocock-skills:code-review` 到 `.scratch/` 找 spec，這兩種情況靠 `local-tracker.md` 開頭那句「一律改照這份」蓋過去，上游多了別種寫死 `.scratch/` 的地方時，要看那句涵不涵蓋得到
- 不要加 `.scratch/README.md` 當路標，因為 skill 叫 agent 建檔時，agent 不會先列資料夾，而建出 `.scratch/` 反而讓錯的位置看起來是對的
- `pending-questions.md` 的 GitHub 與 GitLab 兩版寫死了 `gh`、`glab` 的參數與輸出格式，這兩個 CLI 改了，那一版就要跟著改。GitLab 版的指令與 note 連結沒有在真的 GitLab issue 上確認過，所以第一次在 GitLab repo 暫停 ticket 時要看連結有沒有跳到那則 note
- `pending-questions.md` 打勾用的 `awk` 容許行尾的 `\r`，因為本文可能是 CRLF 換行，拿掉之後那種本文會找不到要打勾的那一行。gawk 與 mawk 上用兩種換行實測過，busybox awk 沒有
- 標題 `## 待決問題的操作` 同時是 `SKILL.md` Step 2 判斷「已經有這一節」的字串、`pending-questions.md` 三版的標題、`upgrade-problem-router` 的 `SKILL.md` Step 1 與 `migrations.md` 找的字串，以及 `problem-router` 的 `pausing.md` 指向的地方，改標題時這幾處一起改。已經設定過的 repo 的 `issue-tracker.md` 裡還是舊標題，所以 `upgrade-problem-router` 的 `migrations.md` 要加一項把它改過來
- `pull-requests.md` 寫死了 `gh pr` 與 `glab mr` 的參數，它有哪幾個操作看的是 `problem-router` 的 `acceptance.md` 開 PR 時要做什麼，兩邊有一邊變了就要一起看。GitLab 那一版只對過 `glab` 1.139 的說明，沒有對真的 GitLab 跑過
- 標題 `## PR 的操作` 同時寫在 `SKILL.md` Step 2、`pull-requests.md` 的兩版、`upgrade-problem-router` 的 `SKILL.md` Step 1 與 `migrations.md` 0.5.0，改標題時一起改，並替已經設定過的 repo 加一個遷移項目
- 標題 `## 檔案的位置與編號` 是 `SKILL.md` Step 2、`upgrade-problem-router` 的 `SKILL.md` Step 1 與 `migrations.md` 0.4.3、0.4.4 判斷 `issue-tracker.md` 已經是 problem-router 本地版的字串，改 `local-tracker.md` 的這個標題時要一起改
- Step 5 問出的未完成標記字串與連結旗標的值，是 [`linting-a-manual`](linting-a-manual.md) 的 `check-links.py` 要用的值，指令由那支自己組，所以那支的旗標改了，Step 5 的題目要跟著改
- 這裡的改動需要已經設定過的 repo 配合時，`upgrade-problem-router` 的 `migrations.md` 也要加一項，見 [upgrade-problem-router 的維護注意](upgrade-problem-router.md#維護注意)

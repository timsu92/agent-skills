# problem-router

## 什麼時候用

開始一個功能、一次調查或修一個 bug 時，模型會自己叫它，你也可以直接叫。它是這個 plugin 的入口，其他四支 skill 多半由它指過去，見 [plugin 頁的用途](index.md#用途)。

它的觸發條件跟下面三種 skill 重疊，重疊時各自的分工是：

- **`mattpocock-skills:wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`、`implement`**：這五支只有人能觸發，所以分流落在它們時，它說出要打的全名，例如 `/mattpocock-skills:grill-with-docs`，然後等你打
- **`superpowers:brainstorming`**：它也說開始做新東西之前要用，但這套流程的釐清走 `mattpocock-skills:grill-with-docs`，brainstorming 只被借用目錄裡的 `visual-companion.md`
- **[`linting-a-manual`](linting-a-manual.md)**：manual 長大了一截或某頁看起來過期時，它把工作轉給那支

## 會動到什麼

- tracker 上開 issue 並貼種類標籤 `spec`、`ticket`，小變更的 issue 由它自己開，spec 與 ticket 由 `mattpocock-skills:to-spec`、`mattpocock-skills:to-tickets` 開
- review 找到這次改動以前就有的問題時，另開一張 issue，貼 `needs-triage` 角色的標籤
- 要人決定的事寫成 tracker 上的一則 comment，並在 ticket 或 spec issue 本文的〈待決問題〉節加一行 checklist，session 照樣做別的 ticket，理由見 [ADR 0001](../../adr/0001-pause-the-ticket-not-the-session.md)
- harness 有推播工具時，暫停一張 ticket 就發一次推播通知
- spec issue 或小變更的 issue 上多出固定的 comment，也就是不用 Codex 或恢復使用的紀錄，以及 `## spec 層 review 的紀錄` 或 `## 小變更 review 的紀錄`
- 從長期主線開 integration branch、ticket 分支與 worktree，ticket 做完在本機 merge 回 integration branch，最後開 PR、關 issue
- `superpowers:writing-plans` 寫的 plan header 的 `**Spec:**` 帶錨點，另外多了 `**Ticket:**`、`**Base:**`
- spec 層與小變更在 checkout 根目錄建 `.superpowers/codex/`，裡面放一個內容是 `*` 的 `.gitignore`
- 改到 manual 描述的行為時，在同一條分支改 manual
- 每個 review 點在背景跑一次 Codex，一次最久 50 分鐘，花的是你的 Codex 用量
- Codex 在 container 裡與 sandbox 起不來的 host 上不用 sandbox (Codex 限制自己能讀寫什麼的隔離機制)，以你的身分跑，沒有寫入限制，也不要求核准，理由見 [ADR 0002](../../adr/0002-bypass-codex-sandbox-that-cannot-start.md)

## 需要什麼

缺了前三項流程就走不下去，Codex 則是選用的：

- **`superpowers` 與 `mattpocock-skills`**：plugin 的依賴，在 Codex 上要自己裝，見 [README 的安裝](../../../README.md#安裝)。點名了哪幾支 skill，見[依賴圖與升級矩陣](../dependencies.md)
- **repo 的設定**：`docs/agents/` 的 `workflow.md`、`issue-tracker.md` (含〈待決問題的操作〉一節)、`triage-labels.md`、`domain.md`，有 manual 的 repo 再加 `manual.md`，以及 tracker 上的 triage、`wayfinder:*` 與種類標籤。缺了它會請你跑 [`setup-problem-router`](setup-problem-router.md)，`workflow.md` 記的版本比 plugin 舊時會提醒你跑 [`upgrade-problem-router`](upgrade-problem-router.md)
- **Python 3**：跑 `codex-review.py`，每個 session 開工都會跑它的 `check`，只用標準函式庫
- **Codex CLI (`codex`)**：每個 review 點的第二個 reviewer。沒裝或沒登入時，不論是開工時還是中途，session 整個停下來問你要安裝、登入還是不用 Codex 繼續。選了不用，這個 session 的 review 點只剩 subagent reviewer，比較兩種做法改由一個用最強模型的 subagent 做。流程本身跑在 Codex 裡時不呼叫也不問，Codex 跑失敗、撞到用量上限或逾時則只略過那一次，不通知你

想知道自己的 host 屬於哪一種，就跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true`，結束碼不是 0 而且印出 `bwrap:` 開頭的行，就是 sandbox 起不來。bwrap 是 Codex 用來建 sandbox 的工具，Ubuntu 24.04 以後預設不讓它建 user namespace (Linux 讓程式在自己的隔離範圍裡當管理者的功能)，所以要讓 Codex 保持唯讀，就給 bwrap 一份 AppArmor profile (Linux 限制單一程式能做什麼的設定)，或在整台機器允許 unprivileged user namespaces。host 上真的沒用 sandbox 時，結束一份 spec 或小變更的報告會說一次「Codex 在這台機器上沒有 sandbox」，ticket 的 resolution comment 或那份 review 紀錄裡也有這一句。container 裡不說，因為那裡本來就不期待 sandbox 能用。

## 維護注意

**上游的覆寫**：依賴的升級 PR 裡出現下面任何一種變動，都要回頭看括號裡的檔案，因為那裡的覆寫可能失效或變成多餘：

- 被點名的 skill 改名或被移除，每週檢查的 PR 會標出「新版沒有這個 skill」
- `superpowers:writing-plans` 的 plan header 格式變了 (`ticket-layer.md`〈1. header〉)，而 [`closing-a-plan`](closing-a-plan.md)、`codex-review.md` 的 `--base` 與 `superpowers:finishing-a-development-branch` 的 Step 3 都讀 `**Spec:**`、`**Ticket:**`、`**Base:**` 這三個欄位
- `superpowers:writing-plans` 對測試步驟的要求變了 (`ticket-layer.md`〈2. 測試步驟寫測試規格〉)
- 那五支 `mattpocock-skills` 改成模型也能觸發，或別支改成只有人能觸發 (`SKILL.md`〈Step 1：分岔〉)
- `mattpocock-skills:implement` 不再在最後跑 `mattpocock-skills:code-review` (`SKILL.md`〈小變更〉步驟 3)，因為小變更的 Codex、findings 的處理與 `## 小變更 review 的紀錄` 都掛在那一次上
- `superpowers:brainstorming` 搬動或改名了 `visual-companion.md` (`clarify.md` 與 `setup-problem-router` 的 Step 1)
- `superpowers:subagent-driven-development` 的 `references/fix-loop.md`、`references/cannot-verify.md`，或 `mattpocock-skills:code-review` 的 Standards、Spec sub-agent 改了做法 (`findings.md`)，因為分類加在它們之上，回報欄位也貼進它們的 prompt
- `superpowers:subagent-driven-development` 改了「只有四種情況會停」的措辭或位置 (`pausing.md`〈覆寫 SDD 的三個地方〉)，它逐處覆寫 `SKILL.md`〈Rulings, not stalls〉、`references/fix-loop.md`〈The breaker〉與 `references/final-review.md` 的原文
- GitHub、GitLab 的 `Closes` 這類關鍵字不再接受跨 repo 的寫法 (`spec-layer.md`〈引用 issue〉)，依據是 [GitHub](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) 與 [GitLab](https://docs.gitlab.com/user/project/issues/managing_issues/) 的文件

**檔案之間的耦合**：下面每一組改一邊就要改另一邊：

- `ticket-layer.md` 裡 ledger 的 `Override:` 那一行抄了 `codex-review.md` 的等級對應、`codex-task-<N>.txt` 與 `codex-final.txt` 的檔名、re-review 什麼時候讓 Codex 加入，以及 `Codex off for this session`
- `codex-review.py review` 讀 `findings.md` 的 `## 派 reviewer 時附上的回報欄位` 底下的 fenced block，標題改了或沒有 fenced block 時，Codex 能用的情況下以結束碼 1 停下，刻意不當成 `skipped error`，因為少了回報欄位的 review 不能默默照跑。兩個檔案也要留在同一個資料夾
- `compare-schema.json` 不允許多餘的欄位，`implementer`、`reviewer`、`recommendation`、`reason` 都必填，`recommendation` 只能是三個值之一，而腳本只檢查答案是 JSON 物件而且有這四個欄位，不檢查型別與值
- `codex-review.md`〈沒有 sandbox 時的通知〉與 [`closing-a-plan`](closing-a-plan.md) 用 `grep '^codex-review.py: codex ran without its sandbox'` 找的那一行，是 `codex-review.py` 的 `SANDBOX_NOTE` 開頭

**Codex CLI 的行為**：Codex CLI 不在每週檢查裡，要自己留意它改版，而且 `tests/problem-router/problem-router/test_codex_review.py` 用假的 `codex` 跑，真的 CLI 變了測試也不會紅，所以要照 [`docs/agents/workflow.md`〈Codex CLI 改版時的重測〉](../../agents/workflow.md#Codex%20CLI%20改版時的重測) 在 Docker 裡重測。`codex-review.py` 依賴的是下面這幾項：

- `codex exec review` 用 `--base`、`--commit` 選範圍。`--base` 不能同時帶 prompt，所以 spec 與 plan 的路徑、回報欄位，以及 re-review 的 findings 與 brief 路徑都走 `-c developer_instructions=...`
- `-c project_doc_fallback_filenames=["CLAUDE.md"]` 讓 Codex 讀 `CLAUDE.md`
- 預設帶 `-c sandbox_mode="read-only"`，在 container 與 sandbox 起不來的 host 改帶 `--dangerously-bypass-approvals-and-sandbox`。sandbox 在跑的時候才起不來時，`codex exec` 仍以結束碼 0 結束，只在 stderr 留一行 `bwrap:` 開頭的訊息，所以腳本靠這一行判成 `skipped error`，`compare` 也一樣，那一次比較改派 subagent
- `review` 與 `compare` 在 container 外開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox，它不跑模型也不需要登入。腳本只在它以非 0 結束、而且 stderr 有 `bwrap:` 開頭的行時才不用 sandbox，所以這個子指令、它的結束碼或那一行一變，腳本就判不出 sandbox 起不來，退回開跑之後的 `skipped error`。這一項只在 Docker 裡測過，Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 印的是不是同一行還沒驗證
- 判斷在不在 container 時，除了 `/.dockerenv` 與 `/run/.containerenv`，也讀 `/run/systemd/container`，因為 LXC 沒有前兩個檔案，依據是 systemd 的 Container Interface 文件寫到 systemd 會把 container manager 的名字複製進這個檔案。WSL 2 上它的內容是 `wsl` (在 WSL 2 的 Ubuntu 實際看過，WSL 1 沒驗證)，而 WSL 2 是一整台 VM，所以腳本把 `wsl` 當成 host。文件沒說其他 host 上沒有這個檔案，那是腳本的假設，某個 host 上有而且內容不是 `wsl` 時，腳本會把它當成 container，那一次 Codex 不用 sandbox 跑，stderr 也沒有說明
- `-o` (`--output-last-message`) 把最後一則訊息寫進檔案，腳本把這個檔案當原文。stdout 也是同一則訊息，腳本不讀它而接到 DEVNULL，背景執行才不會因為 pipe 塞滿而卡住。進度與錯誤都在 stderr，所以用量上限的比對讀的是 stderr
- `compare` 用 `codex exec` (不是 `codex exec review`)，比較請求以位置參數給，只放說明檔的路徑不放內容，`--output-schema` 指向 `compare-schema.json` 限定答案的形狀，`-o` 同上。CLI 對 schema 的限制或 `-o` 的內容形狀一變，腳本不一定看得出來，因為它只檢查四個欄位在不在
- 在 Docker 裡重測 `compare` 時，要像腳本一樣關掉 sandbox 才測得出有內容的答案，因為 container 裡 read-only 的 sandbox 起不來時，Codex 讀不到說明檔，會以結束碼 0 回一份空的 `undecided`
- `codex login status` 的結束碼，0 是已登入，非 0 是沒登入
- `codex exec review` 或 `codex exec` 非 0 結束，而且 stderr 或 `-o` 的文字含 `usage limit`，就當撞到用量上限。真的撞到上限時的結束碼與輸出還沒驗證過，所以比對放得很寬，措辭變了就比對不到，會回 `skipped error` 而不等重置
- `codex app-server` 以標準輸入輸出講 JSON-RPC，腳本依序送 `initialize`、`initialized` 通知與 `account/rateLimits/read`，從回應 `rateLimits` 的 `primary` 與 `secondary` 取 `resetsAt` (epoch 秒) 與 `usedPercent`。參數或回應的形狀變了，腳本讀不到 `resetsAt`，就不等重置而回 `skipped rate-limited`。回應裡有帳號 ID，腳本不印它
- 環境變數 `CODEX_THREAD_ID`、`CODEX_SESSION_ID` 有值就代表跑在 Codex 裡

**50 分鐘的總上限**：一次 `review` 或 `compare` 最久 50 分鐘，是為了讓等待不碰到 prompt cache 的一小時並留 10 分鐘的餘裕，session 也不會閒置到 auto compact，所以調整 `codex-review.py` 的各段上限時，總和不要超過它。

**驗證**：改了 `codex-review.py` 之後跑 `python3 -m unittest discover -s tests`，其他檔案是給 agent 讀的 markdown，沒有測試。

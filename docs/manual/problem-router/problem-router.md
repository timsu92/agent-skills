# problem-router

## 什麼時候用

開始一個功能、一次調查或修一個 bug 時，模型會自己叫它，你也可以直接叫。它是這個 plugin 的入口，其他四支 skill 多半由它指過去，見 [plugin 頁的用途](index.md#用途)。

它的觸發條件跟下面三種 skill 重疊，重疊時各自的分工是：

- **`mattpocock-skills:wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`、`implement`**：這五支只有人能觸發，所以分流落在它們時，它說出要打的全名，例如 `/mattpocock-skills:grill-with-docs`，然後等你打
- **`superpowers:brainstorming`**：它也說開始做新東西之前要用，但這套流程的釐清走 `mattpocock-skills:grill-with-docs`，brainstorming 只被借用目錄裡的 `visual-companion.md`
- **[`linting-a-manual`](linting-a-manual.md)**：manual 長大了一截或某頁看起來過期時，它把工作轉給那支

`problem-router:external-model` 是這個 plugin 的 agent，不經過這支 skill 也能派。要 Claude 以外的模型回答一個問題，或在一個 worktree 裡改檔案時，任何 agent 都可以給它一個問題檔，你也可以直接說「用 problem-router 的外部模型 agent 問 Codex」，或「開一個 worktree，讓 Codex 在裡面改」。可以派給 Codex 或 Gemini。怎麼派、每種狀態的意思寫在 skill 資料夾的 `external-models.md`。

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
- review 時，Codex 在 container 裡與 sandbox 起不來的 host 上不用 sandbox (Codex 限制自己能讀寫什麼的隔離機制)，以你的身分跑，沒有寫入限制，也不要求核准，理由見 [ADR 0002](../../adr/0002-bypass-codex-sandbox-that-cannot-start.md)
- 派 `problem-router:external-model` 時，外部模型的回答寫進派的人指定的路徑，那裡已經有檔案、資料夾或 symlink 時不會跑，什麼都不蓋掉也不刪掉。路徑是型號設定檔或登入檔的位置時，即使那個檔案還不存在也不會跑。一次最久 50 分鐘，花的是你的 Codex 或 Gemini 用量，加上一個 Haiku subagent 的少量 Claude 用量
- 問題檔的內容與模型讀過的檔案會送到 OpenAI 或 Google。問 Gemini 時還會送出那個資料夾的檔案清單，也就是檔案的名稱，不含 git 忽略的檔案
- 派它改檔案時，外部模型改得到的只有派的人指定的那個 worktree，改不到主 checkout、別的 worktree、`/tmp`、家目錄，也改不到那個 worktree 的 `.git`。sandbox 起不來時不會跑。例外是在 container 裡派 Codex 時可以不用 sandbox，那時它改得到 container 裡的任何檔案，回報裡會寫明這次沒有用 sandbox，理由見 [ADR 0005](../../adr/0005-sandbox-required-to-write.md)。它不會 commit，由派的人看過 diff 再 commit
- 改檔案之前，worktree 裡跟外面共用內容的檔案 (hard link) 會先換成自己的一份，因為改其中一個名稱，另一個名稱的內容也跟著變。uv 與 pnpm 裝的套件就是這樣連到家目錄的快取，所以那個 worktree 的 `.venv` 或 `node_modules` 會多佔磁碟空間，最多是那些套件的大小。裡面有讀不了的資料夾時不會跑，並告訴 agent 是哪一個，因為看不出裡面有沒有這種檔案，而模型仍可能打開它們
- 改完之後，腳本會檢查 worktree 裡有沒有多出或改到 git 會拿來執行程式的東西，例如子資料夾裡多了一個 `.git`。有的話回報 `unsafe git`，而 agent 會告訴你是哪些路徑，不會自己刪。你看過之前，不要在那個 worktree 跑任何 git 指令，編輯器的 git 面板也會跑，所以也先不要用編輯器打開它
- 你從啟動了 worktree 裡的 `.venv` 的終端機開 Claude Code 時，`PATH` 有 worktree 裡的資料夾，外部模型寫進去的程式會蓋掉系統的指令。所以跑的時候腳本不從那裡找任何程式 (`codex` 只裝在那裡就算沒裝)，跑完發現那裡多了或改了 `git` 或跟系統指令同名的程式時，一樣回報 `unsafe git`
- 外部模型改到被 git 忽略的檔案時，例如 `node_modules` 裡的套件，回報會列出是哪些，因為 `git status` 看不到，commit 裡也不會有
- 那個 agent 的「只回答」模式改不到其他檔案，也寫不到 GitHub 這類外部服務。問 Codex 時的做法是 Codex 一定在唯讀的 sandbox 裡跑，而且那一次不載入你的 `config.toml`、hook、放行規則、外掛與 ChatGPT 的連接器，所以你在 `config.toml` 設的型號與 MCP server 對它沒有作用。`/etc/codex/` 裡給整台機器的設定會照樣載入，所以能從指令列關掉的在那一次會被關掉，其餘的只要有一項不能確定無害就不跑。例外是 Codex 照常把自己的 session 紀錄寫進 `~/.codex`。改檔案時也一樣關掉這些，另外 Codex 會在 `/dev/shm` 留下一個 `codex-bwrap-` 開頭的小資料夾，那是它自己記錄 sandbox 用的
- 問 Gemini 時，整個 `agy` (Gemini 的命令列工具) 在唯讀的 sandbox 裡跑，模型只有讀檔的工具。除了指定的資料夾，它只看得到系統的 `/usr` 與 `/etc`，所以家目錄、`/tmp`、`/opt`、`/srv`、`/var` 與 `/mnt` 裡的檔案都讀不到，除非指定的資料夾就在裡面。repo 自帶的 hook 與 MCP server 不會啟動，你在 `~/.gemini` 的設定與外掛也不會載入。`~/.gemini` 裡什麼都不會改，所以那一次的對話不會出現在 `agy` 的紀錄裡

## 需要什麼

缺了前三項流程就走不下去，Codex 則是選用的：

- **`superpowers` 與 `mattpocock-skills`**：plugin 的依賴，在 Codex 上要自己裝，見 [README 的安裝](../../../README.md#安裝)。點名了哪幾支 skill，見[依賴圖與升級矩陣](../dependencies.md)
- **repo 的設定**：`docs/agents/` 的 `workflow.md`、`issue-tracker.md` (含〈待決問題的操作〉一節)、`triage-labels.md`、`domain.md`，有 manual 的 repo 再加 `manual.md`，以及 tracker 上的 triage、`wayfinder:*` 與種類標籤。缺了它會請你跑 [`setup-problem-router`](setup-problem-router.md)，`workflow.md` 記的版本比 plugin 舊時會提醒你跑 [`upgrade-problem-router`](upgrade-problem-router.md)
- **Python 3**：跑 `codex-review.py`，每個 session 開工都會跑它的 `check`，只用標準函式庫
- **Codex CLI (`codex`)**：每個 review 點的第二個 reviewer，`problem-router:external-model` 問 Codex 與讓 Codex 改檔案時也用它。沒裝或沒登入時，不論是開工時還是中途，session 整個停下來問你要安裝、登入還是不用 Codex 繼續。選了不用，這個 session 的 review 點只剩 subagent reviewer，比較兩種做法改由一個用最強模型的 subagent 做。流程本身跑在 Codex 裡時不呼叫也不問，Codex 跑失敗、撞到用量上限或逾時則只略過那一次，不通知你。`problem-router:external-model` 缺了它或在這台機器跑不起來時只是略過，不停下來問
- **Gemini 的命令列工具 (`agy`) 與 `bwrap`**：只有要用 `problem-router:external-model` 問 Gemini 時才需要，缺了就略過，不停下來問。`bwrap` 在 Ubuntu 與 Debian 上的套件名稱是 `bubblewrap`，裝了之後跑 `bwrap --ro-bind / / --unshare-pid --proc /proc true`，沒有印錯誤就是起得來，印了錯誤就照下面的〈讓 sandbox 在 Ubuntu 24.04 以後起得來〉做。`agy` 的執行檔可以放在任何地方，`git` 則要有一份裝在 `/usr` 底下，因為腳本不用別處的 (例如 Homebrew 裝的)。`/usr` 底下沒有 `git` 時，腳本分不出哪些檔案被 git 忽略，會把它們的名稱也列進清單。登入要存在 `~/.gemini` 的檔案裡，因為在 sandbox 裡連不到桌面的 keyring。登入只存在 keyring 的機器會回報 `skipped not-logged-in`，這時設環境變數 `AGY_CLI_FORCE_FILE_TOKEN_STORAGE=1` 再跑一次 `agy login` 應該就會存成檔案 (沒有實測)。要經過代理伺服器才能上網時，`HTTPS_PROXY`、`HTTP_PROXY` 與 `NO_PROXY` 會照樣傳進去，其他環境變數都不會
- **`problem-router:external-model` 要的 sandbox**：Codex 或 Gemini 的 sandbox 起不來時它直接回報 `blocked no-sandbox`，不像 review 會改成不用 sandbox 跑，在 container 裡也一樣，因為它的保證就是改不到檔案。只有一個例外，在 container 裡派 Codex 改檔案時會不用 sandbox 照樣跑。toolbox 與 distrobox 跟本機共用家目錄，所以不算 container。派 Codex 改檔案還需要 Linux 的 `/dev/shm`，所以在 macOS 上會是 `blocked no-sandbox` (沒有實測)。讓 sandbox 起得來的做法見下面的〈讓 sandbox 在 Ubuntu 24.04 以後起得來〉
- **改檔案時要一個 worktree 與 `git`**：派 `problem-router:external-model` 的那個 session 照 `external-models.md` 自己用 `git worktree add` 建，你不用準備。Codex 在 sandbox 裡改檔案時沒有網路，所以它派之前要先在那個 worktree 裡裝好套件
- **`/etc/codex/` 裡只有確定無害的設定**：大多數機器沒有這個資料夾，有的話通常是公司管理的電腦，沒有的機器不受影響。常見的公司設定照樣能跑，例如指定型號、思考程度、sandbox 與核准的方式、遙測、登入方式、禁止讀的檔案。`config.toml` 的 MCP server、`notify`、信任的資料夾、交給另一個模型核准 (`auto_review`) 與打開的功能也不影響，因為那一次會先關掉。出現清單以外的項目時，`problem-router:external-model` 回報 `blocked machine-settings` 並指出是哪個檔案的哪一項，例如 `managed_config.toml` 或 `requirements.toml` 只准由另一個模型核准，或任何一個檔案關掉 `shell_tool`、設了自訂的模型供應商或權限設定檔 (`allowed_permission_profiles`)，而 `rules/` 裡只要有 `.rules` 檔就算，不看規則的內容。改檔案時多擋一種，也就是 `managed_config.toml` 或 `requirements.toml` 讓 sandbox 多寫別的資料夾、開網路、寫得到暫存資料夾，或只准唯讀。讀這些檔案要 Python 3.11 以上，讀不懂也一樣回報
- **`~/.config/problem-router/external-models.json` (選用)**：你想讓外部模型固定用哪個型號與思考程度時才需要，格式見 `external-models.md`。檔案寫錯時那一次不會跑，並回報哪裡錯，不會改用預設。型號寫錯或已經下架時，要等 Codex 或 Gemini 拒絕才知道，那一次回報 `skipped error`，session 會把它的訊息轉告你
- **執行 `python3` 的權限**：`problem-router:external-model` 在背景跑一條 `python3` 指令，在會逐項詢問的權限模式下，每派一次就在主 session 問你一次。被拒絕時它回報 `failed` 與拒絕的訊息，不會換別的方式跑

想知道自己的 host 屬於哪一種，就跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true`，結束碼不是 0 而且印出 `bwrap:` 開頭的行，就是 sandbox 起不來。bwrap 是 Codex 用來建 sandbox 的工具，問 Gemini 時也用它，Ubuntu 24.04 以後預設不讓它建 user namespace (Linux 讓程式在自己的隔離範圍裡當管理者的功能)，所以要讓 Codex 保持唯讀，就給 bwrap 一份 AppArmor profile (Linux 限制單一程式能做什麼的設定)，或在整台機器允許 unprivileged user namespaces。做法見下一節。host 上真的沒用 sandbox 時，結束一份 spec 或小變更的報告會說一次「Codex 在這台機器上沒有 sandbox」，ticket 的 resolution comment 或那份 review 紀錄裡也有這一句。container 裡不說，因為那裡本來就不期待 sandbox 能用。

### 讓 sandbox 在 Ubuntu 24.04 以後起得來

Ubuntu 24.04 的套件 `apparmor-profiles` 裡有一份現成的 profile，讓 `bwrap` 建得了 user namespace，但它預設不啟用，要自己複製過去再載入：

```bash
sudo apt install bubblewrap apparmor-profiles
sudo cp /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/
sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
```

這三行沒有在一台全新的機器上從頭跑過。確認過的是 Ubuntu 24.04 的那個套件裡有這個檔案，而且內容跟一台 sandbox 起得來的機器上正在用的完全相同。profile 放在 `/etc/apparmor.d/`，所以重開機後仍然有效。做完再跑一次上面檢查 `bwrap` 的那一行，沒有印錯誤就好了。

Ubuntu 26.04 已經內建這份 profile，只要裝 `bubblewrap`，不用跑後面兩行，而且照著跑 `cp` 會找不到檔案。這是看套件內容得知的，沒有在 26.04 上試過。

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
- `codex-review.py` 與 `external-model.py` 都從同一個資料夾的 `external_cli.py` 拿共用的部分 (啟動與停掉外部程式、登入檢查、判斷 container 與 sandbox、時間上限、等用量重置)，所以三個檔案要留在一起，改 `external_cli.py` 就是同時改兩支。`external-model.py` 另外從 `worktree.py` 拿改檔案前後的檢查，它也要留在同一個資料夾。兩支腳本會自己把那個資料夾加進 Python 的搜尋路徑並關掉 bytecode，少了前者，Python 的 safe-path 模式下會找不到模組，少了後者，安裝好的 plugin 資料夾會多出 `__pycache__`
- `agents/external-model.md` 寫了 `external-model.py` 在 plugin 裡的路徑與它的參數，並靠輸出的第一行是不是 `ok`、`skipped`、`blocked`、`partial`、`unsafe` 開頭分類，第一行以下的內容一律照抄，被 git 忽略的改動就是這樣送到派的人手上。`external-models.md` 的表列出每一種狀態，範例裡的型號抄自 `external-model.py` 的 `DEFAULTS`，問題檔的長度上限抄自 `GEMINI_PROMPT_LIMIT`。改狀態、參數或預設的型號時三個檔案一起改。「回答檔在就是 `ok`」靠腳本只收還不存在的路徑、只用建立新檔的方式寫入，前提是那個路徑只給過一次派工，因為兩次同時在跑時路徑都還不存在，檔案分不出是哪一次寫的
- `compare-schema.json` 不允許多餘的欄位，`implementer`、`reviewer`、`recommendation`、`reason` 都必填，`recommendation` 只能是三個值之一，而腳本只檢查答案是 JSON 物件而且有這四個欄位，不檢查型別與值
- `codex-review.md`〈沒有 sandbox 時的通知〉與 [`closing-a-plan`](closing-a-plan.md) 用 `grep '^codex-review.py: codex ran without its sandbox'` 找的那一行，是 `codex-review.py` 的 `SANDBOX_NOTE` 開頭

**Codex CLI 的行為**：Codex CLI 不在每週檢查裡，要自己留意它改版，而單元測試用假的 `codex` 跑，真的 CLI 變了也不會紅。所以另外有一支指令對真的 Codex 逐項檢查下面這些行為，它要手動執行，CI 不會跑到它：

```bash
python3 tests/problem-router/problem-router/real_codex.py --free   # 不花用量的項目，約 1 分鐘
python3 tests/problem-router/problem-router/real_codex.py          # 全部，最後兩項各問真的模型一次，會花 Codex 用量
```

- **什麼時候跑**：Codex CLI 改版時，以及改了 `external-model.py` 的預設型號時跑全部。改了 `codex-review.py`、`external-model.py` 或 `external_cli.py` 傳給 Codex 的參數，或改了怎麼讀 Codex 的輸出時，跑 `--free` 就夠
- **在哪裡跑**：在 Codex 的 sandbox 起得來而且登入了 ChatGPT 的機器上跑。`machine-approvals` 與 `machine-harmless` 兩項要把 `/etc/codex/` 換成測試用的內容再開 sandbox，Ubuntu 24.04 的 AppArmor 不讓它這樣開，所以在那裡會略過，並印出在 container 裡跑的指令。不花用量的項目由本機的一個假模型回答真的 Codex，用的是暫存的設定資料夾，只有查用量重置時間與連接器的兩項用到你的登入。沒有一項會登入、登出或改你的 `~/.codex/config.toml`
- **怎麼看結果**：它先印 Codex 的版本，再印每一項是 `ok`、`FAIL` 還是 `skip`。`FAIL` 附上看到了什麼，以及哪支腳本的哪個部分靠這個行為，結束碼是 1。`skip` 是這台機器現在跑不了那一項，例如沒有登入、登入過期、連不上 OpenAI 或用量用完，它會說原因與要做什麼，不算失敗
- **哪一項查什麼**：`--list` 列出每一項查的行為、靠它的腳本，以及它最早記在哪一份實測報告，最後列出刻意不查的行為與理由。腳本開始依賴 Codex 的新行為時，在同一個檔案加一項

`codex-review.py` 依賴的是下面這幾項，其中登入檢查、`project_doc_fallback_filenames`、`codex sandbox`、用量上限、`codex app-server` 與兩個環境變數 `external-model.py` 也靠它們：

- `codex exec review` 用 `--base`、`--commit` 選範圍。`--base` 不能同時帶 prompt，所以 spec 與 plan 的路徑、回報欄位，以及 re-review 的 findings 與 brief 路徑都走 `-c developer_instructions=...`
- `-c project_doc_fallback_filenames=["CLAUDE.md"]` 讓 Codex 讀 `CLAUDE.md`
- 預設帶 `-c sandbox_mode="read-only"`，在 container 與 sandbox 起不來的 host 改帶 `--dangerously-bypass-approvals-and-sandbox`。sandbox 在跑的時候才起不來時，`codex exec` 仍以結束碼 0 結束，只在 stderr 留一行 `bwrap:` 開頭的訊息，所以腳本靠這一行判成 `skipped error`，`compare` 也一樣，那一次比較改派 subagent
- `review` 與 `compare` 在 container 外開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox，它不跑模型也不需要登入。腳本只在它以非 0 結束、而且 stderr 有 `bwrap:` 開頭的行時才不用 sandbox，所以這個子指令、它的結束碼或那一行一變，腳本就判不出 sandbox 起不來，退回開跑之後的 `skipped error`。這一項只在 Docker 裡測過，Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 印的是不是同一行還沒驗證
- 判斷在不在 container 時，除了 `/.dockerenv` 與 `/run/.containerenv`，也讀 `/run/systemd/container`，因為 LXC 沒有前兩個檔案，依據是 systemd 的 Container Interface 文件寫到 systemd 會把 container manager 的名字複製進這個檔案。WSL 2 上它的內容是 `wsl` (在 WSL 2 的 Ubuntu 實際看過，WSL 1 沒驗證)，而 WSL 2 是一整台 VM，所以腳本把 `wsl` 當成 host。文件沒說其他 host 上沒有這個檔案，那是腳本的假設，某個 host 上有而且內容不是 `wsl` 時，腳本會把它當成 container，那一次 Codex 不用 sandbox 跑，stderr 也沒有說明
- `-o` (`--output-last-message`) 把最後一則訊息寫進檔案，腳本把這個檔案當原文。stdout 也是同一則訊息，腳本不讀它而接到 DEVNULL，背景執行才不會因為 pipe 塞滿而卡住。進度與錯誤都在 stderr，所以用量上限的比對讀的是 stderr
- `compare` 用 `codex exec` (不是 `codex exec review`)，比較請求以位置參數給，只放說明檔的路徑不放內容，`--output-schema` 指向 `compare-schema.json` 限定答案的形狀，`-o` 同上。CLI 對 schema 的限制或 `-o` 的內容形狀一變，腳本不一定看得出來，因為它只檢查四個欄位在不在
- 在 Docker 裡重測 `compare` 時，要像腳本一樣關掉 sandbox 才測得出有內容的答案，因為 container 裡 read-only 的 sandbox 起不來時，Codex 讀不到說明檔，會以結束碼 0 回一份空的 `undecided`
- `codex login status` 的結束碼，0 是已登入，非 0 是沒登入
- `codex exec review` 或 `codex exec` 非 0 結束，而且 stderr 或 `-o` 的文字含 `usage limit`，就當撞到用量上限。用假的 API 回 HTTP 429 `usage_limit_reached` 時，Codex 0.179.0 以結束碼 1 結束，stderr 有一行 `ERROR: You’ve hit your usage limit` 開頭的訊息。真的帳號撞到上限還沒看過，而且 Codex 有好幾種措辭，所以比對放得很寬，措辭變了就比對不到，會回 `skipped error` 而不等重置
- `codex app-server` 以標準輸入輸出講 JSON-RPC，腳本依序送 `initialize`、`initialized` 通知與 `account/rateLimits/read`，從回應 `rateLimits` 的 `primary` 與 `secondary` 取 `resetsAt` (epoch 秒) 與 `usedPercent`。參數或回應的形狀變了，腳本讀不到 `resetsAt`，就不等重置而回 `skipped rate-limited`。回應裡有帳號 ID，腳本不印它
- 環境變數 `CODEX_THREAD_ID`、`CODEX_SESSION_ID` 有值就代表跑在 Codex 裡
- 連不上 OpenAI 時，Codex 0.179.0 不會結束，而是一直等網路，實際等了 15 分鐘還在等。所以斷網時腳本要等到自己的 30 分鐘上限才回 `skipped timeout`，不是馬上回 `skipped error`

`external-model.py` 另外依賴下面這幾項，在 Codex 0.179.0 上實測過，「只回答」那一項在 0.180.0 也測過：

- `codex exec ... -` 從 stdin 讀問題，原樣交給模型，包括引號、反引號、開頭的 `-`、CRLF 與結尾的換行，只會拿掉檔頭的 BOM。空白或不是 UTF-8 的內容 Codex 會拒絕，所以腳本先擋下來
- `--json` 讓 stdout 變成一行一個事件。腳本用 `error` 與 `turn.failed` 認用量上限與失敗的原因，用 `command_execution` 裡失敗的指令認 sandbox 起不來，也就是印出的每一行都以 `bwrap:` 開頭，而且那個指令不是自己去執行 `bwrap`，只在參數裡提到的不算。不讀一般模式的 stderr，因為那裡會重印問題與回答，問題裡引用一行 `bwrap:` 就會被誤認
- 「只回答」改不到檔案靠的是 `ANSWER_ONLY` 那一串參數，因為 sandbox 只管模型執行的指令，管不到 Codex 自己啟動的東西。只給 `--sandbox read-only` 時，`config.toml` 的 MCP server 與 `notify`、`hooks.json` 的 hook、`.rules` 放行的指令都在 sandbox 外面跑，寫得到檔案。登入 ChatGPT 的帳號還會自動帶進 GitHub、Linear 這類連接器與一個外掛的 MCP server，加了 `--ignore-user-config` 也還在，要 `--disable apps` 與 `--disable plugins` 才會消失。Codex 新增一種在 sandbox 外面跑的東西時，這裡要跟著補
- 上面那些旗標只擋掉使用者自己的檔案，`/etc/codex/` 照樣載入，`rules/` 也不受 `--ignore-rules` 影響。`SAFE_SETTINGS` 列出那裡可以出現的設定與值，其他的一律不跑，因為 `managed_config.toml` 與 `requirements.toml` 的優先權比指令列高，而且連看起來跟寫檔無關的設定都會打開一條路：`otel.headers_helper` 的指令在 sandbox 外面跑，`allowed_permission_profiles` 允許 `:workspace` 時 `--sandbox read-only` 就失效
- `/etc/codex/config.toml` 的優先權比指令列低，所以腳本用指令列蓋掉 `notify`、核准方式與 sandbox，再照檔案裡出現的名稱逐一關掉 MCP server、信任的資料夾與打開的功能。MCP server 一定要照名稱關，因為 `mcp_servers={}` 沒有作用，而關一個沒設定過的名稱會讓 Codex 直接失敗。功能也照檔案裡的名稱用 `--disable` 關，因為只關現在的名稱時，舊名稱 (例如 `codex_hooks`、`connectors`) 仍然有效，而 `-c` 不接受其中一些名稱。那裡有 Codex 不認得的功能名稱時，每次都會是 `skipped error`，診斷寫著 `Unknown feature flag`
- `requirements.toml` 的 `allowed_approval_policies` 沒有 `never` 時，Codex 改用清單裡的第一個。那是 `untrusted` 的話，模型的每個指令都被拒絕，它讀不到檔案也照樣回答，狀態因此是 `ok`，所以腳本這時改傳 `on-request`。`codex exec` 沒有人可以核准，要求離開 sandbox 時仍然會被拒絕
- macOS 的裝置管理與公司帳號從雲端下發的 Codex 設定，腳本讀不到，也沒有測過
- `--disable` 後面的功能名稱 Codex 不認得時會直接失敗，所以它拿掉其中一個功能的那一版，每次都會是 `skipped error`，診斷寫著 `Unknown feature flag`
- `--ignore-user-config` 仍然用原本的登入，但會忘記登入存在哪裡，所以腳本從 `config.toml` 讀 `cli_auth_credentials_store` 再傳回去，否則存在系統 keyring 的登入會找不到。用 `model_provider` 接別家 API 的設定則不會帶過去
- 思考程度用 `-c model_reasoning_effort=...` 傳。0.180.0 會警告這個寫法已經過時，要改用 `--effort`，而 0.179.0 還沒有那個旗標，所以等不用再支援 0.179.0 時才換
- 預設的型號寫在 `DEFAULTS`，是寫的當時最新的 GPT Astra。Codex 出新型號時用 `codex debug models` 查名稱再改

改檔案時另外依賴這幾項，在 Codex 0.179.0 與 0.180.0 上實測過：

- `--sandbox workspace-write` 預設連 `/tmp` 與 `$TMPDIR` 都可寫，所以腳本用 `ONLY_THE_FOLDER` 那幾個參數關掉，也明寫沒有其他可寫的資料夾與沒有網路。`.git`、`.codex/`、`.agents/` 與 `.aws/` 在可寫的資料夾裡仍然是唯讀的，Codex 為此在 worktree 裡建出暫時的空資料夾，跑完或被強制停掉時會自己拿走。只收到 SIGTERM 時不會拿走，所以腳本一律用 SIGKILL 停它，腳本自己被強制停掉時則靠 `end_with_parent()` 讓 Codex 一起被 SIGKILL
- 很多測試需要暫存資料夾，所以腳本把 `$TMPDIR` 設成 `/dev/shm`，因為 sandbox 給每個指令一份全新的 `/dev`，寫在那裡的東西出不去，指令結束就消失。代價是下一個指令看不到上一個留下的暫存檔，而且內容放在記憶體裡，上限是記憶體的一半。Codex 用使用者的 shell 跑指令，而 zsh 的 heredoc 不看 `$TMPDIR`，只看 `$TMPPREFIX`，所以兩個都要設
- 給模型的規則分成有 sandbox 與沒有 sandbox 兩份 (`IN_SANDBOX`、`WITHOUT_SANDBOX`)，因為「其他資料夾唯讀」「沒有網路」只在有 sandbox 時成立。改 sandbox 擋什麼的時候，兩份都要看
- 開跑前在同一組參數的 sandbox 裡跑一小段 Python (`WRITE_PROBE`)，檢查 worktree 與 `$TMPDIR` 可寫、其他地方不可寫、`/dev/shm` 不是本機那一份。跑 `true` 看不出這些
- 在 worktree 裡，Codex 從 worktree 自己的 `.codex/` 讀 MCP server，hook 卻是從主 checkout 的 `.codex/` 讀，而且 worktree 也要有 `.codex/` 才會讀。兩種都關掉了，但 `real_codex.py` 的陷阱要兩邊都放，對照組才會響
- 給模型的規則 (直接開始、不要 commit、不用改時最後一行寫什麼) 用 `-c developer_instructions=...` 傳，問題檔照樣一字不差。`managed_config.toml` 也設了它的話會蓋過這一份，模型就看不到規則，後果是它可能先回問，不影響改得到哪裡
- 沒有 sandbox 時 Codex 不會停掉指令留在背景的程式，所以腳本在檢查 worktree 之前先停掉所有還在跑的 (`nothing_left_running()`)，否則檢查完它還能再寫

「只回答」改不改得到檔案由 `answer-only` 查，改檔案時由 `write-` 開頭的五項查，連接器的工具有沒有關掉由 `connectors` 查，`/etc/codex/` 由 `machine-` 開頭的四項查。Codex 新增一種在 sandbox 外面跑的東西時，也在 `real_codex.py` 的 `set_traps()` 加一個會觸發它的設定，因為這幾項只看得到自己放的陷阱。

在 `SAFE_SETTINGS` 加一個設定時，先想它在改檔案時是不是也無害，不是就在 `SAFE_WRITE_SETTINGS` 另外寫，例如 `sandbox_workspace_write` 在唯讀時沒有作用，改檔案時卻會放寬範圍。接著在 `real_codex.py` 的 `HARMLESS_EXAMPLES` 加上它，值用允許的裡面最寬鬆的，再跑 `machine-harmless`，它兩種模式都試。功能不用加，因為它自己會列出每一個。這一項是 `FAIL` 就表示模型寫得出檔案，或讀不到檔案，那個設定不能放進清單。

**Gemini 的命令列工具 `agy` 的行為**：`agy` 平常會在背景更新自己，不在每週檢查裡，而單元測試用假的 `agy` 跑，所以它改版後要自己重測。`external-model.py` 依賴下面這幾項，在 `agy` 1.6.4 上實測過：

- `agy` 只從啟動它的資料夾往上，以及 `~/.gemini/config`，找要執行的 hook、MCP server 與外掛，不問就執行。所以腳本讓它從一個唯讀的空資料夾啟動，要讀的資料夾只用絕對路徑告訴模型。`agy` 哪天改成也去看讀過的檔案所在的資料夾，repo 自帶的程式就會在 sandbox 裡跑起來，改不到檔案，但連得到網路，也讀得到登入檔
- 自訂 agent 檔的 `tools` 沒列出的工具，模型呼叫了只會收到錯誤，會繼續答完，靠的是 `excludeDefaultComponents: true`。沒有 shell 時 `agy` 沒有列目錄與搜尋的工具，所以檔案清單由腳本寫進 agent 檔
- 在權限規則裡，一個工具既沒有放行也沒有拒絕時，整個回合會取消，回答是空的而結束碼是 0。所以腳本放行 `read_file(*)`，其他的明確寫成拒絕，並且把結果裡有 `denied_actions` 當成失敗
- 登入檔是 `~/.gemini/antigravity-cli/` 底下 `antigravity-oauth-token-unified` 開頭的那幾個，空的那一個也要給，否則變成沒登入。它們掛成唯讀，所以 token 過期時 `agy` 換到的新 token 只留在記憶體裡。擋住模型讀它們的是拒絕規則，不是 sandbox，因為 `agy` 自己要讀
- 從 stdin 給的問題原樣到達模型，只會拿掉檔頭的 BOM 與 NUL 字元。問題超過 191900 位元組左右時，`agy` 丟掉後面的部分而不說，所以腳本把上限設成 `GEMINI_PROMPT_LIMIT`
- `--output-format stream-json` 每行印一個事件。回答是最後一則 `agent_response` 去掉一個換行，因為 `result` 的 `response` 是每一則訊息接在一起，包括「我先讀某個檔」。兩邊對不起來時腳本當成失敗
- `agy login --status` 不花用量，沒登入、過期或被撤銷時 stderr 有 `not signed in`，連不上網路時則是另一句話。它在 stdout 印出帳號的 email，所以腳本不印它的 stdout
- 額度用完時，`agy` 以結束碼 3 結束，錯誤裡有 `quota`，stderr 的 `AGY_ERROR` 那一行有 `RESOURCE_EXHAUSTED`。這是用假的 API 回 HTTP 429 測的，真的帳號用完時印什麼還沒看過。重置時間讀自 `agy usage --json` 的 `reset_time`，它不花用量，只看 `remaining_fraction` 是 0 或沒寫的那幾項
- Google 那邊一直回 HTTP 503 或斷線時，`agy` 重試約 10 次、過了 150 到 160 秒就自己以結束碼 3 結束，腳本回報 `skipped error`。這也是用假的 API 測的
- 模型一直回空的內容，或只有思考而沒有文字時，`agy` 會不停重問，而且每次都把整段對話重送一次，很快就會用掉每週的額度。所以腳本每秒看一次 `stream-json`，連續 5 次 (`EMPTY_MESSAGES`) 就停掉。一次空的回答是一個沒有文字、`state` 是 `DONE` 的 `agent_response`，後面接一個 `error_message`，中間有文字或工具就重新數。被截斷或被內容過濾擋下的回答 `state` 是 `ERROR`，`agy` 自己試 5 次就停，不算在內。`agy` 改了這些事件，腳本就認不出來，會退回等到 30 分鐘上限
- API 正常結束卻沒有說明結束的原因時，`agy` 的輸出跟完整的回答一樣，所以只傳到一半的回答會被當成 `ok`，腳本分不出來
- 型號與思考程度分開給，型號名稱裡已經有程度而又給了不同的程度時，`agy` 會拒絕
- 預設的型號寫在 `DEFAULTS`，是寫的當時最新的 Hydrogen。出新型號時用 `agy models` 查名稱再改

改檔案時多給模型 `write_file` 與 `edit_file` 兩個工具。權限規則放行的是 `write_file(*)` 而不是只放行 worktree，因為模型往別處寫時，沒有放行的寫法會讓整個回合取消，而放行之後由 sandbox 回一個唯讀的錯誤，模型會繼續做。`edit_file` 用的是同一個 `write_file` 權限。

sandbox 的參數在 `sandbox()`，`agy` 與列檔案清單的 `git` 都用它，`agy` 另外要的在 `gemini_sandbox()`。改它們時留意這幾項：

- 後面的參數蓋過前面的，所以順序有意義。登入檔與 agent 檔要排在蓋掉 `~/.gemini` 那兩個資料夾的空資料夾之後，而把 `/` 設成唯讀要排在所有掛載之後，因為唯讀之後就建不出掛載點
- 只掛 `SYSTEM_FOLDERS` 與要讀的資料夾，不掛整個 `/` 再遮住一部分，原因有兩個。家目錄可能還有別的路徑 (例如另外掛在 `/data/home`)，遮住 `$HOME` 時從那裡仍然讀得到。`/run`、`/tmp` 與 `/var` 裡則有 systemd、Docker、tmux 這類程式的 socket，連得到的程式能請它們在外面寫檔，唯讀的掛載擋不住。要多掛一個資料夾時，先看這兩種東西在不在裡面。有些機器的家目錄就在 `/usr` 底下，所以家目錄仍然先用空資料夾蓋掉，再把需要的掛回來
- DNS 設定檔與 CA 憑證在有些機器上只有連結留在 `/etc`，本體在別處，例如用 systemd-resolved 的 Ubuntu 把 DNS 設定放在 `/run`，openSUSE 把憑證放在 `/var/lib/ca-certificates`，所以腳本單獨把本體掛進去。少了憑證，`agy` 就連不上 Google
- `bwrap` 自己也只拿到乾淨的環境變數，因為 sandbox 裡的 `/proc/1/environ` 就是它的環境變數，只加 `--clearenv` 擋不住
- `--cap-drop ALL` 是給以 root 執行的情況，因為 root 執行時 `bwrap` 預設保留全部的權限，裡面的程式就能把唯讀的地方重新掛成可寫
- 開跑前在同一組參數的 sandbox 裡真的試著寫一次 (`SANDBOX_CHECK`)：`/tmp` 要寫不進去，改檔案時 worktree 要寫得進去而它的 `.git` 寫不進去。只跑 `true` 不行，因為 `PATH` 裡是一個只執行指令、什麼都不擋的替代品時，`true` 也會成功。問 `test -w` 也不行，因為 uutils (Ubuntu 26.04) 與 busybox 的 `test` 可能只看權限位元，唯讀掛載上自己的資料夾照樣回答可寫
- 列檔案清單的 `git` 也在 sandbox 裡跑，而且沒有網路與登入檔，因為 repo 自己的 git 設定能指定要執行的程式，會執行到的地方不只一個，逐一關掉就可能漏掉。它只看得到要列的資料夾、repo 放資料的資料夾 (worktree 與 submodule 的在別處)、上層的 `.gitignore`，以及你設定的全域忽略檔 (`core.excludesFile`)。那個忽略檔掛在 git 預設會找的位置，所以 repo 自己設定的 `core.excludesFile` 仍然優先。你其他的 git 設定都不掛進去，所以腳本用 `safe.directory=*` 讓 git 願意讀別的使用者的 repo，它在 sandbox 裡做不了壞事。列檔案清單本來就不該去抓東西或執行程式，所以仍然關掉 `core.fsmonitor` 與自動抓缺少的物件
- 改檔案時 worktree 掛成可寫，再把它的 `.git` 疊上一層唯讀，順序不能反過來
- 沒有 git 或 git 自己失敗時才逐一走訪資料夾，那時清單會有被忽略的檔案。列清單的 sandbox 起不來則整次是 `blocked no-sandbox`，兩者靠 stderr 有沒有 `bwrap:` 開頭的行分辨，而 `bwrap: execvp` 開頭的那一行是找不到 git，不算。git 成功而一個檔案都沒有時不走訪，因為那個資料夾可能整個被忽略

改了 `sandbox()`、`gemini_sandbox()` 或 `git_places()`，要在 `bwrap` 起得來的地方跑 `test_external_model_gemini_real_sandbox.py`，因為它用真的 `bwrap` 逐一試著寫檔、讀私人檔案、連 socket 與列各種 repo 的檔案，起不來時會略過，輸出最後一行的 `skipped=` 看得出來。沙箱裡的假程式用 `/usr/bin/python3` 跑，因為跑測試的 Python 可能放在沙箱看不到的地方 (CI runner 的放在 `/opt`)，沒有這個檔案時也略過。設了環境變數 `REQUIRE_BWRAP` 時，這兩種情況都變成失敗，CI 就是這樣設的。Docker 裡要裝 `bubblewrap` 並加 `--privileged`，而且 root 與一般使用者各跑一次，因為兩者在 `bwrap` 裡拿到的權限不同。

`agy` 改版時這樣重測，全程不花用量：在用完就丟的 repo 裡放會留下記號的 `.agents/hooks.json` 與 `.agents/mcp_config.json`，在 `PATH` 前面放一個自己寫的 `bwrap`，由它在參數裡加上 `--unshare-net` 與環境變數 `GOOGLE_GEMINI_BASE_URL`、`GEMINI_API_KEY`，並在 `--settings` 的 JSON 加上 `"modelProvider": "gemini"`，讓真的 `agy` 連到 sandbox 裡的一個假 API，再由假 API 扮演模型，依序要求讀 repo 的檔案、讀登入檔、寫檔與跑指令，另外跑一次一直回空的內容，腳本應該在幾秒內停下來。記號一個都不該出現，而把 `--chdir` 換成 repo 再跑一次時應該出現，否則這個測試什麼都沒證明。登入與型號則用真的登入跑一次 `--model` 寫錯的 `external-model.py`，它會先檢查登入，再因為型號不存在而失敗。額度的格式用 `agy usage --json` 看 `groups`、`buckets`、`remaining_fraction` 與 `reset_time` 還在不在。

**改檔案前後的檢查 (`worktree.py`)**：派的人在外部模型改完之後會跑 git，而 git 會執行 repo 的資料與設定裡指定的程式，所以 `unsafe git` 是保證的一部分。改它時留意這幾項：

- 檢查只比對檔案系統，不跑 git，因為 git 自己就會執行到要找的東西。確定沒有問題之後才用 `git check-ignore` 分出哪些改動是 git 忽略的。它遇到 submodule 裡的檔案會整個停下來，所以每個 repo 各問一次。沒有抓下來的 submodule 沒有自己的 repo 可以問，而 `git status` 也不顯示裡面的檔案，所以那裡的改動直接列出
- 腳本一開始就把 `PATH` 換成 `Watch.safe_path`，之後才啟動第一個程式，因為 `git`、`codex` 與 Codex 自己再啟動的程式都照 `PATH` 找。拿掉的是相對路徑、在 worktree 裡的，以及裡面有連結指進 worktree 的資料夾。模型的指令也拿到這一份，少了哪些資料夾寫在給它的規則裡，因為不確定 Codex 在 sandbox 外面會不會照那份 `PATH` 找自己的工具
- 被忽略的改動全部列出，不排除 `__pycache__` 這類快取，因為排除清單漏掉或寫得太寬時，會執行的檔案就跟著不見。最多列 `LIST_LINES` 行，原本就有的排前面。`unsafe git` 的清單用同一個上限，但每一種至少留一行，worktree 裡面與外面分開算，因為派的人依種類決定接下來怎麼做。上限不要調高，因為清單由 Haiku 照抄給派的人，實測 41 行時它漏抄了中間兩行，而派的人看不出來
- git 會把兩種東西當成 repo：有 `.git` (檔案、資料夾或 symlink) 的資料夾，以及直接放著 `HEAD`、`objects/`、`refs/` 的資料夾，也就是 bare repo。原本就有的 repo 與 submodule 不會被當成問題，除非裡面的東西被改了
- 比對 git 資料時，`HARMLESS_DATA` 列的是 git 平常就會改、而且不會從那裡執行程式的項目，其他的一律算改動，所以 git 之後多出新的檔案時會多報，不會漏報。`rebase-merge/` 不在裡面，因為 `git rebase --continue` 會執行它裡面的 `exec` 行，代價是在沒有 sandbox 的 container 裡，別人在主 checkout rebase 到一半時也會回報 `unsafe git`
- 你的 git 設定可能指到 worktree 裡的檔案，例如 husky 的 `core.hooksPath`，或 `filter` 用的腳本。開跑前讀 `git config --list` 與 `GIT_` 開頭的環境變數，被改的檔案只要完整的檔名出現在設定的值裡就算，因為值可以是一段 shell，例如 `"$(git rev-parse --show-toplevel)"/tools/clean.sh` 或 `cd tools && ./clean.sh`，從文字算不出它指到哪裡。代價是剛好同名時會多報，例如裝了 Git LFS (設定裡有 `git-lfs clean`) 而外部模型改了一個叫 `clean` 的檔案。不要為了少報幾個而去分析值的寫法 (去掉絕對路徑、略過第一個字)，因為會漏報。只有 `core.hooksPath`、`init.templateDir` 與 `include.path` 比對路徑，因為 git 自己去那裡找檔案，值裡沒有檔名。`NO_PROGRAM` 列的是不會被執行的設定，不在裡面的都當成指令。它看不出來的是那支程式自己再去讀的其他檔案，例如 `filter` 執行 `tools/clean.py`，而外部模型改的是 `tools/clean.py` 載入的另一個模組，因為要知道一支程式會讀什麼就得執行它
- 比對檔名時有幾個刻意的邊界。worktree 裡另一個 repo 的設定也拿整個 worktree 的檔案來比，因為它可以指到外層的腳本。檔名直接黏在長選項後面 (例如 `-fileclean.rules`) 不算，因為不看前後的字元時，叫 `a` 或 `x` 的檔案幾乎每次都會多報。檔案所在的資料夾從 repo 的根目錄算起有兩層以上，而且這個路徑出現在值裡時也算，因為 `python3 tools/strip` 執行的是 `tools/strip/__main__.py`，代價是設定寫 `tools/git/clean.sh` 時，改 `tools/git/` 裡的其他檔案也會多報。只有一層的資料夾不算，因為 `/usr/bin/less` 會讓 `bin/` 裡的檔案全部多報。整個值是數字，或是 `true`、`on` 這類開關時不當成指令，因為每個 repo 都有 `core.repositoryformatversion = 0`
- 判斷外部模型有沒有動工時，改到被 git 忽略的檔案也算，只有 `worktree.py` 的 `TEST_CACHES` 列的測試快取不算，因為模型光是跑測試就會留下它們。`git` 分不出哪些被忽略時，任何改動都算。寧可多算成動工，因為少叫一次只是派的人要再派，多叫一次會把同一件事做兩遍。失敗時的狀態是另一套：只要有任何改動，包括快取，就是 `partial`。例外是第一次已經有回答、叫它直接開始的那一次才失敗，而除了快取沒有改到任何檔案，這時狀態是 `ok`，回答檔是第一次的回答
- 叫它直接開始放在腳本裡而不是 Haiku，因為腳本比得出 worktree 有沒有變，Haiku 只看得到文字，還要多跑一輪才能再派一次。不用改的時候模型會在最後一行寫 `NO CHANGES NEEDED`，腳本看到就不再叫它。叫了之後兩次的回答都寫進回答檔，因為第一次常是「找到 X，要我修嗎」，第二次可能只答 `NO CHANGES NEEDED`，只留第二次的話派的人就看不到 X

**Claude Code 的行為**：`agents/external-model.md` 依賴下面這幾項，在 Claude Code 2.1.358 上實測過。Claude Code 改版後，或改了那個檔案之後，照[測試 skill 的行為](../testing-skills.md)開一個 session 實際派一次：

- agent 檔內文的 `${CLAUDE_PLUGIN_ROOT}` 會換成 plugin 的安裝路徑。Bash 的環境裡沒有這個變數，所以只能寫在內文
- 背景的 subagent 結束回合之後，它開的背景指令繼續跑，結束時叫醒它。前景的 subagent 一結束，背景指令就跟著被停掉，所以 frontmatter 有 `background: true`，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/tools-reference#when-a-background-command-stops)
- 無人看管的 session (`claude -p`、CI) 裡，背景指令預設 30 分鐘就被停掉，`claude -p` 的 prompt 以文字傳入時是 10 分鐘，所以 Bash 呼叫要帶比 50 分鐘長的 `timeout`，依據是[同一頁](https://code.claude.com/docs/en/tools-reference#time-limit-for-background-commands)，沒有實測
- `claude -p` 在主對話最後一個回合結束後最多再等背景的 subagent 10 分鐘，到時就停掉它並丟棄結果，stderr 會有一行 `Background tasks still running`。`timeout` 管不到這個上限，所以在 `claude -p` 裡派它問較久的問題時，要把環境變數 `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` 設成比 50 分鐘長 (例如 `3300000`)。互動的 session 沒有這個上限，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/headless#background-tasks-at-exit)，沒有實測
- auto mode 會給 subagent 一個 `SubagentHandback` 工具，它只送得出一份報告，寫在 `disallowedTools` 也拿不掉，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/tools-reference)。系統同時提醒 subagent 純文字送不到呼叫者手上，所以 Haiku 很容易在等待時就用掉它，真正的狀態因此送不到
- 第一回合那個 `echo` 看起來多餘，但它讓 Haiku 決定下一步之前最後讀到的是「還沒有結果，不能回報」。只在內文說明、不跑 `echo` 時，平行派十個仍有一個以上會提早回報。改寫這一段之後要在 auto mode 裡重測，一次平行派十個，因為只派兩三個常常看不出來。另外也要試三種情況：腳本馬上結束 (例如沒有登入)、跑腳本的 Bash 被拒絕、只有 `echo` 被拒絕
- Claude Code 會在背景指令的輸出檔最後加一行 `[exited with code 0]`，內文要說明它不是腳本的輸出，否則 Haiku 會抄進回報或多寫一段解釋
- `omitClaudeMd: true` 讓它不讀你的 `CLAUDE.md`，因為它只照抄狀態與路徑，不需要那些規則

**50 分鐘的總上限**：一次 `review`、`compare` 或外部模型的呼叫最久 50 分鐘，是為了讓等待不碰到 prompt cache 的一小時並留 10 分鐘的餘裕，session 也不會閒置到 auto compact，所以調整 `external_cli.py` 與兩支腳本的各段上限時，總和不要超過它。`agents/external-model.md` 給 Bash 的 `timeout` 也要比它長。

**驗證**：改了 `codex-review.py`、`external-model.py`、`external_cli.py` 或 `worktree.py` 之後跑 `python3 -m unittest discover -s tests`，其他檔案是給 agent 讀的 markdown，沒有測試。

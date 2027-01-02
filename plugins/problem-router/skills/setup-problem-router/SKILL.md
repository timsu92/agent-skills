---
name: setup-problem-router
disable-model-invocation: true
description: 在一個新 repo 上把 problem-router 需要的檔案、標籤與 skill 準備好。
---

# Setup Problem Router

`problem-router:problem-router` 假設 repo 裡已經有一批檔案，並假設 tracker 上已經有一批標籤。缺了哪一項，pipeline 就會在對應的階段卡住或走錯。這支把它們一次補齊。

跑一次就好。之後要換 issue tracker、換測試指令、換 manual 結構，直接編輯對應的檔案。repo 已經設定過，而 problem-router 更新了，或重跑過 `/mattpocock-skills:setup-matt-pocock-skills` 而 tracker 沒有換時，改跑 `/problem-router:upgrade-problem-router`。

## Step 1：盤點

逐項確認，把結果列成一張表給使用者看：**有 / 缺 / 不適用**。tracker 分在好幾個 repo 時，標籤逐個 repo 列。

### repo 檔案

| 檔案 | 誰產 | 缺了會怎樣 |
|---|---|---|
| `docs/agents/issue-tracker.md` | `/mattpocock-skills:setup-matt-pocock-skills` | `mattpocock-skills:to-spec`、`mattpocock-skills:to-tickets`、`mattpocock-skills:wayfinder` 不知道 issue 開在哪、怎麼開 |
| `docs/agents/triage-labels.md` | `/mattpocock-skills:setup-matt-pocock-skills` | 標籤字串未知，貼標籤會貼錯 |
| `docs/agents/domain.md` | `/mattpocock-skills:setup-matt-pocock-skills` | `GLOSSARY.md` 與 ADR 的位置未知 |
| `docs/agents/issue-tracker.md` 換成 problem-router 的本地版 (只有 tracker 是本地 markdown 時) | **`/problem-router:setup-problem-router`** | 檔案位置、編號、欄位與開關的寫法照 mattpocock 的本地版，一個 feature 一個資料夾，沒有「關閉」，種類標籤也沒有地方貼，pipeline 的〈關 issue〉與 frontier 做不下去。其他 tracker 標「不適用」 |
| `docs/agents/issue-tracker.md` 的〈待決問題的操作〉一節 | **`/problem-router:setup-problem-router`** | `problem-router:problem-router` 暫停 ticket 時不知道在這個 tracker 上怎麼開問題 comment、取連結、寫答案、打勾 |
| `docs/agents/issue-tracker.md` 的〈PR 的操作〉一節 | **`/problem-router:setup-problem-router`** | 一組 ticket 做完時，`problem-router:problem-router` 不知道在這個平台上用什麼指令開 PR、讀回本文與留言。tracker 是本地 markdown 時標「不適用」，因為本地版的〈操作〉已經有了 |
| `docs/agents/workflow.md` | **`/problem-router:setup-problem-router`** | `problem-router:problem-router` 拿不到 repo 的事實：測試指令、長期主線、branch 與 worktree 的命名、遮蔽清單、檔名慣例 |
| `docs/agents/manual.md` | **`/problem-router:setup-problem-router`**（可選） | manual 的骨架未定。沒有 manual 的 repo 標「不適用」 |

### 指向

`CLAUDE.md` 或 `AGENTS.md`（用已經存在的那一個）要有一行指向 `docs/agents/workflow.md`。沒有這一行，那份檔案沒人讀得到。

tracker 是本地 markdown 時，同一個檔案裡 `## Agent skills` 區塊對 tracker 的摘要，也要照 problem-router 的本地版寫，怎麼檢查與為什麼見 Step 2。

### tracker 標籤

五個 triage 標籤（實際字串以 `docs/agents/triage-labels.md` 為準），加上 `wayfinder:map`、`wayfinder:research`、`wayfinder:prototype`、`wayfinder:grilling`、`wayfinder:task`，以及種類標籤 `spec`、`ticket`。

標籤不存在時，開 issue 帶 `--label` 會直接失敗，所以第一次跑 `/mattpocock-skills:wayfinder` 就會炸。tracker 是本地 markdown 時標籤只是 issue 檔裡的字串，不用事先建，這一項標「不適用」。

### skill

`problem-router:problem-router` 與它接著叫的 skill 點名了哪些別人的 skill，用這個指令列出來，不靠記憶：

```bash
grep -rhoE --include='*.md' '(mattpocock-skills|superpowers|pstack|doc-formats|zyx|tools):[a-z-]+' <skill-dir>/../problem-router <skill-dir>/../closing-a-ticket <skill-dir>/../linting-a-manual | sort -u
```

- **`zyx:` 與 `tools:` 開頭的**：有裝才跑，沒裝標「不適用」
- **其他的**：缺了流程會斷。在那個 plugin 的安裝路徑裡找得到 `<名稱>/SKILL.md` 才算有，路徑的查法照 `problem-router:problem-router` 的 [progress-file.md](../problem-router/progress-file.md)〈用 pstack 的 `log.sh` 寫，先找出它裝在哪裡〉，把 `pstack` 換成那個 plugin 的名稱。Skill 工具的清單裡看不到不算缺，因為有些 skill 只有人能叫用

缺的請使用者更新或安裝那個 plugin，把指令換成實際的名稱寫給他，不用等他做完就接著下一步。`doc-formats` 與 `pstack` 在 `timsu92` 這個 marketplace，`superpowers` 與 `mattpocock-skills` 在 `claude-plugins-official`，Codex 上是 `openai-curated-remote`：

- **Claude Code**：先 `claude plugin marketplace update <marketplace>`，不然會說已經是最新版，再 `claude plugin update <plugin>@<marketplace>`，沒裝過的把 `update` 換成 `install`
- **Codex**：`timsu92` 的先 `codex plugin marketplace upgrade timsu92`，`openai-curated-remote` 不用也不能這樣更新，再 `codex plugin add <plugin>@<marketplace>`。它不會自動帶上依賴，所以四個 plugin 都要各自裝

真的裝不到的，走到對應階段時要改用什麼，寫進 `docs/agents/workflow.md`。

### 指令

- **必要**：`git` 2.36 以上 (審整個 PR 時用到 `--remerge-diff`，Ubuntu 22.04 內建的 2.34 不夠)、`python3`，tracker 是 GitHub 時加上 `gh`，是 GitLab 時加上 `glab` 與 `jq`
- **選用**，沒有就標「不適用」：`tmux` 加上 zsh 或 bash (好幾組 ticket 才能各開 window，不然一組做完再做下一組)、`codex` (review 時的第二個 reviewer)

**Step 1 完成的判準**：上面每一項都有「有 / 缺 / 不適用」的結論。

## Step 2：補齊 stock 三份

`docs/agents/issue-tracker.md`、`triage-labels.md`、`domain.md` 缺任何一份，請使用者跑 `/mattpocock-skills:setup-matt-pocock-skills`，等它跑完再回來。那支 skill 會問 issue tracker 在哪、標籤怎麼命名、domain 文件是單一還是多 context。

stock 三份都有之後，`issue-tracker.md` 第一行是 `# Issue tracker: Local Markdown`、而且還沒有 `## 檔案的位置與編號` 一節時，先問使用者用哪一種編輯器看這些 issue 檔：一般 markdown，或是 Obsidian。再把 [local-tracker.md](local-tracker.md) 從 `# Issue tracker: Local Markdown` 到結尾原樣蓋掉 `issue-tracker.md`，〈欄位〉一節只留選的那一種寫法。檔案裡有 mattpocock 本地版沒有的小節時，蓋掉之前先問使用者要不要保留，保留的接在新內容的後面。已經有 `## 檔案的位置與編號` 的不重寫，理由跟下面的〈待決問題的操作〉一樣。`.scratch/` 底下已經有 mattpocock 格式的 issue 時，問使用者要不要照新的位置、編號與欄位搬過去，搬的話一併改掉指向它們的連結。

tracker 是本地 markdown 時，接著檢查 `setup-matt-pocock-skills` 寫進 repo 的其他地方，也就是 `CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊，以及 `docs/agents/` 底下除了 `issue-tracker.md` 以外的檔案。照 mattpocock 本地版描述 tracker 的句子，例如 issue 放在 `.scratch/`、一個 feature 一個資料夾、狀態寫在 `Status:` 行，改成 problem-router 本地版的說法：issue 在 `docs/issues/`、PR 在 `docs/PR/`、種類與狀態是欄位，細節見 `docs/agents/issue-tracker.md`。判斷看意思，不比對固定的字串，因為 `setup-matt-pocock-skills` 改版後寫法會變。只改說明 tracker 在哪、檔案怎麼排、狀態寫在哪的句子，其他提到 `.scratch/` 或 `Status:` 的句子不動，例如記錄 issue 從 `.scratch/` 搬過來的歷史，或與 tracker 無關的 `Status:`。mattpocock 的 skill 多半不寫出 tracker 檔的檔名，靠這個區塊找到它，所以摘要寫錯，agent 最先讀到的就是錯的位置。這一項不論 `issue-tracker.md` 是不是剛換過都要檢查，因為重跑 `setup-matt-pocock-skills` 會原地更新 `## Agent skills` 區塊，錯的摘要會回來。skill 本文寫死的 `.scratch/` 不用管，`issue-tracker.md` 開頭已經說明一律改照它。

接著，`issue-tracker.md` 沒有〈待決問題的操作〉一節 (標題 `## 待決問題的操作`) 時，把這個 repo 的 tracker 對應的那一版從 [pending-questions.md](pending-questions.md) 原樣附在檔案最後。tracker 的種類看 `issue-tracker.md` 第一行的 `# Issue tracker: <種類>`。`setup-matt-pocock-skills` 不是這個 plugin 的，所以這一節由這支補上，重跑這支或跑 `problem-router:upgrade-problem-router` 時，缺了才補。已經有這一節的不重寫，不論是手寫的還是先前補的，因為重寫會蓋掉使用者改過的內容。

〈PR 的操作〉一節 (標題 `## PR 的操作`) 用同樣的規則從 [pull-requests.md](pull-requests.md) 補，本地 markdown 的不用補。檔案別處已經寫了這個 repo 自己開 PR 的規則 (例如一律先開 draft) 時，那些句子留著，範本裡跟它衝突的那一行照它改。

**Step 2 完成的判準**：stock 三份都存在，`issue-tracker.md` 有〈待決問題的操作〉一節，不是本地 markdown 的還有〈PR 的操作〉一節。tracker 是本地 markdown 時，`issue-tracker.md` 也已經是 problem-router 的本地版，只留一種欄位寫法，而且 `## Agent skills` 區塊與 `docs/agents/` 的其他檔案都沒有照 mattpocock 本地版描述 tracker 的句子。

## Step 3：建標籤

依 `docs/agents/triage-labels.md` 的字串建立缺少的標籤。已經存在而語意相同的沿用，不重建。

另外建兩個種類標籤 `spec` 與 `ticket`，什麼 issue 貼哪一個見 `problem-router:problem-router`〈種類標籤〉。tracker 上已經有意思相同、名字不同的標籤時 (例如用 `plan` 標記 ticket)，改名而不是另建一個，GitHub 用 `gh label edit <舊名> --name <新名>`，GitLab 用 `glab label edit -l <label id> -n <新名>` (label id 從 `glab label list` 取得)，已經貼了舊標籤的 issue 會跟著換。新建或改名時，`spec`、`ticket` 的 description 用下面表格的 Meaning，顏色不限。

tracker 是本地 markdown 時不建標籤，標籤只是 issue 檔裡的字串。舊標籤要改名時，改掉每個 issue 檔裡的那個字串。`triage-labels.md` 照樣要列出 `spec`、`ticket`，見下面。

tracker 分在好幾個 repo 時 (`issue-tracker.md` 寫明每個 repo 各自開 issue)，每個 repo 都照這一步建。repo 是哪一個以 `issue-tracker.md` 寫的為準，不從 git remote 推，因為 submodule 沒初始化或有好幾個 remote 時，推出來的會是別的 repo。

`triage-labels.md` 也要列出它們。檔案裡還沒有 `## Additional labels` 一節時，在最後加上：

```markdown
## Additional labels

除了上面五個 triage 角色,這個 repo 另外使用兩個 label 標記 issue 的種類,不屬於 triage 狀態

| Label    | Meaning                                  |
| -------- | ---------------------------------------- |
| `spec`   | 描述要做什麼的規格 issue                 |
| `ticket` | 一個要實作的單位,由 spec 拆出或是小變更  |
```

已經有這一節時，只補上或改掉那兩列，不另加一節。

**Step 3 完成的判準**：`triage-labels.md` 列的每個標籤 (包含 `spec`、`ticket`) 與五個 `wayfinder:*` 標籤，在 tracker 的每個 repo 上都存在。tracker 是本地 markdown 時，只要 `triage-labels.md` 列出了 `spec`、`ticket`。

## Step 4：寫 `docs/agents/workflow.md`

這份檔案只放 repo 專屬的事實，流程留在 `problem-router:problem-router`，因為這裡寫的會覆寫那支 skill，抄一份流程進來，skill 改版之後 agent 還是照舊的做。用訪談問出下面九件事，一次一題，每題都要問到能寫成具體的值為止：

1. **「跑完整測試套件」是哪幾個指令？** 哪些是條件式的（要 root、很慢、只在動到某個套件時跑）？哪些子專案的測試不算數？
2. **長期主線怎麼判定？integration branch、ticket branch 與 worktree 怎麼命名、放在哪裡？** 長期主線是 repo 自己的長期分支，別寫死分支名，因為階段結束後會忘了改，寫判定方式。integration branch 是一組 ticket 一條，從長期主線分出來，而一份 spec 可以有好幾組，所以名稱要看得出是哪一組，例如 `spec/<spec issue 編號>-<組的 slug>`。最後一個 `/` 之後的部分在整個 repo 不能重複，因為進度檔用它當檔名。
3. **展示指令輸出前要遮蔽什麼？** 專門找那些「預設不會被想成機敏資料、但足以偽造身分或存取」的欄位。
4. **ADR、manual 與其他文件的檔名慣例？** 哪些帶日期、哪些帶序號、哪些都不帶。spec 與 ticket 的全文在 tracker 上，實測的紀錄寫在 ticket、spec 或 ADR，所以不列 spec、計畫、spike 的檔案路徑，列了 agent 會照著多寫一份檔案。
5. **commit 與 PR 要帶什麼？** commit 訊息慣例、issue 編號帶在哪一邊。`mattpocock-skills:code-review` 的 Spec 軸靠這個回溯。
6. **既有文件的政策？** 哪些寫完就凍結，哪些舊文件沿用舊規則不改寫。ADR 只凍結內文，被取代時寫新的、刪掉舊的，不寫成只增不刪。
7. **哪些目錄唯讀？** prior art、規範原文這類只被引用、不被修改的東西。
8. **哪些測試整份 spec 只跑一次？** 慢的端到端或 smoke 測試。寫指令、需要的權限與環境，並標上「整份 spec 只跑一次」這幾個字，因為 `problem-router:problem-router` 靠它認出來。跑的時機由那支 skill 決定，這裡只另外寫 ticket 也要先跑一次的例外 (例如改到安裝步驟時)。
9. **哪些測試會搶固定名稱的外部資源？** network namespace、介面、socket、port、資料庫這類。兩組 ticket 或兩份 spec 同時進行時，這些測試要排隊跑。

九題問完，在檔案最後原樣加上這一節：

```markdown
## `.problem-router/` 是工作紀錄，還有沒做完的工作時不要刪

`problem-router:problem-router` 把每一組 ticket 做到哪裡、review 與驗收的報告、談需求時的筆記與 prototype 放在主 checkout 的 `.problem-router/`，不進版控。session 壓縮或換人接手時靠它接著做，刪掉就接不回來，而 `git clean -x` 也會刪到它。裡面有哪些東西見那支 skill 的 `progress-file.md`。
```

再照 [版本記錄](../upgrade-problem-router/version-record.md) 的格式，在檔案的標題下方寫入現在的 problem-router 版本。

**Step 4 完成的判準**：九題都有具體的值，沒有一題停在「看情況」，`.problem-router/` 那一節與版本記錄也寫了。

## Step 5：寫 `docs/agents/manual.md`

repo 有 manual 才做，沒有就跳過並在盤點表標「不適用」。

`problem-router:problem-router` 已經定了通用原則：top-down、Introduction / Problem / Related work / Method 四段、Method 用小標題切細、取捨的理由外包給 ADR。這份檔案補 repo 專屬的部分：

1. **manual 放哪、資料夾怎麼切？** 通常對齊程式碼的模組邊界。
2. **Method 段落切多細？** 細到 spec 與 ticket 能連到精確的錨點。
3. **連結怎麼寫？** 相對路徑加錨點的格式。
4. **哪些章節是這個 repo 特有的？**
5. **「還沒寫完」怎麼標？** 一個內文標記（`<!-- TODO -->` 之類），理由見 `problem-router:linting-a-manual` 的 `page-rules.md`〈未完成的地方標在內文〉。定出確切的字串，`problem-router:linting-a-manual` 會把殘留的標記撈出來。
6. **manual 不該指向什麼？哪幾頁允許沒有 inbound link？** 前者通常是凍結的文件（例如以前寫成檔案的 spec），後者通常是入口頁與暫存區。`problem-router:linting-a-manual` 的連結檢查要這兩個值，才跑得動孤兒頁與反向連結那兩項。

寫進專案文件的是這些旗標的值，列成清單，旗標名稱與值各寫一次，不寫成整條指令。值要每次跑的時候才算得出來時 (例如每個 submodule 的路徑)，清單裡寫產生它的那條指令。指令由 `problem-router:linting-a-manual` 照它自己的〈連結〉一節組，因為只有它知道 `check-links.py` 裝在哪裡，plugin 的安裝路徑又帶版本號，升版之後就失效，換成 Codex 也不在同一個位置。提到腳本時用「`problem-router:linting-a-manual` 的 `check-links.py`」稱呼。

`docs/agents/manual.md` 只寫這個 repo 專屬的值與規則。通用的寫法在 `problem-router:linting-a-manual` 的 `page-rules.md` 與 `readability.md`，在檔案裡寫這一句引用它們：「通用的寫法見 `problem-router:linting-a-manual` 的單頁規則與可讀性規則」。

**Step 5 完成的判準**：六題都有具體的值，第 5 題的字串能直接拿去搜尋，`problem-router:linting-a-manual`〈連結〉的四個旗標都寫了值。檔案裡有那一句引用，沒有抄進通用規則。

## Step 6：接上指向

在 `CLAUDE.md` 或 `AGENTS.md`（哪個已經存在就編輯哪個，兩個都沒有就問使用者要建哪一個）加一節：

```markdown
### Workflow

Repo-specific facts that override the `problem-router:problem-router` skill: test commands,
mainline branch, redaction list, file-naming, existing-document policy.
See `docs/agents/workflow.md`.
```

已經有這一節就更新內容，不重複追加。

## Step 7：回報

把盤點表的最終狀態列出來，說明哪幾項是這次補的、哪幾項標了不適用以及為什麼。然後告訴使用者：可以開始用 `problem-router:problem-router` 了，之後直接編輯 `docs/agents/*.md` 就能調整，重跑這支只在換 issue tracker 或想從頭來過時需要。

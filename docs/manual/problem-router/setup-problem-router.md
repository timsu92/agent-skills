# setup-problem-router

## 觸發條件

在一個新 repo 上第一次要用 `problem-router` 時，跑一次就好。它設了 `disable-model-invocation`，模型不會自己叫它，在 Claude Code 裡要由人打 `/problem-router:setup-problem-router`。之後要改測試指令、manual 結構這類設定，直接編輯 `docs/agents/` 底下的檔案，只有換 issue tracker 或想從頭來過時才重跑。

## 做什麼

依序走七步，每一步都有「完成的判準」，做到才往下：

1. **盤點**：逐項確認 repo 檔案、`CLAUDE.md` 或 `AGENTS.md` 的指向、tracker 上的標籤、要用到的 skill 是否都在，列成「有、缺、不適用」的表
2. **補齊 stock 三份**：`issue-tracker.md`、`triage-labels.md`、`domain.md` 缺了就請人跑 `/mattpocock-skills:setup-matt-pocock-skills`，三份都有之後再補上 `issue-tracker.md` 的〈待決問題的操作〉一節
3. **建標籤**：五個 triage 標籤、`wayfinder:*` 系列，以及分辨 issue 種類的 `spec`、`ticket`，已經有同義的就沿用。tracker 分在好幾個 repo 時每個都建，repo 以 `issue-tracker.md` 寫的為準
4. **寫 `docs/agents/workflow.md`**：一次一題訪談九件事，包含測試指令、分支命名、要遮蔽的機敏欄位、檔名慣例、唯讀目錄。最後在標題下方記下設定時的 problem-router 版本
5. **寫 `docs/agents/manual.md`**：repo 有 manual 才做，問出 manual 放哪、怎麼切、未完成標記的字串、manual 不該指向什麼、哪幾頁允許沒有 inbound link。通用的寫法只寫一句引用單頁規則與可讀性規則。lint 只寫旗標的值，不寫整條指令，指令由 `linting-a-manual` 自己組，因為只有它知道腳本裝在哪裡
6. **接上指向**：在 `CLAUDE.md` 或 `AGENTS.md` 加一節指向 `workflow.md`，沒有這一行那份檔案沒人讀得到
7. **回報**：列出盤點表的最終狀態，說明哪些是這次補的

〈待決問題的操作〉是 [`problem-router`](problem-router.md) 暫停 ticket 時要用的四個動作，也就是開問題 comment 並取得連結、在 comment 後面寫答案、在本文的〈待決問題〉節加一行、把那一行打勾。這四個動作在 GitHub、GitLab 與本地 markdown 上的指令各不相同，所以 setup 看 `issue-tracker.md` 第一行的 tracker 種類，把 `pending-questions.md` 裡對應的那一版原樣附在檔案最後，不改寫。GitHub 版的每個指令都明確帶上 `-R <owner>/<repo>`，GitLab 版的 `glab issue` 帶上 `-R <project 網址>`、`glab api` 帶上 `--hostname` 與指定 project 的 `--placeholder`，因為 tracker 分在好幾個 repo 時，讓 CLI 從所在目錄推會寫到別的 repo，而 `glab api` 在 git 目錄外面還會預設打 `gitlab.com`。有些自架的 GitLab 用路徑查 project 會回 404，那時 `--placeholder` 改用 project 的數字 id。這一節不是 `mattpocock-skills:setup-matt-pocock-skills` 產的，所以由 setup 補上，重跑 setup 或跑 `upgrade-problem-router` 時缺了才補。已經有這一節的不重寫，不論是手寫的還是先前補的，因為重寫會蓋掉使用者改過的內容。這三種以外的 tracker，setup 會問使用者四個動作各怎麼做，再照同樣的結構寫成一節。

tracker 是本地 markdown 時，setup 先用 `local-tracker.md` 蓋掉 `issue-tracker.md`，再補〈待決問題的操作〉。檔案裡有 mattpocock 本地版 (`mattpocock-skills:setup-matt-pocock-skills` 寫的本地 markdown tracker) 沒有的小節時，蓋掉之前先問使用者要不要保留。mattpocock 本地版一個 feature 一個資料夾，編號只在資料夾裡唯一，沒有「關閉」，也沒有地方貼種類標籤，problem-router 照 GitHub 寫的〈關 issue〉、frontier 與小變更都做不下去。所以本地版改成跟 GitHub 同形：issue 與 PR 各一個資料夾、全 repo 一套編號、種類與開關都是欄位。tracker 檔一律直接 commit 在長期主線上，因為狀態放在 git 裡，跟著 ticket 的 branch 走的話，別的 worktree 要等 merge 才看得到，算出來的 frontier 會過時。欄位預設寫在檔頭的幾行字，Obsidian 改用 frontmatter，因為它的 Properties 能篩選，但屬性裡只認得 wikilink。標籤不用事先建，所以 Step 3 在本地 tracker 只補 `triage-labels.md`。

換掉 `issue-tracker.md` 還不夠，因為 `mattpocock-skills:setup-matt-pocock-skills` 也在 `CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊寫了一行 tracker 的摘要，說 issue 放在 `.scratch/`。`mattpocock-skills:implement`、`mattpocock-skills:triage`、`mattpocock-skills:code-review` 都不寫出 tracker 檔的檔名，靠這個每個 turn 都載入的區塊找到它，所以 agent 最先讀到的會是錯的位置。setup 因此在 `mattpocock-skills:setup-matt-pocock-skills` 寫進 repo 的地方，也就是那個區塊與 `docs/agents/` 的其他檔案，找出照 mattpocock 本地版描述 tracker 的句子改掉。找法看意思而不是一份固定的字串清單，`mattpocock-skills:setup-matt-pocock-skills` 改版後多寫的句子也找得到。只改說明 tracker 在哪、檔案怎麼排的句子，記錄 issue 從 `.scratch/` 搬過來的歷史這類句子保留。skill 本文寫死的 `.scratch/`，不論是叫 agent 寫到那裡 (`to-tickets`)，還是到那裡找 spec (`code-review`)，都交給 `issue-tracker.md` 開頭那句「一律改照這份」，那句也直接寫出 issue、PR 與 spec 檔在哪，不逐支處理。不放 `.scratch/README.md` 當路標，因為 skill 叫 agent 建檔時，agent 不會先列資料夾，而建出 `.scratch/` 反而讓錯的位置看起來是對的。重跑 `mattpocock-skills:setup-matt-pocock-skills` 會原地更新那個區塊，錯的摘要會回來，所以重跑之後要再跑一次 setup。

## 依賴

- **`mattpocock-skills:setup-matt-pocock-skills`**：產生 stock 三份設定檔
- **issue tracker 的寫入權限**：第 3 步要在 tracker 上建標籤

## 升級注意

- 第 1 步檢查的 skill 清單是照 [`problem-router`](problem-router.md) 點名的 skill 抄的。`problem-router` 多點名或少點名一支，這份清單要一起改
- `mattpocock-skills:setup-matt-pocock-skills` 產出的檔名或格式變了，第 2 步的判斷就會失準
- `pending-questions.md` 的 GitHub 與 GitLab 兩版，指令寫死了 `gh` 或 `glab` 的用法與連結格式。這兩個 CLI 改了輸出或參數，那一版就要跟著改
- 那一節的標題 `## 待決問題的操作` 同時是 [`upgrade-problem-router`](upgrade-problem-router.md) 偵測的字串，也是 `SKILL.md` 第 2 步判斷「已經有這一節」的字串，所以改標題時，`pending-questions.md`、`SKILL.md` 第 2 步與遷移項目要一起改

## 與其他 skill、plugin 的關係

- 它替 [`problem-router`](problem-router.md) 準備環境，`problem-router` 發現缺設定檔時會叫人來跑它
- 它把 repo 設定到當時的版本，之後的版本由 [`upgrade-problem-router`](upgrade-problem-router.md) 接手，版本記錄就是兩者的交接點。在加入這一節之前設定的 repo 沒有那一節，由 upgrade 補上
- 第 5 步問出的未完成標記字串，以及「不該指向什麼」「哪幾頁允許沒有 inbound link」兩題的答案，就是 [`linting-a-manual`](linting-a-manual.md) 要用的值

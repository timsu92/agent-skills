# ticket 層：一張 ticket 一份 plan

spec 層的 ticket 迴圈每取出一張 ticket，就照這裡走一遍。五步固定順序：worktree、`superpowers:writing-plans`、`superpowers:subagent-driven-development`、`problem-router:closing-a-plan`、`superpowers:finishing-a-development-branch`。

**完成判準**：ticket 已關閉並讀回確認，這張的 commit 已在 integration branch 上，integration branch 的完整測試套件是綠的，worktree 已清掉。

新的 session 接手一份已經開工的 plan 或 ledger (包括從暫停的 ticket 接著做) 時，先照 [codex-review.md](codex-review.md)〈開工檢查〉檢查 Codex，並照 spec issue (小變更是它的 issue) 上最新那則 Codex 的 comment 更新 ledger 的 `Override:` 那一行，因為上一個 session 選的「不用 Codex」不帶到這一個。

只有一張 ticket 時，前三步照做，但 SDD 的最終 review 不單獨跑，之後接 [spec-layer.md](spec-layer.md)〈收尾〉，在那裡與 `mattpocock-skills:code-review` 合成一次 review。順序見 SKILL.md〈一張 ticket 時兩層疊成一層〉。

## Worktree

每張 ticket 一條 branch、一個 worktree。base 是這份 spec 的 integration branch，只有一張 ticket 時是長期主線。指令與命名見 `docs/agents/workflow.md`。

`EnterWorktree` 裸呼叫會從 `origin/<default-branch>` 開分支。先指定 base 建好，再讓 harness 接手：

```bash
git worktree add <path> -b <ticket 分支> <base>
```

含 submodule 的 worktree 刪除要 `--force`。

## `superpowers:writing-plans`

照 skill 原文執行，包括它對程式碼步驟的規則：步驟寫簽章與 spec 釘死的值，本體只給簽章與測試決定不了的演算法。下面五處是這條 pipeline 的覆寫。

### 1. header

原文的 `**Spec:**` 照填，路徑後面加錨點，指到這張 ticket 實作的那幾段。一份 spec 涵蓋好幾張 ticket，SDD 的 controller 卻把 `**Spec:**` 指到的全文當成 binding，錨點把範圍縮到這一張。另外多兩個欄位：

```markdown
**Ticket:** #<issue 編號>
**Base:** <integration branch>
```

`problem-router:closing-a-plan` 靠 `**Ticket:**` 回寫 tracker，`superpowers:finishing-a-development-branch` 的 Step 3 靠 `**Base:**` 判定 merge 回哪裡。

plan 也逐字帶一份 ticket 的 acceptance criteria。實作 subagent 只讀從 plan 切出來的 task brief，不會去撈 issue，把驗收標準壓在網路與 auth 上太脆。ticket 與 plan 因此重複一段，那是刻意的：ticket 是追蹤面，plan 是執行面，兩邊漂移由 `problem-router:closing-a-plan` 抓。

### 2. 測試步驟寫測試規格

原文要求測試步驟附上測試名稱與斷言的程式碼。這裡改成寫規格，理由是寫 plan 的 agent 還沒看過實作，而實作者看得到真實程式碼，由它寫出的測試才抓得到 plan 沒想到的破綻。

測試步驟改成四行，四行都要填滿：

```markdown
- [ ] **Step 1: Write the failing test**

**行為**：<一句話，這條測試證明什麼能力存在>
**測試位置**：<從 spec 的 Testing Decisions 抄過來>
**期望值來源**：<獨立於受測程式碼的來源：手算的 literal、規範條號、已知良好的樣本>
**必須抓到的破綻**：<三到五個具體的產品碼變異，每一個都該讓這條測試變紅>
```

四行分別擋掉一種廢測試：「行為」擋掉測 import，「測試位置」擋掉往內部細節鑽，「期望值來源」擋掉用同一支程式算出期望值的 tautological test，「必須抓到的破綻」是收尾的 mutation check 前移。

測試位置不在 spec 的 Testing Decisions 上時，實作者回報 `NEEDS_CONTEXT`，controller 照 [pausing.md](pausing.md) 暫停這張 ticket 問人，決定後回填進 spec 的 Testing Decisions 再繼續。

### 3. manual 的 task 只列主題與對照來源

寫 plan 時要寫的行為還不存在，預寫的 manual 內文會描述一個想像中的版本。manual 的 task 改成列出：

- **要寫的主題**：哪一頁、哪一節，新開還是改寫
- **對照來源**：每個主題要對照哪段程式碼、哪條規範、哪份 spike 數據

實作者看著 HEAD 寫，照 `docs/agents/manual.md`、[單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md)，寫完照單頁規則的〈連結的方向與斷連結〉跑一次 `check-links.py`。plan 只寫「照這三份寫」，不把規則抄進 plan，因為 plan 是凍結的，抄進去的規則會停在寫 plan 那天的版本。這個 task 排在它描述的程式碼 task 之後。

### 4. 對外界的斷言附證據

plan 裡關於外界的每一句話（規範怎麼規定、kernel 或函式庫怎麼表現、某個 offset 或常數是多少），包括 Global Constraints 裡用來撐決定的理由，都附上證據：規範條號、spike 路徑、實測輸出、程式碼位置。

拿不出證據的標成**假設**，並在用到它的 task 裡加一個先驗證的步驟。驗證推翻假設時，照 `docs/agents/workflow.md` 處理被推翻的決定。

### 5. 用 context pointer，不重述

task 內文需要 spec、manual、ADR 或前一個 task 的內容時，寫出錨點或 commit，不把內容抄進來。SDD 的 task brief 是從 plan 原文切出來的，所以 plan 裡抄一份，就多一份會漂移的副本。

例外是第 1 項的 acceptance criteria。所有 pointer 都指向 repo 裡的檔案或 commit，實作者離線也讀得到。

## `superpowers:subagent-driven-development`

照單全收，五處覆寫，三處值得留意。

**implementer 一律用 sonnet。** 原文〈Model Selection〉依任務複雜度在三個等級之間挑，「需要設計判斷」的任務會用到最強的模型。這條 pipeline 的設計判斷在 spec 與 plan 就做完了，所以 implementer 一律派 sonnet，dispatch 時明寫。唯一的例外是原文的 fix round 4、5：那時 implementer 已經卡住，照原文升一級。reviewer 的模型照原文挑，最終的全 branch review 仍用最強的模型。

**要人決定的事暫停這張 ticket，session 不停。** 原文三處「停下來問人」都照 [pausing.md](pausing.md) 改。SDD 開工時在 ledger 第一行的 plan 識別之後寫一行 `Override: SDD 說停下來問人的地方照 problem-router 的 pausing.md 暫停這張 ticket。Ruling 照 pausing.md〈不暫停的裁決〉三段。派 task reviewer 與最終 reviewer 時附上 problem-router 的 findings.md〈派 reviewer 時附上的回報欄位〉那一段，findings 回來照 findings.md〈分類與處理〉分類之後才處理。分類時有 finding 要比較做法的，照 problem-router 的 codex-review.md〈比較做法〉，進 fix round 1 與最終 review 的 fix wave (只有一張 ticket 時是合成的 review 的 fix dispatch) 之前也要等比較有結果。workspace 裡有 compare-<N>-<k>.md 而 ledger 沒有對應的 compare 那一行，就是比較還沒做完，接著做的方式見該節。ledger 裡標 外觀 的 minor 一律進最後那次 fix wave。task review 照 problem-router 的 codex-review.md 與 task reviewer 同時跑 Codex，輸出在 workspace 的 codex-task-<N>.txt，兩邊都回來 (或 Codex skipped) 才進 fix round 1，Codex 的 P0、P1 當 Critical，P2 當 Important，P3 當 Minor。最終 review 也照 codex-review.md 與最終 reviewer 同時跑 Codex，輸出在 workspace 的 codex-final.txt。修正之後的 re-review 只在那一輪修的 finding 有 Codex 提的才讓 Codex 加入，做法見 problem-router 的 codex-review.md〈re-review〉，清單裡 Codex 提的標 (Codex)，修正者拿到的清單先寫成 workspace 裡的檔案，兩邊都回來 (或 Codex skipped) 才往下。task 的 completion line 寫明被分類成誤報、既有問題、很難發生又很難修、要人決定或不採用的替代做法的條數`，因為壓縮之後 controller 只重讀 ledger，到修正迴圈的 breaker 與最終 review 時，最近的文字是 SDD 原文。這個 session 不用 Codex 時，這一行最後再加 `Codex off for this session`，壓縮之後 controller 才不會再問。spec 只有一張 ticket 時，這一行也再加 `只有一張 ticket，task 迴圈做完不跑 SDD 的最終 review，接 problem-router 的 spec-layer.md〈收尾〉合成的 review，一次 fix dispatch。`，因為壓縮之後 controller 只讀得到 ledger，會照 SDD 原文單獨跑最終 review 與 fix wave，〈收尾〉就多一次 fix dispatch。多張 ticket 時不加。新開的 ledger 照 spec issue (小變更是它的 issue) 上最新那則 Codex 的 comment 抄，已經開著的 ledger 在使用者選的當下補上，做法見 codex-review.md〈開工檢查〉。

**task review 同時跑 Codex。** 派 task reviewer 的同一個回合，在背景啟動 Codex，兩邊都回來才進 fix round 1，做法見 [codex-review.md](codex-review.md)〈task review〉。

**最終 review 與 re-review 同時跑 Codex。** 最終 review 在派最終 reviewer 的同一個回合啟動 Codex，每一輪修正之後的 scoped re-review 只在那一輪修了 Codex 提的 finding 時才讓 Codex 加入，做法見 [codex-review.md](codex-review.md)〈最終 review 與 code-review〉與〈re-review〉。只有一張 ticket 時最終 review 併進 [spec-layer.md](spec-layer.md)〈收尾〉。

**review 回來的 findings 先分類再處理。** task review 與最終 review 的 findings，controller 照 [findings.md](findings.md) 確認並歸類，派這兩種 reviewer 時也附上它〈派 reviewer 時附上的回報欄位〉那一段。SDD 原文把 findings 直接交給修正者，所以 ledger 的 `Override:` 那行也寫了這條。

**ledger 是跨 compaction 存活的東西。** 每個 task 完成、每一輪 fix、每一條裁決都寫進去，收尾要靠它回填。

**task reviewer 對 plan 沒有豁免權。** 它的 calibration 明寫：就算是 plan 明文要求的東西，只要構成缺陷（空斷言的測試、整段重複的邏輯），照樣開單並標記 `plan-mandated`，交 controller 裁決，符合 [pausing.md](pausing.md)〈什麼會暫停〉的才暫停。plan 不替自己的產出打分數。

**workspace 留到 `problem-router:closing-a-plan` 做完才刪。** SDD 原文在最終 review 乾淨後就刪掉 plan 的 workspace，連同 ledger。ticket 迴圈不一定有人讀它最後那則訊息裡的〈Rulings I made〉，`problem-router:closing-a-plan` 要從 ledger 把裁決收進 plan 與 ticket，才算有人看得到。

## 測試的紀律

實作者主要照 `superpowers:test-driven-development` 與它的 `writing-good-tests.md`：Iron Law（先有紅燈測試才寫產品碼）、Gate Function（寫測試前先講出哪個產品碼改動會讓它變紅，而且那是 bug 不是決策）、Mutation Check（收尾前心算變異，每個變異至少要有一條測試接住）。

`mattpocock-skills:tdd` 提供三個反模式的名字，寫進 plan 的測試規格當檢查項：

- **implementation-coupled**：mock 內部協作者、測私有方法、繞過介面從側面驗證。徵兆是重構就壞、但行為沒變
- **tautological**：期望值用受測程式碼的邏輯算出來，所以恆真
- **horizontal slicing**：先寫完所有測試再寫實作，測到的是想像中的形狀

## `problem-router:closing-a-plan`

SDD 的最終 review 乾淨之後呼叫它，只有一張 ticket 時是 [spec-layer.md](spec-layer.md)〈收尾〉合成的 review 乾淨之後。它檢查這次執行有沒有讓上游失效，並回寫 tracker、關掉這張 ticket。

## `superpowers:finishing-a-development-branch`

base 是 `**Base:**` 寫的 integration branch。開始之前先把它最新的 tip merge 進這張的分支，並行時別張可能已經先 merge 了，有衝突就在這裡解。然後跑完整測試套件，spec 層才跑的測試這裡不跑。選項依 spec 層的授權直接選「Merge back to <base-branch> locally」，merge 後清掉這張的 worktree，回到 spec 層查下一個 frontier。

merge tip 帶進來的別張改動讓 `problem-router:closing-a-plan` 的結論不成立時（例如兩張改了同一段 manual），回頭補做 `problem-router:closing-a-plan` 受影響的那幾項再 merge。

# spec 層：一份 spec 一條 integration branch

一份 spec 從寫成檔案到開出 PR 都在這一層。好幾份 spec 可以同時各走各的，每份有自己的 integration branch 與 ticket 迴圈。

## 開工對帳

開新的 spec 之前，查 tracker 上還開著的 spec issue：它的 PR 已經 merge 了，issue 卻還開著的，照〈關 issue〉關掉。PR merge 的時候 agent 常常不在場，這裡是補上的地方。

**完成判準**：每一個 PR 已 merge 的 spec issue 都讀回來確認是關閉的。

## `/mattpocock-skills:to-spec`

**spec 的主體是檔案，issue 是追蹤面。** skill 原文的 step 3 說發到 issue tracker，這裡兩邊都留，內容分開：

- **檔案**：完整七段（Problem Statement、Solution、User Stories、Implementation Decisions、Testing Decisions、Out of Scope、Further Notes），這是唯一的事實來源。位置照 `docs/agents/workflow.md` 的檔名慣例
- **issue**：只放 Problem Statement 與 Solution 兩段，加一條指向檔案的連結，貼 `ready-for-agent`，再照 [SKILL.md](SKILL.md)〈種類標籤〉貼 `spec`

同一段內容只寫一次，issue 與檔案就不會漂移。

**spec 連 manual 與 ADR。** 設計的來由住在 manual，決策的理由住在 ADR，spec 引用它們，不重述。

### 測試位置分三層定案

skill 原文的 step 2 要求先畫出要測的位置並跟人確認，三條原則照收：**優先用既有的位置，位置越高層越好，數量越少越好，理想是一個。**

只有大方向的位置在 spec 定案，細的往後放：

| 決策 | 落點 |
|---|---|
| 難以逆轉、有真實取捨的設計選擇 | ADR，manual 引用它，spec 再引用 |
| 大方向行為 | spec 的 Implementation Decisions |
| 測試從哪一層切入 | spec 的 Testing Decisions（要人點頭） |
| 邊界與錯誤的分類（畸形輸入、缺欄位、格式錯） | ticket 的 acceptance criteria |
| 那些行為各自怎麼測 | plan 的測試規格 |

Testing Decisions 就是 `mattpocock-skills:tdd` 要求「先跟人確認」的 seam。實作的 subagent 找不到人問，所以 seam 在這裡先定好。

## `/mattpocock-skills:to-tickets`

一份 spec 只有一張 ticket 時跳過這一步，spec issue 本身就是那張 ticket，照 [SKILL.md](SKILL.md)〈種類標籤〉補貼標籤。

**每張 ticket issue 貼 `ticket`**，見 [SKILL.md](SKILL.md)〈種類標籤〉。

**ticket 裝 what，plan 裝 how。** ticket 寫端到端行為與 acceptance criteria，加上連回 spec、manual、ADR 的連結。檔案路徑與程式碼片段留給 plan。

**ticket 清單回寫 spec 檔**，連同依賴關係，之後讀 spec 的人才看得出這份 spec 被切成了什麼。

## 授權

`to-tickets` 發布完、進 ticket 迴圈之前，向人要兩項授權，一次問完：

- **merge**：每張 ticket 的 `superpowers:finishing-a-development-branch` 直接選「Merge back to <base-branch> locally」，merge 回 integration branch，不再逐張詢問
- **關 ticket**：每張 ticket 的 `problem-router:closing-a-plan` 收尾時照〈關 issue〉關掉它

`superpowers:subagent-driven-development` 把「merge 進共用分支」列為四種停止情況之一，沒有這份授權，每張 ticket 收尾時都會照 [pausing.md](pausing.md) 暫停。授權以 comment 留在 spec issue 上。SDD 的 ledger 在每份 plan 收尾後就刪了，spec issue 才是之後每張 ticket 的 controller 都讀得到的地方。

只有一張 ticket 時不需要這份授權，因為收尾是開 PR，不是 merge。

## 開 integration branch

先照 [codex-review.md](codex-review.md)〈開工檢查〉檢查 Codex，只有一張 ticket 時也要檢查。然後從長期主線分出來，指令與命名見 `docs/agents/workflow.md`。只有一張 ticket 時不開。

## ticket 迴圈

新的 session 接手這份 spec 的 ticket 迴圈時，先照 [codex-review.md](codex-review.md)〈開工檢查〉檢查 Codex，因為上一個 session 選的「不用 Codex」不帶到這一個。

每張 ticket 照 [ticket-layer.md](ticket-layer.md) 走完，每關掉或暫停一張就查一次 frontier：

**frontier**：這份 spec 底下還開著、每個 blocker 都已關閉、而且〈待決問題〉沒有未打勾那一行的 ticket。暫停的 ticket 不在 frontier 裡，辨認方式見 [pausing.md](pausing.md)〈暫停的 ticket 在 tracker 上〉。

frontier 空了而 spec 底下還有開著的 ticket，要先看剩下的是不是都是暫停的 ticket 或被它們擋住的 ticket。是的話照 [pausing.md](pausing.md)〈session 什麼時候停〉停下來，列出待決問題。不是的話代表依賴圖有環或某個 blocker 在別的 spec，照 [pausing.md](pausing.md) 把問題寫在 spec issue 上。

**搶不搶外部資源**：固定名稱的 network namespace、介面、socket、port、資料庫這類，同時跑的兩組測試碰到同一份就會互相打掉。`docs/agents/workflow.md` 有寫的照它，沒寫的自己判斷，判斷結果在 spec issue 留一則 comment，之後每張 ticket 的 controller 都讀得到。這個判斷同時適用於同一份 spec 的票之間，以及跟別份 spec 之間。

### 一次一張還是並行

frontier 上有好幾張票，而且它們的測試彼此不搶外部資源、結果不影響彼此、實作項目不互相依賴時，**並行**。其他情況**一次一張**，取 frontier 裡、spec 檔 ticket 清單排最前面的那張。

並行時：

- **每張票一個 controller**：各自在自己的 worktree 跑完整個 ticket 層。開這份 spec 的那個 session 當 coordinator，負責派票、查 frontier、spec 層的收尾，它自己不跑 ticket 層。某張 ticket 暫停時怎麼辦，見 [pausing.md](pausing.md)〈角色〉
- **plan 各寫各的**：因為可以並行代表彼此不擋，所以前一張的成果不會改變後一張的前提
- **merge 回 integration branch 一次一張**：照 [ticket-layer.md](ticket-layer.md)〈`superpowers:finishing-a-development-branch`〉先把 integration branch 最新的 tip merge 進自己的分支、重跑測試，綠了才 merge 回去。兩張同時要 merge 時，後到的那張重做這一步
- **新解鎖的票**：一張關掉時 frontier 可能多出新票，coordinator 照同樣的判斷決定要不要再開一個 controller

**跟別份 spec 同時跑時**，會搶外部資源的那幾組測試要排隊跑。

## 收尾

spec 底下每張 ticket 都關閉了才進來。四步固定順序。spec issue 本文的〈待決問題〉有一行沒打勾時，不往下一步走，見 [pausing.md](pausing.md)。

只有一張 ticket 時，SDD 的 task 迴圈做完就進來，SDD 的最終 review 併進第 1 步，`problem-router:closing-a-plan` 插在第 1 步與第 2 步之間，那張 ticket 就是 spec issue，留到第 4 步才關。

### 1. `mattpocock-skills:code-review`

對 integration branch 從長期主線的 merge-base 開始審。它補上 ticket 層拿不到的兩件事：

- **Standards 軸**：具名的 code smell 基線。ticket 層 task review 問的是開放式問題，具名的東西抓得準
- **Spec 軸**：從 commit message 與 PR body 的 `#N` (或〈引用 issue〉的跨 repo 寫法) 回溯到 issue，再到 **spec 檔**。它比對的是整份 spec，所以只能在這一層跑，在單張 ticket 的 diff 上跑會把還沒輪到的 ticket 都報成漏做

兩軸的報告分開呈現，不合併排序。

派 Standards 與 Spec 的同一個回合，照 [codex-review.md](codex-review.md)〈最終 review 與 code-review〉在背景跑 Codex。派這兩個 sub-agent 時，照 [findings.md](findings.md)〈派 reviewer 時附上的回報欄位〉加上那一段。兩份報告與 Codex 都回來 (或 Codex `skipped`) 之後，Codex 的等級照 [codex-review.md](codex-review.md)〈Codex 的等級〉對應，與兩份報告的 findings 一起照 [findings.md](findings.md)〈分類與處理〉確認並分類，再進下面的〈findings 一次處理〉。分類時有 finding 要比較做法的，照 [codex-review.md](codex-review.md)〈比較做法〉，進 fix dispatch 之前要等比較有結果。

**findings 一次處理**：一次 fix dispatch 帶完整清單、一次 scoped re-review、裁決殘留。那一輪修的 finding 有 Codex 提的，Codex 也加入 re-review，見 [codex-review.md](codex-review.md)〈re-review〉。逐條自己修會讓每個 fixer 各自重建 context、各自重跑測試。修的時候跟 spec 或 manual 不一致，照 `problem-router:closing-a-plan` 第 2 項的兩類處理：只換做法的自己裁決並更新 manual，功能或意思變了的照 [pausing.md](pausing.md) 暫停，問題寫在 spec issue 上。

**只有一張 ticket 時，這一步是合成的 review。** 它同時是 SDD 的最終 review，所以 SDD 的最終 reviewer、Standards、Spec 與 Codex 四路平行：

1. 四路在同一個回合派出去，SDD 的最終 reviewer 照 SDD 的做法派 (並附上 ledger 裡延後與停放的 minor)，Codex 這一路的範圍與檔案見 [codex-review.md](codex-review.md)〈只有一張 ticket 時〉。三個 subagent reviewer 都附上 [findings.md](findings.md)〈派 reviewer 時附上的回報欄位〉那一段
2. 四路都回來 (或 Codex `skipped`) 才分類，四路合成一份清單，兩個以上 reviewer 指到同一處的照 [findings.md](findings.md)〈分類與處理〉合併
3. 一次 fix dispatch 帶完整的清單，不另外再有一次最終 review 的 fix wave
4. 一次 scoped re-review，那一輪修的 finding 有 Codex 提的，Codex 也加入。裁決殘留，不再有第二次修正

SDD 的最終 review 與它的 fix wave 不再單獨跑，因為這一次已經涵蓋它們。

**spec 層 review 的紀錄**：這一層沒有 ledger，而每張 ticket 的 workspace 早已刪了，所以沒修的東西只留在聊天裡的話，之後沒有地方查得到。多張 ticket 時，`findings 一次處理` 做完 (fix dispatch、scoped re-review、殘留裁決都完成) 之後、第 3 步開 PR 之前，在 spec issue 留一則 comment，標題是 `## spec 層 review 的紀錄`，內容一項一行，分三類：

- **裁決**：這一層的每一條 `Ruling:` (`建議不修`、`保留實作者的做法`、殘留裁決，照 [pausing.md](pausing.md)〈不暫停的裁決〉的三段)，加上每次比較的那一行，形狀見 [codex-review.md](codex-review.md)〈比較做法〉步驟 6，不寫 `Task <N>: `
- **誤報**：finding 與為什麼不成立，形狀照 [findings.md](findings.md)〈分類與處理〉的誤報，不寫 `Task <N>: `
- **沒修的其他 Minor**：一條一行，一句話

**草稿是這一層的 ledger。** 有 fix dispatch 時，那則 comment 要等 re-review 做完才貼，而 re-review 最久 50 分鐘，壓縮可能發生在這段時間，所以分類與裁決不能只放在 context 裡。兩份報告與 Codex 都回來 (或 Codex `skipped`) 的時候，在分類之前就建立 `.superpowers/codex/spec-<spec issue 編號>-record.md` (資料夾與它的 `.gitignore` 照 [codex-review.md](codex-review.md)〈最終 review 與 code-review〉建)。review 什麼都沒報的話，它不用再改就是最後要貼的樣子，所以先建好才不會漏貼。內容就是最後要貼的樣子，三類各一個標題，空的寫「無」：

```markdown
## spec 層 review 的紀錄

### 裁決
無

### 誤報
無

### 沒修的其他 Minor
無
```

之後每分類出一條誤報或沒修的其他 Minor、每做一個裁決或比較，就在對應那一類加一行，原本的「無」換掉。分類之後、派 fix dispatch 之前先記一次，因為那時 controller 讀過程式碼的判斷最完整。殘留裁決與 re-review 之後的裁決做完就補。Codex 的輸出檔有沒有不用 sandbox 的說明，照 [codex-review.md](codex-review.md)〈沒有 sandbox 時的通知〉檢查 `.superpowers/codex/spec-<spec issue 編號>.txt` 與 `spec-<spec issue 編號>-*.txt`，有就在貼出之前，在三類之後另起一行補上那一句，不放進任何一類，因為放在〈裁決〉底下會被帶進 PR 的〈偏離〉。

re-review 做完、草稿補齊之後，把草稿原樣貼成 spec issue 上的那則 comment，tracker 上只有這一則。沒有要修的東西、不派 fix dispatch 的話，分類做完就貼，不等 re-review。給使用者的回報可以再提這些，但紀錄是那則 comment。壓縮之後靠這兩樣東西找到自己在哪，也就是草稿與 `.superpowers/codex/spec-<spec issue 編號>-fixes.md`。草稿存在而 spec issue 上還沒有這個標題的 comment，表示還在分類、修正或 re-review 之中，讀草稿接著做，已經記下的不重做，也不重新分類。草稿三類都還是「無」而且沒有 `fixes.md` 的話，分類還沒做完或沒有東西要記，從分類做起。`fixes.md` 有沒有存在告訴你 fix dispatch 派了沒有。comment 已經在，草稿就不再改，直接往下一步。

只有一張 ticket 時不另寫這則 comment。ledger 一路留到合成的 review 之後，所以這些項目是 ledger 裡 `Task final:` 開頭的行，由 `problem-router:closing-a-plan` 第 5 項寫進 spec issue 上的 resolution comment (spec issue 就是那張 ticket)。

### 2. spec 層的測試

跑 `docs/agents/workflow.md` 標明「整份 spec 只跑一次」的那些測試。

### 3. `superpowers:finishing-a-development-branch`

base 是長期主線，選「Push and create a Pull Request」。tracker 是本地 markdown 時，PR 是 `docs/PR/` 底下的檔案，不開在 GitHub 或 GitLab 上，所以改選「Keep the branch as-is」，再照 `docs/agents/issue-tracker.md` 的〈操作〉建 PR 檔，PR 檔的本文就是下面的 PR body。PR body 照 `mattpocock-skills:pr` 的模板，下面幾處覆寫。

整份 spec 的 commit 常常超過 50 個，人不會去讀程式碼。人讀過 spec 與 plan，所以 PR 要告訴他兩件事：每張 ticket 做得如何，以及過程中偏離了什麼、該對照 manual 的哪裡讀。

- **Summary**：ticket 清單，一張一行，寫成 `#N：<一句話說做到什麼程度>`。標題不用寫出來，GitHub 會自動展開，GitLab 要寫成 `#N+` 才會展開。本地 markdown 照〈引用 issue〉寫成連到檔案的連結
- **偏離**：模板沒有這一節，加在 Summary 之後。彙總每張 ticket 的 resolution comment 裡跟 spec 不一致的地方，只換做法的與人裁決過的功能變更分開列，一條一行：偏離了什麼、指向記錄它的地方（plan 的執行紀錄、ADR）、對照閱讀的 manual 章節。每張 ticket 的裁決也列進來，一條一行，照 [pausing.md](pausing.md)〈不暫停的裁決〉的三段，有 ADR 記錄的連到那份 ADR。spec 層自己的裁決從 `## spec 層 review 的紀錄` 那則 comment 取 (只有一張 ticket 時從 resolution comment)，只取 `Ruling:` 的那幾條，不取每次比較的那一行，不然不採用的替代做法會出現兩次。沒有偏離與裁決就寫「無」
- **沒有修的 findings**：模板沒有這一節，標題是 `## 沒有修的 findings`，加在〈偏離〉之後。列 spec 層的誤報與沒修的其他 Minor，一條一行，指向 `## spec 層 review 的紀錄` 那則 comment (只有一張 ticket 時指向 resolution comment 裡 `Task final:` 開頭的行)，沒有就寫「無」。ticket 層的誤報與 Minor 留在各張 ticket 的 resolution comment，不重複列。PR 開了之後才修掉其中一條時，先在 PR 上留一則 comment 說明怎麼修 (tracker 是本地 markdown 時，照 `docs/agents/issue-tracker.md` 留在 PR 檔的 `## Comments`)，再把 body 裡那一條加上刪除線，後面寫「已修」並連到那則 comment。那一條不刪，也不改寫成別的內容，reviewer 才看得出它是開 PR 之後才修的
- **額外的項目**：PR 開了之後才追加、又不是修掉上一節某一條的內容 (例如人要求順便改的規則)，寫在 `## 額外的項目`，加在 `## 沒有修的 findings` 之後，一項一行，寫追加了什麼。Summary 與其他節保留開 PR 時的內容，追加的東西不混進去，reviewer 才分得出哪些是開 PR 之後才加的。沒有追加時不寫這一節
- **Evidence**：測試與 spec 層測試的結果
- **Closes**：`Closes #<spec issue>`，spec issue 不在同一個 repo、或 tracker 是本地 markdown 時照〈引用 issue〉

### 4. 關 spec issue

PR merge 的時候 agent 在場的話，照〈關 issue〉關掉 spec issue。不在場的由下一份 spec 的〈開工對帳〉補。

**收尾的完成判準**：code-review 與 Codex 的每條 finding 都有裁決，多張 ticket 時草稿已貼成 `## spec 層 review 的紀錄` 那則 comment，spec 層的測試綠，PR 已開，PR body 的 ticket 清單涵蓋 spec 底下每一張 ticket，也有 `## 沒有修的 findings` 一節。

結束這份 spec 的報告，照 [codex-review.md](codex-review.md)〈沒有 sandbox 時的通知〉，有那一句就說一次。

## 關 issue

照 `docs/agents/issue-tracker.md` 的方式關，不假設是哪一種 tracker。關完讀回 issue 的狀態，確認真的關了。

**`Closes #N` 只在 PR merge 進 default branch 時自動關 issue。** PR 的 base 是長期主線或 integration branch 時它不會觸發，所以這條 pipeline 上的 issue 一律明確關掉，`Closes #N` 留著讓 `mattpocock-skills:code-review` 的 Spec 軸回溯。

## 引用 issue

這條 pipeline 上寫的 `#N`、`Closes #N`、`Refs #N` (commit 訊息、PR body 與它的 ticket 清單、comment、plan 的 `**Ticket:**`)，issue 跟它在同一個 repo 時就這樣寫。不在同一個 repo 時，`#N` 連到的是所在 repo 的同號 issue，所以改用 tracker 的跨 repo 寫法，讓連結連得到。有短寫法就不寫完整網址：

- **GitHub**：`<owner>/<repo>#N`，同一個 owner 底下的 repo 也要寫 owner。關鍵字照樣有效，例如 `Closes <owner>/<repo>#N`
- **GitLab**：同一個 namespace 底下寫 `<project>#N`，其他 namespace 寫 `<namespace>/<project>#N`。關鍵字照樣有效
- **issue 在另一個平台或另一台主機**：只有完整網址連得到。關鍵字不會關掉那一邊的 issue，所以照〈關 issue〉明確關
- **本地 markdown**：issue 沒有 GitHub 或 GitLab 上的編號，同一個 repo 也不能寫成 `#N`，照 `docs/agents/issue-tracker.md` 的〈連結〉寫：檔案之間連結文字寫 `#N`、目標是檔案，commit 訊息寫檔案路徑。關鍵字不會關 issue，所以照〈關 issue〉明確關

`docs/agents/workflow.md` 有自己的引用寫法時照它。

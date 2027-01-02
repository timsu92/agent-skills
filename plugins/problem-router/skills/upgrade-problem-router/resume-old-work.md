# 接著做 0.5.0 以前開始的工作

舊流程把 spec 的全文寫在檔案裡，進度與裁決記在 plan 與 ledger 裡，現在的流程都不讀，所以先照這份轉換，再接著做。舊的 spec 檔、plan 與 ledger 只拿來讀，不改也不刪。PR 已經開好、只等使用者按 merge 的不用轉換，他要求修改時才轉換。

**repo 還沒升級時** (`docs/agents/workflow.md` 的版本記錄比 0.5.0 舊，或沒有版本記錄)：請使用者先打 `/problem-router:upgrade-problem-router`，跟第 1 步的問題一起問，升級完才做第 2 步。他說現在不升級，就跳過第 2 步，`docs/agents/` 裡照舊流程寫的句子也不照做，哪些算看 [migrations.md](migrations.md) 的 0.5.0 一節。這個決定在進度檔記成一列裁決，還沒開工、不建進度檔的留言在 spec issue，接手的 session 才知道。

一份 spec 一次轉換完。架構一節已經有分組的照它，一組一份進度檔。沒有的整份當成一組，還沒開工的 ticket 想分成好幾組時，才照 [spec-layer.md](../problem-router/spec-layer.md) 補上架構與分組。下面照順序做，一張 ticket 都還沒開工 (本機與遠端都沒有 integration branch 或 ticket 的 branch) 時只做第 3 步，沒有 spec 的小變更跳過第 3 步。spec 只有一張 ticket 或是小變更時沒有 integration branch，下面說的就是 ticket 的 branch：

1. **找出每一張 ticket 的 branch，再一次問完使用者**：關了的、沒貼種類標籤的也要找，plan 開頭的 `**Ticket:**` 與 `**Base:**` 寫著是哪張 ticket、從哪條 branch 分出來。只在遠端的從遠端那條建本機的，從長期主線開會少了做過的 commit。要問的是：
   - **有沒有別的 session 還在做**：有就等它做完手上的 task 並停下來，因為兩邊會改同一個 worktree
   - **關了而 branch 還沒 merge 的 ticket，是做完了還是不做了**：不做的在 ticket 留言寫明，程式留在原地，不併也不刪。做完的重新打開，下面都當成開工了的，因為別張只看它關了沒來決定能不能開工
   - **授權**：[spec-layer.md](../problem-router/spec-layer.md)〈授權〉的三項裡，spec issue 的留言還沒有的一起問
2. **把升級過的 `docs/agents/` 併進來**：worktree 裡的還是舊的，照它做會走回舊流程。升級的改動先進長期主線，再把長期主線併進 integration branch，接著把 integration branch 併進每一張開工了的 ticket 的 branch，暫停的 (〈待決問題〉有還沒打勾的) 等使用者回答了才併。integration branch 還沒有自己的 worktree 就先開一個，之後都在那裡 merge。有還沒 commit 的改動就先看懂、commit 好再併
3. **spec issue 的本文只有摘要時，把全文搬進去**：升級過的 `workflow.md` 還規定 spec 存成檔案的不搬。本文已經是全文的也不搬，因為之後的修改只在 issue 上，再搬一次會用舊檔蓋掉它。以 integration branch 上的 spec 檔為底，還沒有那條 branch 就用長期主線的，再看每一張開工了的 ticket 的 branch 有沒有改過它，因為舊流程把 spec 的修改 commit 在那裡。多出來的一起搬，兩條 branch 把同一段改得不一樣時問使用者。用它取代本文的摘要與連結，本文裡 spec 檔沒有的段落 (例如〈待決問題〉) 原樣接在後面，再留言寫這次搬了什麼。之後只改 issue
4. **照 [progress-file.md](../problem-router/progress-file.md) 建進度檔**：沿用原本的 integration branch，不改名，進度檔照它命名。依序記下面幾種。`worktree` 與裁決連 merge 了的 ticket 也記，單位、`paused` 與 `step` 只記開工了而還沒 merge 的，因為 merge 了的記了會再做一次：
   - **`convert`**：第一列，result 寫 `open: 照 upgrade-problem-router 的 resume-old-work.md 轉換完才接著做`，下面全部記完 (要開 owner 的，第一則指示也寫好) 再補一列 `closed`。只有 `open` 就是轉換到一半，從第 1 步對起，已經有的不重做，只補缺的
   - **`worktree`**：這一組還在的 worktree 各一列，之後才會自動收。不做的 ticket 的不記，因為記了會在 PR merge 之後被刪掉
   - **裁決**：ledger 的每一條 `Ruling:`、誤報與延後的 Minor 各一列，因為收尾的留言只從進度檔找
   - **單位**：plan 的每個 Task 一個，編號用 `#<ticket>.<Task 編號>`。那個 worktree 的 `.superpowers/sdd/` 底下有 plan 的 ledger (`progress.md`)，寫著 complete、`git log` 也找得到那些 commit 的記 `done`，其他記 `todo`。沒有 ledger 就對照 `git log` 與程式，看不出做完的記 `todo`。沒有 plan 的照 [ticket-layer.md](../problem-router/ticket-layer.md) 第 2 步列單位
   - **`paused`**：暫停的 ticket 各一列，result 跟它的 `step` 寫一樣的
   - **`step`**：每張 ticket 各一列，result 寫 `next: 第 1 步`，因為前提與 review 都還沒照現在的做法做過。走下來時已經有的 worktree 與 `done` 的單位不重做。暫停的寫 `next: 有回答之後先把 <integration branch> 併進來，再從第 1 步接`。每一張都已經 merge 回 integration branch 時只記一列 `next: 收尾第 1 步`，PR 已經開著的之後更新它，不另外開

轉換完回到 [SKILL.md](../problem-router/SKILL.md)〈Step 1：分岔〉接著做，分成好幾組的改照 [main-session.md](../problem-router/main-session.md) 當總機，因為從進度檔接的話主 session 會自己一組一組做。派實作者時給它 plan 的路徑當參考，寫明以 ticket、spec 與〈實作者的規則〉為準，plan 開頭叫它用哪支 skill 的那段不用照做。好幾組時，總機把 plan 的路徑與這句話寫進那一組的第一則指示，因為 owner 不讀這份檔案。

**完成判準**：搬了全文的從 tracker 讀回 spec issue，全文都在，本文原有的其他段落也還在。建了進度檔的，`convert` 已經 `closed`，開工了而還沒 merge 的 ticket 都有 `step`，plan 的每個 Task 也都有一列，`done` 的都對得到 commit。

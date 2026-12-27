# 接著做 0.5.0 以前開始的工作

`docs/agents/workflow.md` 的〈照舊流程做到一半的工作，接著做之前先轉換〉列著的，接手的 session 先照這份轉換，再照 `problem-router:problem-router` 接著做。沒轉換就做的話，做完的部分會重做，review 也只看得到 spec 的摘要。舊的 spec 檔、plan 與 ledger 只拿來讀，不改也不刪。

`.problem-router/progress/` 已經有它的進度檔時，先看每張開工了的 ticket 有沒有 `step` 那一列，因為第 5 步最後才寫它。都有就是轉換過了，第 6 步還沒做的話補完，再接著做。有缺的就是別的 session 轉換到一半，從第 1 步對起，已經有的不重做，進度檔只補缺的列。

照順序做。整份 spec 都還沒開工時只做第 1、3、6 步，小變更沒有 spec，跳過第 3、4 步。spec 只有一張 ticket 或是小變更時沒有 integration branch，下面說的就是 ticket 的 branch：

1. **確認沒有別的 session 還在做它**：問使用者。有就等它做完手上的 task 並停下來，因為兩邊會改同一個 worktree。[spec-layer.md](../problem-router/spec-layer.md)〈授權〉的三項裡，spec issue 的留言還沒有的一起問，因為轉換過來的不會經過那個時間點
2. **把升級過的 `docs/agents/` 併進來**：worktree 裡的還是舊的，照它做會走回舊流程。升級的改動先進長期主線，再把長期主線併進 integration branch，接著把 integration branch 併進每一張開工了的 ticket 的 branch。integration branch 還沒有自己的 worktree 就先開一個，之後都在那裡 merge。有還沒 commit 的改動就先看懂、commit 好再併
3. **把 spec 的全文搬進 spec issue 的本文**：spec 檔從 integration branch 讀，還沒有那條 branch 就從長期主線讀。用全文取代本文的摘要與連結，本文裡 spec 檔沒有的段落 (例如〈待決問題〉) 原樣接在後面，再留言寫這次搬了什麼。之後只改 issue
4. **整份 spec 當成一組**：沿用原本的 integration branch，不改名。還沒開工的 ticket 想分成好幾組平行做時，才照 [spec-layer.md](../problem-router/spec-layer.md) 補上架構與分組
5. **照 [progress-file.md](../problem-router/progress-file.md) 建這一組的進度檔**，依序記：
   - **`worktree`**：這一組還在的 worktree 各一列，之後才會自動收
   - **單位**：開工了的 ticket，plan 的每個 Task 一個，編號用 `#<ticket>.<Task 編號>`。那個 worktree 的 `.superpowers/sdd/` 底下有 plan 的 ledger (`progress.md`)，寫著 complete、`git log` 也找得到那些 commit 的記 `done`，其他記 `todo`。沒有 ledger 就對照 `git log` 與程式，看不出做完的記 `todo`。沒有 plan 的照 [ticket-layer.md](../problem-router/ticket-layer.md) 第 2 步列單位
   - **裁決與暫停**：ledger 的每一條 `Ruling:` 記成一列裁決，還沒回答的 `paused` 記成一列 `paused`，因為收尾的留言只從進度檔找
   - **`step`**：每張開工了的 ticket 一列，寫 `ticket-layer.md` 的第幾步做完與 `next:`。還有 `todo` 的是第 2 步做完、`next: 第 3 步`，都 `done` 的是第 3 步做完、`next: 第 4 步`，因為整張 ticket 還沒有照現在的做法審過。記之前先照 `ticket-layer.md` 第 1 步檢查前提，因為舊流程不一定查過，而從 `next:` 接著做不會回頭做那一步
6. **從 `workflow.md` 那一節拿掉它**，在 integration branch 上 commit，跟著這一組的 PR 進長期主線，再併進每一張開工了的 ticket 的 branch，不然那裡還寫著要先轉換。integration branch 還沒開的，開好的時候再做。再從進度檔的 `next:` 接著做，派實作者時給它 plan 的路徑當參考，寫明以 ticket、spec 與〈實作者的規則〉為準，plan 開頭叫它用哪支 skill 的那段不用照做

**完成判準**：從 tracker 讀回 spec issue，全文都在，本文原有的其他段落也還在。plan 的每個 Task 在進度檔都有一列，`done` 的都對得到 commit。worktree 裡 `workflow.md` 的版本記錄跟 plugin 現在的版本一樣。

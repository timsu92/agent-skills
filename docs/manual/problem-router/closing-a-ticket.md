# closing-a-ticket

## 什麼時候用

一張 ticket review 完、merge 回 integration branch 之後，關掉之前，[`problem-router`](problem-router.md) 在 ticket 層的最後一步叫它。ticket 的 branch 直接拿去開 PR 時 (小變更，或一組只有一張 ticket 又不用等別組)，merge 由你按，所以它在那之前就跑。做出來的東西和 spec 或 manual 寫的不一樣時，模型也會自己叫它，你也可以直接叫。

「manual 跟實作不一致」也是 [`linting-a-manual`](linting-a-manual.md) 的觸發條件，兩支的差別在範圍，這支只看一張 ticket 動到的地方，`linting-a-manual` 掃整份 manual。

## 會動到什麼

- 這張 ticket 上多一則交接留言，之後要知道這張做到哪裡、跟原本說的差在哪裡、有什麼沒修，看這一則就夠
- 同一份 spec 底下還開著的 ticket，照著做會做錯的，各多一則留言，包括別組的與沒被這張擋住的。架構的介面改了時，主 session 另外在每一張都留一則，見 [`problem-router`](problem-router.md#會動到什麼)。每一張的結論記在進度檔
- spec 寫的已經跟做出來的不同時，spec issue 的本文會更新並多一則留言。只有主 session 會改它，其他 owner 請主 session 改，而且不等它，關票時還沒改好的，交接留言會寫「spec 還沒改」與是哪一句，這一組開 PR 之前再確認改好了沒有
- manual、詞彙的修訂與新的 ADR 都 commit 在這張 ticket 的 branch，再 merge 回 integration branch 一次
- 對照 spec 時發現程式做錯了，會派 subagent 修好、review 過，再 merge 一次，所以收尾有時比平常久
- 它覺得 spec 該改而那件事要先問你 (例如用量怎麼花、資料會不會不見，spec 寫偏的除外)、要解決的問題會變，或不是小事而分不出是 spec 對還是程式對時，照 [`problem-router`](problem-router.md#會動到什麼) 的方式暫停這張 ticket 問人

關 ticket 與刪 worktree 不是它做的，由 `problem-router` 接著做。

## 需要什麼

- **`docs/agents/issue-tracker.md`**：列出 spec 底下的 ticket、留言，暫停時還要它的〈待決問題的操作〉一節
- **進度檔與 `.problem-router/reviews/`**：裁決、誤報與沒修的 Minor 從這裡抄進交接留言。交接之前把它們刪掉，這些理由就找不回來了
- **`mattpocock-skills`**：寫 ADR 時照 `mattpocock-skills:domain-modeling` 的格式
- **`doc-formats`**：對照 manual 時用 `doc-formats:reading-obsidian-markdown` 看長文件的目錄

## 維護注意

- 它讀的檔案與欄位由 `problem-router` 的其他檔案規定，改那邊時這支的〈先讀齊〉與第 4 步要一起改：進度檔的位置與裁決那種列在 `progress-file.md`，review 的檔名在 `ticket-layer.md` 第 5 步，〈不修〉一節、「要使用者決定」那幾個字與來源的寫法在 `findings.md`
- 交接留言是 `acceptance.md`〈PR〉的材料，少寫一項，PR 就少那一項。改了哪一項的名稱或固定的那幾個字時，讀它的地方要一起改：`acceptance.md` 認「要使用者決定」與〈使用者的決定〉，`spec-layer.md`〈收尾〉第 2 步認「spec 還沒改」
- 它用小標題指到 `spec-layer.md`〈只有主 session 改 spec issue，每次修改留一則留言〉，用第幾步指到 `ticket-layer.md` 的第 5 步第 4 小步、第 6 步與第 7 步。`validate.py` 只檢查檔案在不在，所以改標題或步驟時要自己找
- 介面改了要通知每一張 ticket 的規則只寫在 `spec-layer.md` 那一節，由主 session 留言。這支的第 3 步遇到已經講清楚的留言就不重複，但是不等主 session，因為它沒空時整張會停住，所以 owner 先留時同一件事會有兩則。那一節改成由別人通知時，第 3 步要一起改
- 讀這張的改動靠 merge commit 的第一個 parent，所以 `ticket-layer.md` 第 6 步的 `--no-ff` 拿掉時，那個指令會失敗或看到別的範圍
- 找 Codex 沒用 sandbox 的說明，靠的是 `codex-review.py` 的 `SANDBOX_NOTE` 開頭那幾個字
- `mattpocock-skills:domain-modeling` 改了寫 ADR 的三個條件時，第 2 步抄的那一句要跟著改

**驗證**：派一個沒看過改動的 subagent，在用完就丟的 repo 裡收一張 ticket，底下擺三張還開著的：被它擋住而前提被改掉、沒被擋住但也受影響、不受影響。看它是不是三張都有結論、留言寫得出該改成怎麼做。repo 的擺法見[測試 skill 的行為](../testing-skills.md#準備測試用的%20repo)。

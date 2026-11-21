# closing-a-plan

## 觸發條件

一份 plan 的最終 review 乾淨之後、`superpowers:finishing-a-development-branch` 之前。spec 只有一張 ticket 時，排在 `mattpocock-skills:code-review` 的 findings 處理完之後。執行結果和 spec 或 manual 寫的不一樣時，也可以單獨叫它。

## 做什麼

review 問的是「程式碼有沒有做到說好的事」，這支問的是相反方向，也就是說好的事需不需要改。它先讀這份 plan、它的 spec 和 ticket、被這張 ticket 擋住的 ticket、同時進行中的 ticket、還沒執行的 plan、`superpowers:subagent-driven-development` 執行時留下的 ledger (逐 task 的進度與裁決紀錄)，以及這條分支的 diff。接著做五項判斷，每一項都要指出證據：

1. **回填**：ledger 裡的裁決與暫緩的 findings 寫回 plan 或 spec。裁決的三段格式見 [`problem-router`](problem-router.md#暫停那張%20ticket)，三段都要讀。ledger 不進版控，這是留下紀錄的唯一機會
2. **上游漂移**：實作有沒有推翻 spec 或 manual 的敘述。只換了做法就自己裁決並照實作改 manual，功能或意思變了就暫停這張 ticket 問人，理由見 [ADR 0001](../../adr/0001-pause-the-ticket-not-the-session.md)，做法見 [`problem-router`](problem-router.md#暫停那張%20ticket)。人回覆之前不往下收尾
3. **下游失效**：還沒做的 ticket 與 plan 的前提有沒有被推翻。被推翻的 ticket 留 comment，還沒執行的 plan 則在它的 header 標一行
4. **ADR 收成**：難以逆轉、不解釋會被誤讀、有真實取捨，三項全中的決定才寫成 ADR
5. **回寫 tracker**：在 ticket 留 resolution comment，裡面每條裁決一條一行，review 的 findings 分類之後，誤報也各列一行，寫 finding 與為什麼不成立。建議不修已經是一條裁決，那一行帶著觸發條件、可能性、修正成本，所以不另列。沒修的其他 Minor 也各列一行，因為 ledger 之後就刪了，它們沒有別的去處。合成的 review (只有一張 ticket 時才有) 來的誤報與 Minor 保留 `Task final:` 前綴，spec 層的 PR 靠它找出哪些是 spec 層的。刪 workspace 之前也檢查 Codex 的輸出檔，有不用 sandbox 的說明就加一句「Codex 在這台機器上沒有 sandbox」，回報不提。分類見 [`problem-router`](problem-router.md#findings%20先確認再分類)。這些都寫好之後關掉 ticket。spec 只有一張 ticket 時，這張就是 spec issue，所以只留 comment，等 PR merge 才關

所有產出都 commit 進同一條分支，reviewer 在同一個 PR 就看得到這次實作改了哪些設計。

## 依賴

- **`superpowers:subagent-driven-development` 的 ledger**：第 1 項的材料
- **plan header 的 `**Spec:**`、`**Ticket:**`、`**Base:**`**：用來找 spec、ticket 和 diff 的起點。`**Spec:**` 是 `superpowers:writing-plans` 原本就有的，後兩個是 [`problem-router`](problem-router.md) 要它多寫的
- **`docs/agents/issue-tracker.md`**：查 ticket 之間的 blocking 關係、留 comment、關 ticket

## 升級注意

- `superpowers:subagent-driven-development` 改了 ledger 的位置或 `Ruling:` 的格式時，第 1 項會找不到東西。problem-router 把它擴充成做法、考慮過的其他做法與不選的理由、後續要注意的事三段，所以 SDD 的格式一變，就要回頭看這個擴充還接不接得上
- `superpowers:writing-plans` 改了 header 的格式時，三個欄位可能不再被寫進 plan

## 與其他 skill、plugin 的關係

- 由 [`problem-router`](problem-router.md) 排在 ticket 層的尾端
- 和 [`linting-a-manual`](linting-a-manual.md) 不重疊，因為這支只看這次 plan 動到的範圍，而 `linting-a-manual` 定期掃整份 manual

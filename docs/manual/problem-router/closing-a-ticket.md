# closing-a-ticket

## 什麼時候用

一份 plan 的最終 review 乾淨之後、`superpowers:finishing-a-development-branch` 之前，[`problem-router`](problem-router.md) 會在 ticket 層的尾端叫它。spec 只有一張 ticket 時，排在合成的 review 的 findings 處理完之後。執行結果和 spec 或 manual 寫的不一樣時，模型也會自己叫它，你也可以直接叫。

「manual 跟實作不一致」也是 [`linting-a-manual`](linting-a-manual.md) 的觸發條件，兩支的差別在範圍，這支只看這份 plan 動到的地方，`linting-a-manual` 掃整份 manual。

## 會動到什麼

- spec、manual 的修訂、新的 ADR，以及 plan 的回填，都 commit 進目前這條分支
- 前提被推翻的 ticket (被這張擋住的，或同時進行中的) 多一則 comment
- 前提被推翻、還沒執行的 plan，header 多一行標記
- spec issue 上多一則 comment，說明只換了做法的地方，或驗收條件的改變
- 實作改了 spec 的功能或意思時，照 [`problem-router`](problem-router.md#會動到什麼) 的方式暫停這張 ticket 問人
- ticket 上多一則 resolution comment，Codex 在這台機器上沒用 sandbox 時也寫在這裡
- 關掉 ticket，但 spec 只有一張 ticket 時這張就是 spec issue，等 PR merge 才關
- 刪掉 plan 的 workspace，連同 `superpowers:subagent-driven-development` 的 ledger (它逐 task 記下進度與裁決的檔案)

## 需要什麼

下面三項都缺不得：

- **ledger**：`superpowers:subagent-driven-development` 留在 workspace 裡，不進版控
- **plan header 的 `**Spec:**`、`**Ticket:**`、`**Base:**`**：`**Spec:**` 是 `superpowers:writing-plans` 原本就有的，後兩個是 `problem-router` 的 `ticket-layer.md` 要它多寫的
- **`docs/agents/issue-tracker.md`**：查 blocking 關係、留 comment、關 ticket，暫停時還要它的〈待決問題的操作〉一節

## 維護注意

- `superpowers:subagent-driven-development` 改了 ledger 的位置或 `Ruling:` 的格式時，`closing-a-ticket` 的 `SKILL.md`〈五項判斷〉的〈1. 回填〉會找不到東西。problem-router 在 `pausing.md`〈不暫停的裁決〉把 `Ruling:` 擴充成三段，所以 `superpowers:subagent-driven-development` 的格式一變，要看這個擴充還接不接得上
- `superpowers:writing-plans` 改了 header 的格式時，三個欄位可能不再被寫進 plan
- `SKILL.md`〈五項判斷〉的〈2. 上游漂移〉逐段掃 spec 的 Implementation Decisions 與 Testing Decisions，是 `mattpocock-skills:to-spec` 範本的小標題。〈3. 下游失效〉讀 ticket 的 What to build 與 acceptance criteria，是 `mattpocock-skills:to-tickets` 範本的，以及 plan 的 `Interfaces: Consumes` 與 Global Constraints，是 `superpowers:writing-plans` 範本的。上游改了這些名稱，這兩節就對不到
- `SKILL.md`〈五項判斷〉的〈5. 回寫 tracker〉收的 ledger 行是 `problem-router` 的 `findings.md` 定的形狀 (`誤報：`、`minor (deferred)`、`minor (unfixed)`、`Task final:`)，而 `spec-layer.md`〈收尾〉的 PR 靠 `Task final:` 前綴找出 spec 層的項目，改其中一處時三處一起改
- 〈5. 回寫 tracker〉找 Codex 沒用 sandbox 的說明，靠的是 `codex-review.md` 定的輸出檔名 (workspace 的 `codex-*.txt` 與 `compare-*.txt`) 與那一行的開頭，見 [`problem-router` 的維護注意](problem-router.md#維護注意)

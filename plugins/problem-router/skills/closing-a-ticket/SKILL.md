---
name: closing-a-ticket
description: Checks whether a finished plan's execution invalidated anything upstream of it, harvests the decisions worth recording, and writes the outcome back to the plan's ticket before closing it. Use after a plan's final review is clean and before finishing-a-development-branch; also when execution diverged from what the spec or manual describes.
---

# Closing a Ticket

Review 問的是「程式碼有沒有做到說好的事」。這支問相反方向：**說好的事需不需要改。**

執行過程中的每個決定都可能讓上游變成假的：spec 的某段敘述、manual 的某個小節、下游 ticket 的前提。那些東西幾週後才會被讀到，那時沒人記得這次發生過什麼。

跑在 `superpowers:subagent-driven-development` 的最終 review 乾淨之後、刪掉 plan 的 workspace 之前、`superpowers:finishing-a-development-branch` 之前。spec 只有一張 ticket 時，跑在 `mattpocock-skills:code-review` 的 findings 處理完之後。

## 讀什麼

- 剛完成的 plan，含 header 的 `**Spec:**`、`**Ticket:**`、`**Base:**`
- 那份 spec 檔
- `**Ticket:**` 那張 ticket，連同 comments
- **被這張 ticket 擋住、還開著的 ticket**：照 `docs/agents/issue-tracker.md` 查 blocking 關係
- **同時進行中的 ticket**：並行時，同一份 spec 底下別的 controller 正在做的票
- 同一份 spec 底下已經寫好、還沒執行的 plan（用 `**Spec:**` 欄位找）。ticket 迴圈裡 plan 是輪到時才寫，所以通常一份也沒有
- `superpowers:subagent-driven-development` 的 ledger
- `git diff <merge-base>...HEAD`，merge-base 取 `**Base:**`

`docs/agents/workflow.md` 有這個 repo 的檔名慣例與既有文件政策。

## 五項判斷

五項都要做完，每一項都要指名證據：檔案與行號、ledger 的哪一條、spec 的哪一句。

### 1. 回填

ledger 裡 parked 的 findings 與每一條裁決 (格式見 [pausing.md](../problem-router/pausing.md)〈不暫停的裁決〉，三段都讀)，哪些該寫回 plan 或 spec。plan 的敘述與最後真的做出來的東西不一致時，以做出來的為準，改 plan，寫在 plan 最後的執行紀錄一節。

ledger 不進版控，workspace 一刪就沒了，所以這一步是裁決留下紀錄的唯一機會。

**做完的判準**：ledger 的每一條 parked 與裁決都有歸屬，寫回去了，或明確判定不需要。

### 2. 上游漂移

執行中的決定有沒有推翻 spec 或 manual 的敘述。

逐段掃 spec 的 Implementation Decisions 與 Testing Decisions，以及這次動到的 manual 小節，對照實際做出來的東西。每一處不一致先分類，分類決定誰來裁決：

- **只換了做法**：功能與意思都跟 spec 寫的一樣，只是達成的方式不同。自己裁決，照 [pausing.md](../problem-router/pausing.md)〈不暫停的裁決〉的格式寫一條 `Ruling`，manual 照實作改，在 spec issue 留 comment，然後繼續
- **功能或意思變了**：做出來的東西能做的事、或它代表的意思跟 spec 不同，或者偏離了規範、標準這類 domain knowledge。**暫停這張 ticket 問人**：照 [pausing.md](../problem-router/pausing.md) 寫問題 comment，把「spec 這樣寫、實作那樣做」並列出來，說明哪一邊比較對以及為什麼。改 spec 還是改實作是人的決定，人回覆之前不做第 3 到 5 項、不關 ticket、不進 `superpowers:finishing-a-development-branch`

拿不準屬於哪一類時，當成第二類。

兩類的結論都帶進第 3 項，檢查它有沒有推翻下游的前提。

**做完的判準**：spec 的每一段 Implementation Decisions 與 Testing Decisions 都對照過，每一處不一致都有分類，第一類有 ruling，第二類有人的回覆。

### 3. 下游失效

有沒有讓**還沒做的工作**的前提不成立。

這一項最容易被跳過，也最值錢。介面改了、資料流換了、某個假設被實測推翻，這些會讓幾週後才開工的 ticket 一開跑就撞牆。

- **被擋住的 ticket**：讀它的 What to build 與 acceptance criteria。前提被推翻時，在那張 ticket 留 comment，寫明是什麼被推翻了、在哪一個 commit，內文不動
- **同時進行中的 ticket**：它們不被這張擋，但可能依賴同一段介面或 manual。前提被推翻時一樣留 comment，那張的 controller 收尾前會讀到
- **還沒執行的 plan**：讀它的 `Interfaces: Consumes` 與 Global Constraints。前提被推翻時，在那份 plan 的 header 標一行，寫法同上

**做完的判準**：每一張被擋住的 open ticket、每一張同時進行中的 ticket、每一份未執行的 plan 都被讀過並給出結論。

### 4. ADR 收成

這次有沒有產生夠格的決策：**難以逆轉 × 不解釋會被誤讀 × 有真實取捨**。三項全中才開 ADR，缺一項就跳過。

夠格的形狀：架構選擇、跨元件的整合方式、帶鎖定效果的技術選擇、邊界與範圍的決定、刻意偏離顯而易見的做法、程式碼裡看不見的限制、以及非顯而易見的否決理由。

實測推翻了什麼而且難以逆轉時，ADR 指回那份 spike 當證據。

**做完的判準**：這次的每個非顯而易見的決定都對照過三判準。

### 5. 回寫 tracker

前四項的產出 commit 之後再做這一項，comment 裡的 commit 才指得到。

- **resolution comment**：留在 `**Ticket:**` 那張 ticket。寫這張做到什麼程度、commit 範圍，以及第 2 項的每一處不一致，一條一行，標明是只換做法還是人裁決過的功能變更，指向第 1 項寫進 plan 的那一段與相關的 ADR、manual 章節。這張的每一條裁決也一條一行，照〈不暫停的裁決〉的格式，有 ADR 記錄的連到那份 ADR。review 的 findings 分類之後 (見 [findings.md](../problem-router/findings.md)〈分類與處理〉)，誤報也各列一行，寫 finding 與為什麼不成立。不修建議已經是一條 `Ruling:`，它那一行帶著觸發條件、可能性、修正成本三項，所以不另列。沒修的其他 Minor 也各列一行，因為 workspace 刪掉之後它們沒有別的去處。只有一張 ticket 時，合成的 review 來的誤報與 Minor 照 ledger 的樣子保留 `Task final:` 前綴，因為 spec 層的 PR 靠它找出哪些是 spec 層的。spec 層的 PR 從這裡彙總〈偏離〉
- **Codex 沒有 sandbox**：刪 workspace 之前，檢查 workspace 的 `codex-*.txt` 與 `compare-*.txt` 有沒有不用 sandbox 的說明，有就在 resolution comment 加一句，〈回報〉不提，做法照 [codex-review.md](../problem-router/codex-review.md)〈沒有 sandbox 時的通知〉
- **spec 的驗收改變時**：spec 是凍結的，在 spec issue 留 comment 說明
- **關 ticket**：照 `docs/agents/issue-tracker.md` 的方式關，關完讀回狀態確認。`Closes #N` 只在 merge 進 default branch 時觸發，所以這裡要明確關。spec 只有一張 ticket 時，這張就是 spec issue，留 comment 但先不關，等 PR merge

**做完的判準**：ticket 有 resolution comment，而且讀回來是關閉的（只有一張 ticket 時是開著的）。

## 產出落在同一條 branch

spec 修訂、manual 修訂、新 ADR、plan 的回填與標記，全部 commit 進當前這條 branch。這樣 reviewer 在同一個 PR 裡看得到「這次實作改變了什麼設計」。

## 回報

五項各一段，最前面放需要人裁決的事。沒有需要裁決的事就說沒有，然後刪掉 plan 的 workspace，接 `superpowers:finishing-a-development-branch`。有待決問題還開著時，照 [pausing.md](../problem-router/pausing.md) 暫停這張 ticket，workspace 留著，回到 spec 層查 frontier。

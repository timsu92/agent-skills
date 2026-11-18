# problem-router

## 觸發條件

開始一個功能、一次調查或修一個 bug 時，釐清完要決定工作規模時，要在 wayfinder、grill-with-docs、to-spec、to-tickets、implement、writing-plans、subagent-driven-development 之間挑一支時，以及寫 spec、plan 的測試步驟、分支的收尾順序或 spec 的 PR 之前。

## 做什麼

它先讀 repo 的 `docs/agents/workflow.md`，那份檔案記著這個 repo 的測試指令、主線分支這類事實，而且規則覆寫這支 skill。那份檔案記的 problem-router 版本比現在舊或沒有記錄時，它會提醒使用者跑 [`upgrade-problem-router`](upgrade-problem-router.md)。接著依序做三件事：

- **分岔**：壞了、報錯、變慢的送去除錯流程 (`debugging.md`)，manual 長大了送去 [`linting-a-manual`](linting-a-manual.md)，霧很大、看不到終點的送去 `mattpocock-skills:wayfinder`，其他的送去 `mattpocock-skills:grill-with-docs`
- **定尺寸**：釐清結束時從五種尺寸挑一種，從「一兩處，當場講得清」到「好幾份 spec」。尺寸決定要不要寫 spec、要不要拆 ticket，「小變更」則是一張 issue、一個 worktree、一個 PR
- **走三層**：走到哪一層就讀哪一層的檔案，`clarify.md`、`spec-layer.md`、`ticket-layer.md` 各自寫了那一層要用哪支上游 skill，以及哪些預設要覆寫

開 issue 時貼種類標籤，跟說明接下來輪到誰的 triage 標籤同時貼上。spec 貼 `spec`，ticket 與小變更貼 `ticket`，spec 只有一張 ticket、兩層疊成一層時兩個都貼，wayfinder 的 map 與子票都不額外貼。

做的過程中遇到要人決定的事時，暫停的是那張 ticket，而不是整個 session，理由見 [ADR 0001](../../adr/0001-pause-the-ticket-not-the-session.md)。要人決定的事有兩類，一類是 `superpowers:subagent-driven-development` (下面簡稱 SDD) 自己會停下來問人的四種情況，另一類是 controller (負責派工與裁決的那個 session) 判斷過、真的得由人決定的事，例如事實之間互相衝突而沒有明顯該以誰為準，或會改變 spec 承諾的功能。其餘的事 controller 自己裁決，記成 `Ruling: <做法> — <考慮過的其他做法與不選的理由> — <後續要注意的事>`。暫停時依序發生四件事：

1. 問題寫成 issue tracker 上的一則 comment
2. ticket 本文的〈待決問題〉節加一行 checklist，連到那則 comment
3. harness 有推播工具時發推播通知，讓人不在電腦前也知道有事要決定
4. session 繼續做不受影響的 ticket，直到沒有任何工作可做，才一次列出所有還沒回答的問題並停下來

暫停的 ticket 靠〈待決問題〉裡還沒打勾的那一行辨認，所以壓縮之後或換一個 session，只讀 tracker 就知道哪張暫停了。人在對話裡貼上 comment 連結回答，有了結論才把答案與理由寫進那則 comment，並把那一行打勾。這套規則寫在 `pausing.md`，ticket 層、spec 層與 `closing-a-plan` 遇到要人決定的事時都指向它。

review 回來的 findings 也不原樣交給修正者。review 點有三個，分別是 SDD 的 task review、ticket 層的最終 review 與 spec 層的 `mattpocock-skills:code-review`，它們回來的 findings 先由 controller 讀過 finding 指的程式碼，確認之後歸進九類的其中一類。reviewer 多了，誤報、重複與這次改動以前就有的問題也跟著多，所以不經確認就修，會讓修正者去修一個不存在或不該在這裡修的問題。規則寫在 `findings.md`，ticket 層與 spec 層都指向它，而它加在 SDD 的處理之上，沒有取代它。

下面用到 SDD 的幾個詞。**fix dispatch** 是派一個修正者去修一份 findings 清單。**fix loop** 是 task review 回報 Critical 或 Important 時，「修、再 review 一次」的迴圈，最多五輪。**re-review** 是修完之後只看修正內容的那次縮小範圍的 review。`code-review` 會派兩個 sub-agent，**Standards** 看程式碼合不合 repo 的寫法標準，**Spec** 看有沒有照 spec 做。「該層最後一次 fix dispatch」在 ticket 層是 SDD 最終 review 之後的那一次 fix wave，在 spec 層是 code-review 之後的那一次 fix dispatch。九類各有一種處理：

- **重複**：兩個以上 reviewer 指到同一個問題時合併成一條，註明哪些 reviewer 都提了，所以只修一次
- **誤報**：讀過程式碼確認不成立就不修，ledger (SDD 逐 task 的進度與裁決紀錄) 記 `Task <N>: 誤報：<finding> — <為什麼不成立>`，回報時列出來
- **確認不了**：光讀程式碼判斷不了時，交給修正者先寫一條會紅的測試。紅了就照真的修，重現不了就回到 controller，由它判成誤報或交人
- **既有問題**：真的，但不是這次改動造成，照 repo 的 `docs/agents/issue-tracker.md` 另開 issue，並貼 `docs/agents/triage-labels.md` 裡 `needs-triage` 角色的 label。會讓這次改動本身出錯的除外，那種直接修
- **直接修**：真的、這次造成、沒有要人決定的部分，交給那個 review 點原本的修正者
- **外觀 Minor**：改名、改檔名、修措辭，放進該層最後一次 fix dispatch。task review 回報的外觀 Minor 先記進 ledger 並標 `外觀`，標了的一律由那一次來領。名稱出現在這次 branch 新增的 spec、manual、ADR 時一起改，已經凍結的文件不動
- **其他 Minor**：照 SDD 記進 ledger 延後，最終 review 挑出要在 merge 前修的進最後那次 fix dispatch。沒挑出的與最終 review 新報的，列進給使用者的回報與 ticket 的 resolution comment，不會隨 ledger 消失
- **很難發生又很難修**：不暫停也不先修，把不修的建議寫成 `Ruling:`，帶進 ticket 的 resolution comment 與給使用者的回報，由使用者決定要不要付修正的代價
- **要人決定**：符合上面暫停的判準時，暫停那張 ticket

很難發生又很難修的判斷靠回報欄位。controller 派 task reviewer、ticket 層的最終 reviewer 與 `code-review` 的 Standards、Spec 兩個 sub-agent 時，會在 prompt 後面要它們為每條 Critical 與 Important finding 附上三項，每一項都要寫出理由，不能只寫等級：

- **觸發條件**：什麼輸入、環境或操作順序會讓它發生
- **可能性**：高/中/低，加上為什麼是這個等級
- **修正成本**：小/中/大，加上要改什麼

分類只在 review 點的報告回來、進 fix loop 之前做一次。進了 fix loop 之後，re-review 的結果照 SDD 原本的規則，不重新分類，唯一的例外是修正者重現不了的〈確認不了〉，它回到 controller 重新判斷。

SDD 規定 task 有未處理的 Critical 或 Important 就不進下一個 task。被分類成誤報、既有問題或很難發生又很難修的算處理過，要人決定的則等人回答之後才算。task 完成時 ledger 的那一行寫明這幾類共有幾條。

`mattpocock-skills` 的 wayfinder、grill-with-docs、to-spec、to-tickets、implement 只有人能觸發，所以分流落在它們時，這支 skill 會說出要打哪一支的全名，然後等人執行。

它也定了 manual 的寫法原則，也就是由上往下的說明書，而且從第一段起就照 `linting-a-manual` 的單頁規則 (`page-rules.md`) 與可讀性規則 (`readability.md`) 寫。ticket 層寫 manual 的 task 與釐清層每張票收尾時寫 manual，都照這兩份寫，寫完跑一次 `check-links.py`，plan 裡只寫「照 `docs/agents/manual.md` 與這兩份規則寫」，不把規則抄進去。元件頁預設用 Introduction、Problem、Related work、Method 四段，而 repo 的 `docs/agents/manual.md` 可以換掉這個骨架，例如這個 repo 就改用 plugin 頁與 skill 頁各自的骨架。

## 依賴

缺了就走不下去的有三類：

- **`superpowers`**：`writing-plans`、`subagent-driven-development`、`finishing-a-development-branch`、`systematic-debugging`、`test-driven-development`。另外借用 `brainstorming` 目錄裡的 `visual-companion.md` 這一份檔案，brainstorming 本身不進流程
- **`mattpocock-skills`**：釐清層、spec 層用到的 wayfinder、grill-with-docs、to-spec、to-tickets、implement，以及 `code-review`、`diagnosing-bugs`、`tdd` 等
- **repo 的設定檔**：`docs/agents/workflow.md`、`issue-tracker.md`、`triage-labels.md`、`domain.md`、`manual.md`。缺了會叫人去跑 [`setup-problem-router`](setup-problem-router.md)

## 升級注意

這支 skill 的價值在於覆寫上游的預設，所以上游一改就可能需要跟著改。依賴的升級 PR 裡，下面這幾種變動要特別看：

- 被點名的 skill 改名或被移除。每週檢查的 PR 會標出「新版沒有這個 skill」
- `superpowers:writing-plans` 的 plan header 變了，因為 `ticket-layer.md` 會在原本的 `**Spec:**` 後面加錨點，另外多寫 `**Ticket:**`、`**Base:**`，`closing-a-plan` 也靠這三個欄位找東西
- `superpowers:writing-plans` 對測試步驟的要求變了，因為 `ticket-layer.md` 把測試步驟從測試程式碼改成測試規格
- `mattpocock-skills` 的 skill 改成模型也能觸發，或反過來，因為分流時要不要等人打指令取決於這點
- `superpowers:brainstorming` 搬動或改名了 `visual-companion.md`
- `superpowers:subagent-driven-development` 的 `references/fix-loop.md` 或 `references/cannot-verify.md` 改了，或 `mattpocock-skills:code-review` 的 Standards、Spec sub-agent 換了做法，因為 `findings.md` 的分類加在這幾處之上，而且 reviewer 回報欄位的那一段要貼進它們的 prompt
- `superpowers:subagent-driven-development` 改了「只有四種情況會停」的說法，或搬動了它的位置。SDD 在三處重申這件事，分別是 `SKILL.md` 〈Rulings, not stalls〉、`references/fix-loop.md` 〈The breaker〉與 `references/final-review.md`，而 `pausing.md` 逐處覆寫它們，所以措辭或位置一變，就要回頭檢查 `pausing.md` 的覆寫還對不對得上

它直接連到 `linting-a-manual` 目錄裡的 `page-rules.md` 與 `readability.md`，所以這兩支必須放在同一個 plugin，搬家時要一起搬。

## 與其他 skill、plugin 的關係

- [`closing-a-plan`](closing-a-plan.md) 和 [`linting-a-manual`](linting-a-manual.md) 是它在特定階段叫的，前者排在 ticket 層 plan 做完之後，後者是分岔的其中一條路
- [`setup-problem-router`](setup-problem-router.md) 準備它需要的設定檔與標籤，它發現缺東西時會叫人去跑
- [`upgrade-problem-router`](upgrade-problem-router.md) 在 problem-router 更新之後，把照舊版設定的 `docs/agents/` 更新到新版，它發現 repo 記的版本比較舊時會提醒人去跑

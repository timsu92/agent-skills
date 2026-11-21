# problem-router

## 觸發條件

開始一個功能、一次調查或修一個 bug 時，釐清完要決定工作規模時，要在 wayfinder、grill-with-docs、to-spec、to-tickets、implement、writing-plans、subagent-driven-development 之間挑一支時，以及寫 spec、plan 的測試步驟、分支的收尾順序或 spec 的 PR 之前。

## 做什麼

這支 skill 只講流程，repo 專屬的事實寫在各 repo 的 `docs/agents/`。流程照下面的順序走，第 1 到第 4 步各有一節，第 5 步依尺寸分成四節：

1. **讀 repo 的事實**：先讀 `docs/agents/` 的設定檔，缺了或舊了就提醒使用者
2. **分岔**：依這件事的形狀，送去除錯、manual 健檢、`mattpocock-skills:wayfinder` 或 `mattpocock-skills:grill-with-docs`
3. **釐清層**：弄清楚要解決什麼，結束時人核准了描述
4. **定尺寸**：依釐清的結果從五種尺寸挑一種
5. **依尺寸走**：一兩處的直接做，小變更走一張 issue、一個 PR，有 spec 的走 spec 層與 ticket 層，只有一張 ticket 時兩層疊成一層

好幾個階段都會用到的規則，例如暫停、findings 的分類與 Codex review (讓 OpenAI 的命令列工具 Codex 當第二個 reviewer)，集中在最後的〈各階段共用的規則〉，各階段只說在哪裡用到。

### 讀 repo 的事實

它先讀 repo 的 `docs/agents/workflow.md`，那份檔案記著這個 repo 的測試指令、長期主線 (repo 自己長期存在的分支，不一定是 default branch)、要遮蔽的機敏欄位、檔名慣例與既有文件政策，而且規則覆寫這支 skill。同一個資料夾裡還有 `mattpocock-skills:setup-matt-pocock-skills` 產生的三份，也就是 `issue-tracker.md` (issue 怎麼開、怎麼關)、`triage-labels.md` 與 `domain.md` (`GLOSSARY.md` 與 ADR 在哪)，以及 [`setup-problem-router`](setup-problem-router.md) 寫的 `manual.md` (manual 怎麼寫)。讀完之後有兩種情況要提醒使用者：

- **缺東西**：這幾份缺了任何一份，或 tracker 上還沒有 triage、`wayfinder:*` 與種類標籤時，請使用者跑 [`setup-problem-router`](setup-problem-router.md)
- **版本舊**：`workflow.md` 記的 problem-router 版本比現在舊或沒有記錄時，提醒使用者跑 [`upgrade-problem-router`](upgrade-problem-router.md)，然後照常繼續

### 分岔

依這件事的形狀，從四條路裡挑一條：

- **壞了、報錯、變慢**：照 `debugging.md`，按階段從兩支 skill 各取一半。`mattpocock-skills:diagnosing-bugs` 負責先建一個能對這個 bug 變紅、跑得快、結果固定的指令，以及之後的假設、插樁與回歸測試，`superpowers:systematic-debugging` 負責找到根因之前不動手，多元件系統在每個元件的邊界插樁，先找出哪一層斷了。展示指令輸出之前，照 `workflow.md` 遮蔽機敏欄位
- **manual 長大了一截，或某頁看起來過期了**：送去 [`linting-a-manual`](linting-a-manual.md)
- **霧很大**：要好幾份 spec，或還看不到終點，送去 `mattpocock-skills:wayfinder`
- **其他**：送去 `mattpocock-skills:grill-with-docs`

`mattpocock-skills` 的 wayfinder、grill-with-docs、to-spec、to-tickets、implement 只有人能觸發，所以分流落在它們時，這支 skill 說出要打哪一支的全名，然後等人執行。寫全名是因為好幾個 plugin 都有同名的 skill，短名會叫錯。

### 釐清層

釐清層弄清楚要解決什麼，一件事走一次，規則寫在 `clarify.md`。依進來的路與遇到的情況，用到下面幾支：

- **`mattpocock-skills:grill-with-docs`**：它呼叫 `mattpocock-skills:grilling` 與 `mattpocock-skills:domain-modeling`。前者一輪問完目前能問的所有問題，每題附建議答案，後者當場更新 `GLOSSARY.md`，決策難以逆轉、不解釋會被誤讀、有真實取捨三項都符合時提 ADR。問題問完、人確認雙方有共識，就是人核准了描述，接著定尺寸
- **紙上推不出來的事實**：系統實際的行為、效能或相容性做 spike，設計感覺對不對用 `mattpocock-skills:prototype` 做丟棄式的原型。只有依賴結果的問題等它，其他問題照問。某一題用看的比用讀的好懂時，借 `superpowers:brainstorming` 目錄裡的 `visual-companion.md` 開瀏覽器展示，brainstorming 本身不進流程
- **`mattpocock-skills:wayfinder`**：照原文執行，另外在畫 map 時一併立 manual 的骨架，每張票收尾時把答案寫進 manual，夠格的決策開 ADR。決策分住三處，ticket 放問題與證據，ADR 放決策與理由，manual 放由上往下的敘事。ADR 被取代時新舊兩端都標，map 清空之後每份 spec 各自進 spec 層
- **`mattpocock-skills:research`**：追一手來源的調查，結論寫進 manual，spike 只放實測的結果

### 定尺寸

釐清結束時，從五種尺寸挑一種，用白話講出來，人可以推翻。做到一半發現變大了，就停下來說出來，往上換一級。尺寸決定描述住在哪，以及接下來走哪一節：

| 尺寸 | 描述住在哪 | 接下來 |
|---|---|---|
| 一兩處，當場講得清 | 請求本身 | 直接做 |
| 小變更 | 對話 | 〈小變更〉 |
| 一份 spec、一張 ticket | spec 檔 | 〈一張 ticket 時兩層疊成一層〉 |
| 一份 spec、多張 ticket | spec 檔與 tickets | 〈spec 層〉加〈ticket 層〉 |
| 好幾份 spec | wayfinder 的 map | 每份 spec 各自照上面兩列 |

### 小變更

小變更不寫 spec，描述住在對話裡，做法是一張 issue、一個 worktree、一個 PR，依序五步：

1. 照 `issue-tracker.md` 開一張 issue，寫下對話裡核准的描述，貼 `ticket` (見〈種類標籤〉)。之後的 code-review 靠這張 issue 比對有沒有照描述做
2. 照〈開工時檢查 Codex〉檢查 Codex，再從長期主線開一個 worktree
3. 請人打 `/mattpocock-skills:implement` 並帶上 issue 編號。它最後跑的 `mattpocock-skills:code-review` 是小變更的 review 點，跑之前先把改動 commit，因為它的兩個 sub-agent 看的是已 commit 的 diff，Codex 的範圍也以 commit 為準。這次 review 同時派看寫法標準的 Standards、看有沒有照 issue 做的 Spec，以及 Codex，findings 照〈findings 先確認再分類〉處理，沒修的照〈沒修的 findings 記在哪〉記成 issue 上的 `## 小變更 review 的紀錄`
4. 改到 manual 描述的行為時，在同一條 branch 更新那幾節 manual
5. `superpowers:finishing-a-development-branch` 開 PR，body 帶 `Closes #N`，Summary 之後加 `## 沒有修的 findings`，然後照〈spec 層的收尾〉第 4 步明確關掉 issue

做的過程中遇到要人決定的事，照〈暫停那張 ticket〉暫停，問題寫在第 1 步那張 issue 上。新的 session 接手做到一半的小變更時，先檢查 Codex，再從上次停下的那一步接著做。

### spec 層

spec 層一份 spec 一條 integration branch，也就是這份 spec 的整合分支，從長期主線分出來，spec 底下的每張 ticket 做完 merge 回它。好幾份 spec 可以同時各走各的。從寫 spec 到開 PR 依序經過下面八步，規則寫在 `spec-layer.md`：

1. **開工對帳**：開新的 spec 之前，關掉 PR 已經 merge、issue 卻還開著的 spec issue，因為 PR merge 時 agent 常常不在場
2. **寫 spec**：`/mattpocock-skills:to-spec`。spec 的主體是檔案，完整七段寫在 `workflow.md` 規定的位置，issue 只放 Problem Statement 與 Solution 兩段加上指向檔案的連結，貼 `ready-for-agent` 與 `spec`。設計的來由引用 manual，決策的理由引用 ADR，不重述
3. **定測試位置**：只有大方向在 spec 定案。測試從哪一層切入寫在 spec 的 Testing Decisions，而且要人點頭，因為實作的 subagent 找不到人問。邊界與錯誤的分類放 ticket 的 acceptance criteria，各個行為怎麼測放 plan 的測試規格
4. **拆 ticket**：`/mattpocock-skills:to-tickets`，每張貼 `ticket`。ticket 寫端到端的行為與 acceptance criteria，檔案路徑與程式碼片段留給 plan。ticket 清單連同依賴關係回寫 spec 檔
5. **授權**：進 ticket 迴圈之前一次問完兩項，也就是每張 ticket 做完直接 merge 回 integration branch，以及收尾時直接關掉 ticket。`superpowers:subagent-driven-development` 把 merge 進共用分支列為要停下來問人的情況，所以沒有這份授權，每張 ticket 收尾時都會暫停。授權以 comment 留在 spec issue 上，之後每張 ticket 都讀得到
6. **開 integration branch**：先照〈開工時檢查 Codex〉檢查，再從長期主線分出來
7. **ticket 迴圈**：見下面〈ticket 迴圈〉
8. **收尾**：見下面〈spec 層的收尾〉

#### ticket 迴圈

每張 ticket 照〈ticket 層〉走完，每關掉或暫停一張就重算一次 frontier，也就是這份 spec 底下還開著、每個 blocker 都已關閉、而且沒有還沒回答的待決問題 (見〈暫停那張 ticket〉) 的 ticket。新的 session 接手 ticket 迴圈時先檢查 Codex，因為上一個 session 選的不用 Codex 不帶到這一個。

frontier 上有好幾張票，而且它們的測試不搶固定名稱的外部資源 (network namespace、port、資料庫這類)、結果不影響彼此、實作不互相依賴時，並行，其他情況一次一張，取 spec 檔 ticket 清單裡排最前面的那張。並行時每張票一個 controller，也就是負責派工與裁決的 session，各自在自己的 worktree 跑完 ticket 層。開這份 spec 的那個 session 當 coordinator，負責派票、查 frontier 與 spec 層的收尾，自己不跑 ticket 層。merge 回 integration branch 一次一張，先把 integration branch 最新的 tip merge 進自己的分支、重跑測試，綠了才 merge 回去。

frontier 空了而還有開著的 ticket 時，剩下的如果都是暫停的 ticket 或被它們擋住的 ticket，就照〈暫停那張 ticket〉停下來列出待決問題。不是的話代表依賴圖有環或 blocker 在別份 spec，問題寫在 spec issue 上。

#### spec 層的收尾

spec 底下每張 ticket 都關閉了才進來，四步固定順序。spec issue 本文的〈待決問題〉有一行沒打勾時，不往下一步走：

1. **`mattpocock-skills:code-review`**：審 integration branch 從長期主線分出來之後的全部改動。Standards 看程式碼合不合 repo 的寫法標準與具名的 code smell，Spec 從 commit 與 PR 的 `#N` 回溯到 spec 檔，比對整份 spec，所以只能在這一層跑。兩軸的報告分開呈現，同一個回合在背景跑 Codex。findings 照〈findings 先確認再分類〉一次處理，也就是一次派修正者修完整份清單、只 review 修正的部分一次、剩下的由 controller 裁決，沒修的照〈沒修的 findings 記在哪〉記成 spec issue 上的 `## spec 層 review 的紀錄`
2. **spec 層的測試**：跑 `workflow.md` 標明整份 spec 只跑一次的測試
3. **開 PR**：`superpowers:finishing-a-development-branch` 選開 PR，body 照 `mattpocock-skills:pr` 的模板，下面幾處不同。人讀過 spec 與 plan，不會去讀幾十個 commit，所以 Summary 改成 ticket 清單，一張一行寫做到什麼程度。之後加〈偏離〉，彙總每張 ticket 與 spec 層跟 spec 不一致的地方與裁決，再加 `## 沒有修的 findings`。tracker 是本地 markdown 時，PR 是 `docs/PR/` 底下的檔案
4. **關 spec issue**：PR merge 時 agent 在場就關，不在場就由下一份 spec 的開工對帳補。`Closes #N` 只在 PR merge 進 default branch 時自動關 issue，base 是長期主線或 integration branch 時不會觸發，所以這條流程上的 issue 一律照 `issue-tracker.md` 明確關掉，再讀回狀態確認。`Closes #N` 留著，讓 Spec 軸回溯

### ticket 層

ticket 層一張 ticket 一份 plan，spec 層的 ticket 迴圈每取出一張就走一遍，規則寫在 `ticket-layer.md`。五步固定順序：

1. **worktree**：每張 ticket 一條 branch、一個 worktree，從 integration branch 分出來
2. **寫 plan**：`superpowers:writing-plans`，有五處覆寫：
   - header 的 `**Spec:**` 加上錨點，把範圍縮到這張 ticket 實作的段落，另外多寫 `**Ticket:**` 與 `**Base:**`。plan 也逐字帶一份 ticket 的 acceptance criteria，因為實作者只讀從 plan 切出來的任務說明
   - 測試步驟從測試程式碼改成測試規格，寫行為、測試位置、期望值來源與必須抓到的破綻四行，由看得到實際程式碼的實作者寫出測試
   - manual 的 task 只列主題與對照來源，實作者看著 HEAD 照〈manual 的寫法〉寫
   - 對外界的斷言附證據，拿不出證據的標成假設，在用到它的 task 裡先驗證
   - 用錨點或 commit 指向 spec、manual、ADR，不把內容抄進 plan
3. **執行**：`superpowers:subagent-driven-development` (下面簡稱 SDD)。implementer 一律用 sonnet，因為設計判斷在 spec 與 plan 就做完了。要人決定的事照〈暫停那張 ticket〉暫停這張 ticket，task review 與最終 review 同時跑 Codex，findings 先照〈findings 先確認再分類〉分類再處理，plan 的 workspace 留到 `closing-a-plan` 做完才刪。這些覆寫寫進 ledger (SDD 逐 task 記進度與裁決的檔案) 第一行之後的 `Override:` 那一行，因為壓縮 (對話太長時 harness 把前文換成摘要) 之後 controller 只重讀 ledger。實作者照 `superpowers:test-driven-development` 寫測試，`mattpocock-skills:tdd` 的三個反模式寫進測試規格當檢查項
4. **收尾檢查**：[`closing-a-plan`](closing-a-plan.md) 檢查這次執行有沒有讓 spec、manual 或之後的 ticket 失真，回寫 tracker 並關掉 ticket
5. **merge**：`superpowers:finishing-a-development-branch`，先把 integration branch 最新的 tip merge 進來、跑完整測試套件，再依授權直接 merge 回 integration branch，清掉 worktree，回到 spec 層查下一個 frontier

### 一張 ticket 時兩層疊成一層

spec 只有一張 ticket 時不開 integration branch，ticket 分支直接從長期主線分出來，也跳過 `to-tickets` 與授權，因為收尾是開 PR，不是 merge。兩層的步驟都照做，順序是 SDD 的 task 迴圈、合成的 review、`closing-a-plan`、spec 層的測試、開 PR。

合成的 review 把 SDD 的最終 review 與 `mattpocock-skills:code-review` 併成一次，SDD 的最終 reviewer、Standards、Spec 與 Codex 四路平行，四路都回來才分類，之後一次修正、只 review 修正的部分一次，這樣兩層不會各 review 一次同樣的改動。`closing-a-plan` 排在它之後，看到的才是修完的程式碼，而兩層的兩次 finishing 合成開 PR 這一次。spec issue 本身就是那張 ticket，所以 `spec` 與 `ticket` 兩個標籤都貼，留到 PR merge 才關。

### 各階段共用的規則

下面這幾條在好幾個階段都用到：種類標籤用在每個開 issue 的地方，暫停用在小變更、spec 層與 ticket 層，findings 的分類、沒修的 findings 與 Codex 的四節用在每個 review 點，引用 issue 與 manual 的寫法用在寫 commit、PR 與 manual 的時候。

#### 種類標籤

開 issue 時貼種類標籤，跟說明接下來輪到誰的 triage 標籤同時貼上。spec 貼 `spec`，ticket 與小變更貼 `ticket`，spec 只有一張 ticket、兩層疊成一層時兩個都貼，wayfinder 的 map 與子票都不額外貼。

#### 暫停那張 ticket

做的過程中遇到要人決定的事時，暫停的是那張 ticket，而不是整個 session，理由見 [ADR 0001](../../adr/0001-pause-the-ticket-not-the-session.md)。要人決定的事有兩類，一類是 SDD 自己會停下來問人的四種情況，另一類是 controller 判斷過、真的得由人決定的事，例如事實之間互相衝突而沒有明顯該以誰為準，或會改變 spec 承諾的功能。其餘的事 controller 自己裁決，記成 `Ruling: <做法> — <考慮過的其他做法與不選的理由> — <後續要注意的事>`。暫停時依序發生四件事：

1. 問題寫成 issue tracker 上的一則 comment
2. ticket 本文的〈待決問題〉節加一行 checklist，連到那則 comment
3. harness 有推播工具時發推播通知，讓人不在電腦前也知道有事要決定
4. session 繼續做不受影響的 ticket (並行時由 coordinator 派別張)，直到沒有任何工作可做，才一次列出所有還沒回答的問題並停下來

暫停的 ticket 靠〈待決問題〉裡還沒打勾的那一行辨認，所以壓縮之後或換一個 session，只讀 tracker 就知道哪張暫停了。人在對話裡貼上 comment 連結回答，有了結論才把答案與理由寫進那則 comment，並把那一行打勾。這套規則寫在 `pausing.md`，ticket 層、spec 層與 `closing-a-plan` 遇到要人決定的事時都指向它。

#### findings 先確認再分類

review 回來的 findings 不原樣交給修正者。review 點有四個，分別是 SDD 的 task review、ticket 層的最終 review、spec 層的 `mattpocock-skills:code-review` (spec 只有一張 ticket 時，最終 review 與它併成一次 review)，以及小變更的 `mattpocock-skills:code-review`，也就是小變更交給 `/mattpocock-skills:implement` 做完時，它最後跑的那一次。它們回來的 findings 先由 controller 讀過 finding 指的程式碼，確認之後歸進九類的其中一類。reviewer 多了，誤報、重複與這次改動以前就有的問題也跟著多，所以不經確認就修，會讓修正者去修一個不存在或不該在這裡修的問題。規則寫在 `findings.md`，ticket 層、spec 層與小變更都指向它，而它加在 SDD 的處理之上，沒有取代它。

下面用到 SDD 的幾個詞。**fix dispatch** 是派一個修正者去修一份 findings 清單。**fix loop** 是 task review 回報 Critical 或 Important 時，「修、再 review 一次」的迴圈，最多五輪。**re-review** 是修完之後只看修正內容的那次縮小範圍的 review。`code-review` 會派兩個 sub-agent，**Standards** 看程式碼合不合 repo 的寫法標準，**Spec** 看有沒有照 spec (小變更是它的 issue) 做。「該層最後一次 fix dispatch」在 ticket 層是 SDD 最終 review 之後的那一次 (SDD 稱它 fix wave)，在 spec 層是 code-review 之後的那一次，只有一張 ticket 時兩者是同一次，小變更則是它的 code-review 之後的那一次。九類各有一種處理：

- **重複**：兩個以上 reviewer 指到同一個問題時合併成一條，註明哪些 reviewer 都提了，所以只修一次
- **誤報**：讀過程式碼確認不成立就不修，ledger 記 `Task <N>: 誤報：<finding> — <為什麼不成立>`，回報時列出來
- **確認不了**：光讀程式碼判斷不了時，交給修正者先寫一條會紅的測試。紅了就照真的修，重現不了就回到 controller，由它判成誤報或交人
- **既有問題**：真的，但不是這次改動造成，照 repo 的 `docs/agents/issue-tracker.md` 另開 issue，並貼 `docs/agents/triage-labels.md` 裡 `needs-triage` 角色的 label。會讓這次改動本身出錯的除外，那種直接修
- **直接修**：真的、這次造成、沒有要人決定的部分，交給那個 review 點原本的修正者
- **外觀 Minor**：改名、改檔名、修措辭，放進該層最後一次 fix dispatch。task review 回報的外觀 Minor 先記進 ledger 並標 `外觀`，標了的一律由那一次來領。名稱出現在這次 branch 新增的 spec、manual、ADR 時一起改，已經凍結的文件不動
- **其他 Minor**：照 SDD 記進 ledger 延後，最終 review 挑出要在 merge 前修的進最後那次 fix dispatch。沒挑出的與最終 review 新報的，列進給使用者的回報與 ticket 的 resolution comment，不會隨 ledger 消失。spec 層與小變更 code-review 報的其他 Minor 沒有 ledger 可記，記在〈沒修的 findings 記在哪〉說的紀錄
- **很難發生又很難修**：不暫停也不先修，把不修的建議寫成 `Ruling:`，帶進 ticket 的 resolution comment 與給使用者的回報 (spec 層與小變更的帶進各自的紀錄，見〈沒修的 findings 記在哪〉)，由使用者決定要不要付修正的代價
- **要人決定**：符合〈暫停那張 ticket〉的判準時，暫停那張 ticket

很難發生又很難修的判斷靠回報欄位。controller 派 task reviewer、ticket 層的最終 reviewer 與 `code-review` 的 Standards、Spec 兩個 sub-agent 時，會在 prompt 後面要它們為每條 Critical 與 Important finding 附上三項，每一項都要寫出理由，不能只寫等級：

- **觸發條件**：什麼輸入、環境或操作順序會讓它發生
- **可能性**：高/中/低，加上為什麼是這個等級
- **修正成本**：小/中/大，加上要改什麼

分類只在 review 點的報告回來、進 fix loop 之前做一次。進了 fix loop 之後，re-review 的結果照 SDD 原本的規則，不重新分類，唯一的例外是修正者重現不了的〈確認不了〉，它回到 controller 重新判斷。

SDD 規定 task 有未處理的 Critical 或 Important 就不進下一個 task。被分類成誤報、既有問題或很難發生又很難修的算處理過，要人決定的則等人回答之後才算。task 完成時 ledger 的那一行寫明這幾類共有幾條。

#### 沒修的 findings 記在哪

**spec 層**：ticket 層有 ledger，ticket 結案時 `closing-a-plan` 把沒修的寫進 resolution comment。spec 層的 code-review 沒有 ledger，而 spec 有一張以上的 ticket 時，每張的 workspace 早就刪了，沒修的東西只留在聊天裡的話，之後沒有地方查得到。所以 controller 把這一層的裁決 (不修建議、不採用的替代做法、每次比較的結論)、誤報與沒修的其他 Minor，先記在本機的一份草稿，再原樣貼成 spec issue 上標題為 `## spec 層 review 的紀錄` 的 comment，tracker 上只有這一則。草稿在 review 報告回來、分類之前就建好，所以 review 什麼都沒報時也不會漏貼，沒有要修的東西就在分類做完之後貼，有 fix dispatch 的在 re-review 做完之後貼。草稿存在的原因是 re-review 要跑很久，壓縮可能發生在中間，controller 靠它找回自己做到哪。給使用者的回報可以再提這些，但紀錄是那則 comment。

PR body 用到那則 comment 的地方有兩處。這一層自己的裁決 (`Ruling:` 那幾條) 進〈偏離〉，誤報與沒修的其他 Minor 進另一節 `## 沒有修的 findings`，指向那則 comment，讓看 PR 的人讀得到 spec 層沒修什麼。ticket 層的誤報與 Minor 留在各張 ticket 的 resolution comment，PR 不重複列。

PR 開了之後才修掉 `## 沒有修的 findings` 裡的某一條時，那一條不刪，而是加上刪除線，連到一則說明怎麼修的新 comment。整條刪掉或改寫的話，PR 上就看不出它曾經沒修，reviewer 讀到的會是一份從頭就沒有這條的 PR，而那則 comment 讓人不用翻 commit 就讀得到修法。開 PR 之後追加、又不是修掉某條 finding 的內容，另外寫在 `## 額外的項目`，不混進 Summary，理由一樣，是讓人分得出哪些是開 PR 之後才加的。小變更的 PR 也照這兩個做法。

spec 只有一張 ticket 時不另寫那則 comment，因為 ledger 一路留到合成的 review 之後，這些項目在 ledger 裡以 `Task final:` 開頭，由 `closing-a-plan` 寫進 resolution comment，PR 的兩處都改指向那些行。

**小變更**：小變更的 code-review 照 spec 層有多張 ticket 時的做法處理 findings，也就是分類之後一次 fix dispatch、一次 re-review，再裁決殘留。小變更從來沒有 ledger，所以沒修的東西一律照上面 spec 層的做法記，草稿建立與貼出的時機都一樣，只是 comment 貼在小變更自己的 issue 上，標題是 `## 小變更 review 的紀錄`。review 什麼都沒報時也照樣貼，三類都寫「無」。小變更的 PR 沒有〈偏離〉，所以 PR body 在 Summary 之後加一節 `## 沒有修的 findings`，裁決 (只取 `Ruling:` 那幾條，不取每次比較的那一行)、誤報與沒修的其他 Minor 都列在這裡，一條一行，指向那則 comment，沒有就寫「無」。

#### Codex 一起 review

review 點上還多一個 reviewer，是 Codex (OpenAI 的命令列工具，`codex`)，它和 subagent reviewer 同時看同一份改動，因為同一個模型家族的盲點會一起漏掉。task review、最終 review 與 code-review 每次都跑，re-review 視情況加入。規則寫在 `codex-review.md`，呼叫它的是同資料夾的 `codex-review.py`，只用 Python 3 的標準函式庫。Codex 不能用的時候，review 點照樣運作，只是少一個 reviewer。

各個點給 Codex 看的範圍不同，而且都在派 subagent reviewer 的同一個回合啟動，所以兩邊一起跑：

- **task review**：範圍是這個 task 開始時的 commit (BASE) 起的改動。兩邊都回來才進第一輪 fix loop，所以一輪修正帶得齊所有 findings
- **ticket 層的最終 review**：範圍是這張 ticket 的 plan 記的 base 起的改動，也就是整份 plan 做的事
- **spec 層的 code-review**：範圍是長期主線起的改動，也就是整份 spec。Codex 的報告是第三份，不併進 Standards 或 Spec 任何一軸
- **小變更的 code-review**：範圍是長期主線起已 commit 的改動，也就是整個小變更，所以跑之前先 commit。三份報告的呈現與 spec 層一樣，三份都回來才分類
- **re-review**：修正之後的 scoped re-review，範圍是上一次 review 看到的 head (FIX_BASE) 起的改動。只在那一輪修的 finding 裡有 Codex 提的 (與 subagent 重複的也算) 才讓 Codex 加入，都是 subagent 提的時候 Codex 沒有東西要確認，所以不叫它。判斷靠 findings 清單裡每一條的 `(Codex)` 標記，Codex 提的就標，這樣壓縮之後只讀清單也知道。它對清單裡的每一條回報修好了沒有，沒修好的寫出還差什麼，也回報這一輪的修正有沒有弄壞新的東西。它加入 scoped re-review，不取代，也不單獨跑

spec 只有一張 ticket 時，最終 review 與 code-review 併成一次，SDD 的最終 reviewer、Standards、Spec 與 Codex 四路平行，四路都回來才分類，之後一次 fix dispatch、一次 re-review。這樣 ticket 層與 spec 層不會各 review 一次同樣的改動。

給 Codex 的是 spec 與 plan 的路徑 (spec 帶錨點)，不貼全文，腳本也會附上上面那三項回報欄位。re-review 時再加上 findings 清單的路徑，task 的 re-review 另外加上修正者拿到的任務說明。controller 先把交給修正者的清單原樣寫成檔案再派修正者，所以 Codex 讀的和修正者拿到的是同一份。

小變更沒有 spec 也沒有 plan，它的需求寫在那張 issue 上，而 Codex 讀不到 issue tracker。所以小變更一進 code-review，controller 就把 issue 的本文與每一則 comment 原樣存成 worktree 裡的一份檔案，下面稱它 issue 檔 (`.superpowers/codex/issue-<n>-body.md`，`<n>` 是 issue 編號)，代替 spec 交給 Codex。comment 也要存，因為小變更的補充與暫停的回答都寫在 comment，補充與回答不寫進本文。之後每次呼叫 Codex 之前都重寫一次，分類時暫停、在 comment 回答的內容，re-review 的 Codex 才看得到。

這個指令在背景跑，撞到用量上限時要等重置，所以一次最久 50 分鐘，從呼叫開始算 (各步怎麼分配，見 `codex-review.md`〈用量上限與逾時〉)。上限定在 50 分鐘，是因為這樣等待不會碰到 prompt cache 的一小時，留 10 分鐘的餘裕，session 也不會閒置到 auto compact。要是等得比一小時還久，cache 就冷了。controller 在指令結束之前不會因為久就放棄。

Codex 的 P0、P1 當 Critical，P2 當 Important，P3 當 Minor，再和 subagent reviewer 的 findings 一起照上面的九類分類，兩邊指到同一處的算重複。

#### Codex 的 sandbox

sandbox 是 Codex 用來限制自己能讀寫什麼的隔離機制。腳本讓它保持唯讀，只在兩種情況不用它：

- **container (Docker、Podman、LXC)**：sandbox 在裡面通常起不來，而 container 本身就是隔離，所以不依賴它
- **sandbox 起不來的 host (直接跑在你自己機器上的環境)**：`review` 與 `compare` 開跑前，腳本先用 `codex sandbox` 試一次 (不跑模型，不花用量)，試不起來就不用 sandbox 跑，並在 stderr 說明

第二種的理由見 [ADR 0002](../../adr/0002-bypass-codex-sandbox-that-cannot-start.md)。想讓 Codex 保持唯讀的話，讓 sandbox 起得來就好。bwrap 是 Codex 用來建出 sandbox 的工具，Ubuntu 24.04 以後預設不讓它建 user namespace (Linux 讓程式在自己的隔離範圍裡當管理者的功能)，所以要給 bwrap 一份 AppArmor profile (Linux 限制單一程式能做什麼的設定)，或在整台機器允許 unprivileged user namespaces。

**怎麼知道有沒有不用 sandbox**：腳本的說明只寫在它的 stderr，controller 把背景指令的 stderr 一起導進輸出檔 (`<workspace>/codex-task-<N>.txt`、`codex-final.txt`、`compare-*.txt`、`.superpowers/codex/spec-<spec issue 編號>.txt` 與 `spec-<spec issue 編號>-*.txt`，小變更是 `.superpowers/codex/issue-<n>.txt` 與 `issue-<n>-*.txt`)，所以說明留在那些檔案裡，各占一行。中途不會通知你，結束一份 spec 或小變更的最後那份報告裡，controller 才說一次「Codex 在這台機器上沒有 sandbox」。每張 ticket 結案刪 workspace 之前，以及 spec 層與小變更貼出紀錄之前，它先檢查這些檔案，把這件事記進 resolution comment 或那則紀錄，最後的報告讀的是那些 comment，小變更讀的就是它的 `## 小變更 review 的紀錄`。想自己檢查這台機器，就跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true`，結束碼不是 0 而且印出 `bwrap:` 開頭的行，就是 sandbox 起不來。不用 sandbox 時 Codex 以你的身分跑，沒有寫入限制，也不會要求核准。不想這樣跑的話，就讓 sandbox 起得來，或在開工檢查時選不用 Codex 繼續。container (含 LXC) 裡沒有這則說明，因為那裡本來就不期待 sandbox 能用。

#### 開工時檢查 Codex

Codex 可能沒裝、沒登入，或這條流程本身就跑在 Codex 裡，所以每個 session 在這份 spec 上做第一件事之前先跑一次 `codex-review.py check` (新的 spec 是開 integration branch 之前，只有一張 ticket 時是第一張 ticket 開 worktree 之前，接手已經開工的 spec 的新 session 是做第一件事之前，小變更是開 worktree 之前)。它輸出的第一行是狀態，依第一個詞分成三種，各有處理：

- **`ok`**：往下做
- **`unavailable`** (沒裝或沒登入，開工時與中途都一樣)：停下整個 session，問使用者要安裝、登入還是不用 Codex 繼續。停的是整個 session，不是上面暫停的那一張 ticket，所以不寫問題 comment
- **`skipped`** (跑在 Codex 裡，或 Codex 跑失敗、撞到用量上限或逾時)：靜默略過，這個 review 點只用 subagent reviewer，因為暫時性的失敗不該打斷使用者。跑在 Codex 裡時整個 session 都不呼叫也不問，其他原因只略過這一次

`skipped` 的原因寫在狀態的第二個詞，除了 `inside-codex` 與 `error`，另外兩種是腳本自己處理的：

- **`rate-limited`**：review 或比較失敗而且輸出含 `usage limit` 時，腳本向 Codex 查用量上限什麼時候重置，等到重置後整個 50 分鐘還剩至少 10 分鐘 (時間比這少的重跑很少跑得完一次 review，為它等不值得)，就等並再跑一次，查不到、重置更晚或重跑還是撞到上限才略過。不在開跑前預查，因為「快用完」不好定義，跑到一半才撞到最多損失一次 review 或比較
- **`timeout`**：一次 review 或比較的第一次跑超過 30 分鐘，或登入檢查超過 60 秒，或整個 50 分鐘用完。等過重置的那次重跑沒有自己的 30 分鐘，只有 50 分鐘剩下的時間

使用者選了不用 Codex 繼續，這個 session 之後每個 review 點都不再呼叫也不再問，包括中途才變成 `unavailable` 的情況。這個選擇只管選了它的那個 session。它記在 spec issue 的 comment (小變更是它的 issue) 與手上那份 ledger 的 `Override:` 那一行，之後每份新 ledger 照最新那則 comment 抄，因為壓縮之後 controller 只讀得到寫下來的東西。spec 層與小變更沒有 ledger，所以 review、re-review 與比較之前都看那則最新的 comment。下一個 session 的開工檢查回 `ok`，或回跑在 Codex 裡以外的 `skipped` (例如登入檢查逾時) 時，最新的 comment 如果寫不用，就補一則恢復使用的 comment，Codex 才不會悄悄停用到整份 spec 做完。這個 session 沒有選不用，所以之後每個 review 點照常呼叫，失敗就略過那一次。

#### 比較兩種做法

review 回來的 finding 有時提的不是缺陷，而是「換一種做法比較好」。controller 讀完 spec、ADR 與 manual 還是判斷不了實作者與 reviewer 誰對時，才讓 Codex 比較這兩種做法，三份文件已經分得出對錯的就直接分類，因為一次比較最久 50 分鐘，和一次 review 一樣。提這條 finding 的是 subagent reviewer 還是 Codex 都一樣，所以 task review、最終 review、spec 層與小變更的 code-review 都可能遇到。只比較這一輪會修的 finding，也就是 Critical、Important，以及最終 reviewer 挑進 fix wave 的 Minor。task review 的 Minor 先延後，最終 reviewer 挑了它才比較，spec 層與小變更只會列進紀錄的 Minor 不比較。

controller 先把這件事寫成一份說明檔，裡面有三節，分別是 finding 牽涉的 spec 段落、實作者的做法與 reviewer 的替代做法，再用 `codex-review.py compare` 交給 Codex。小變更沒有 spec，所以第一節寫上面那份 issue 檔的路徑，寫說明檔之前先重寫它。這個 session 不用 Codex 時也一樣，因為比較改由 subagent 做，它一樣讀不到 tracker。Codex 不能用的時候 (沒裝、沒登入、跑在 Codex 裡，或是跑失敗、撞到用量上限、逾時)，這一次改派一個 subagent 比較。比較是在判斷設計而不是機械地檢查，所以這個 subagent 一律用最強的模型。沒裝或沒登入時先照上面問使用者，同時派這個 subagent，不等答案。使用者選了不用 Codex 繼續的 session，比較直接交給 subagent。

Codex 與 subagent 給的答案形狀一樣，包含實作者與 reviewer 各自的優缺點、推薦哪一邊 (`implementer`、`reviewer` 或 `undecided`)，以及理由。這份答案只是 controller 分類那條 finding 的參考，不會自動改任何程式碼，採不採用 reviewer 的做法仍由 controller 決定，採用的照上面九類處理，不採用的算處理過，另記一行 `Ruling:` (保留實作者的做法、reviewer 的替代做法與不選的理由、後續要注意的事)，這樣結案時收得到。`undecided` 不是答案，只表示兩邊都有道理。比較沒有結果之前不進 fix loop 或 fix dispatch，因為一次修正要帶齊分類之後的清單。每次比較的結論和採不採用的理由記進 ledger (spec 層與小變更沒有 ledger，記進各自的紀錄)，壓縮之後靠說明檔與 ledger (spec 層與小變更是草稿) 判斷哪一次比較還沒做完。做法的細節在 `codex-review.md`〈比較做法〉。

#### 引用別的 repo 的 issue

commit 訊息、PR body 與 comment 裡的 `#N` 只在 issue 跟它在同一個 repo 時連得到。tracker 跟程式碼不在同一個 repo、或 tracker 分在好幾個 repo 時，`#N` 會連到所在 repo 的同號 issue，也就是死連結或一張無關的 issue。所以這時改用 tracker 自己的跨 repo 寫法，GitHub 是 `<owner>/<repo>#N`，GitLab 是 `<project>#N` 或 `<namespace>/<project>#N`，`Closes` 這類關鍵字接在這些寫法前面照樣會關 issue ([GitHub](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)、[GitLab](https://docs.gitlab.com/user/project/issues/managing_issues/))。issue 在另一個平台或另一台主機時只有完整網址連得到，關鍵字也不會關掉那一邊的 issue。tracker 是本地 markdown 時，issue 沒有 forge 上的編號，連結文字寫 `#N`、目標是檔案，commit 訊息寫檔案路徑，寫法在 `issue-tracker.md` 的〈連結〉。repo 有自己的寫法時寫在 `docs/agents/workflow.md`，例如 PR 同時開在兩個平台、其中一邊不要任何指回 tracker 的文字。

#### manual 的寫法

它也定了 manual 的寫法原則，也就是由上往下的說明書，而且從第一段起就照 `linting-a-manual` 的單頁規則 (`page-rules.md`) 與可讀性規則 (`readability.md`) 寫。ticket 層寫 manual 的 task 與釐清層每張票收尾時寫 manual，都照這兩份寫，寫完跑一次 `check-links.py`，plan 裡只寫「照 `docs/agents/manual.md` 與這兩份規則寫」，不把規則抄進去。元件頁預設用 Introduction、Problem、Related work、Method 四段，而 repo 的 `docs/agents/manual.md` 可以換掉這個骨架，例如這個 repo 就改用 plugin 頁與 skill 頁各自的骨架。

文件之間的連結是單向的。spec、plan、ticket、ADR、spike 的內文寫完就凍結，manual 持續修訂，所以凍結的文件指向 manual，manual 只連到 ADR、規範原文與其他 manual，讀者跟著連結看到的才永遠是現況。ticket 的狀態、依賴與〈待決問題〉節是例外，它們會變，frontier 就是從狀態算出來的。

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
- `mattpocock-skills:implement` 不再在最後跑 `mattpocock-skills:code-review`，因為小變更的 review 點 (Codex、findings 的處理與 `## 小變更 review 的紀錄`) 都掛在那一次上
- `superpowers:brainstorming` 搬動或改名了 `visual-companion.md`
- `superpowers:subagent-driven-development` 的 `references/fix-loop.md` 或 `references/cannot-verify.md` 改了，或 `mattpocock-skills:code-review` 的 Standards、Spec sub-agent 換了做法，因為 `findings.md` 的分類加在這幾處之上，而且 reviewer 回報欄位的那一段要貼進它們的 prompt
- `superpowers:subagent-driven-development` 改了「只有四種情況會停」的說法，或搬動了它的位置。SDD 在三處重申這件事，分別是 `SKILL.md` 〈Rulings, not stalls〉、`references/fix-loop.md` 〈The breaker〉與 `references/final-review.md`，而 `pausing.md` 逐處覆寫它們，所以措辭或位置一變，就要回頭檢查 `pausing.md` 的覆寫還對不對得上
- Codex CLI 改了 `codex exec review` 或 `codex exec` 的參數或行為。它不在每週檢查裡，要自己留意，而且 `codex-review.py` 的測試用假的 `codex` 跑，真的 CLI 變了測試不會紅，所以要在 Docker 裡重測，哪一份實測紀錄測了什麼，見 [`docs/agents/workflow.md`〈Codex CLI 改版時的重測〉](../../agents/workflow.md#Codex%20CLI%20改版時的重測)。腳本靠的是下面幾項：
  - `--base`、`--commit` 選範圍。`--base` 不能同時帶 prompt，所以 spec 與 plan 的路徑、回報欄位，以及 re-review 的 findings 與 brief 路徑都走 `-c developer_instructions=...`
  - `-c project_doc_fallback_filenames=["CLAUDE.md"]` 讓 Codex 讀 `CLAUDE.md`
  - `-c sandbox_mode="read-only"` 與 `--dangerously-bypass-approvals-and-sandbox`，前者是預設，後者用在 container 與 sandbox 起不來的 host。Codex 的 sandbox 起不來時 `codex exec` 仍以結束碼 0 結束，只在 stderr 留一行 `bwrap:` 開頭的訊息，所以開跑之後腳本靠這一行判成 `skipped error`，`compare` 也一樣，那一次比較改派 subagent。開跑之前的判斷見下兩項
  - `codex sandbox -c 'sandbox_mode="read-only"' -- true`，`review` 與 `compare` 在 container 外開跑前用它試 sandbox 起不起得來，不跑模型也不需要登入。腳本只在它以非 0 結束，而且 stderr 有 `bwrap:` 開頭的行時才不用 sandbox，所以這個子指令、它的結束碼，或失敗時那一行 `bwrap:` 一變，腳本就判不出 sandbox 起不來，退回開跑之後的 `skipped error`。這一項只在 Docker 裡測過，Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 印的是不是同一行還沒驗證
  - LXC 沒有 `/.dockerenv` 或 `/run/.containerenv`，所以腳本也讀 `/run/systemd/container`，有內容就當在 container 裡。依據是 systemd 的 Container Interface 文件寫到 systemd 會把 container manager 的名字複製進這個檔案，所有人可讀。WSL 2 上 systemd 也寫這個檔案，內容是 `wsl` (在 WSL 2 的 Ubuntu 實際看過，WSL 1 沒驗證)，而 WSL 2 是一整台 VM，所以腳本把 `wsl` 當成 host，照 host 的做法先試 sandbox。文件沒有明說其他 host 上沒有這個檔案，那是腳本的假設，萬一某個 host 上有而且內容不是 `wsl`，腳本就把它當成 container 而不試 sandbox，那一次 Codex 就不用 sandbox 跑，stderr 也沒有說明
  - `-o` (`--output-last-message`) 把 Codex 的最後一則訊息寫進檔案，腳本把這個檔案當 review 或比較的原文。stdout 裡也是同一則最後的訊息，腳本不讀它，因為檔案裡只有那一則訊息，而且 stdout 不接 pipe (DEVNULL) 就不會塞滿而卡住背景的執行。進度與錯誤都在 stderr，所以用量上限的比對讀的是 stderr
  - `compare` 用 `codex exec` (不是 `codex exec review`)，靠三樣東西。比較請求以位置參數 (positional prompt) 給，不放說明檔的內容，只放路徑。`--output-schema` 指向 `compare-schema.json`，限定答案的形狀。`-o` 同上，把答案寫成檔案。`compare-schema.json` 的物件不允許多餘的欄位，`implementer`、`reviewer`、`recommendation`、`reason` 四個欄位都必填，`recommendation` 只能是三個值之一。腳本只檢查答案是不是 JSON 物件而且有這四個欄位，不檢查型別與 `recommendation` 的值，所以 CLI 對 schema 的限制或 `-o` 的內容形狀一變，腳本不一定看得出來
  - 在 Docker 裡重測 `compare` 時，要在 container 裡測出有內容的答案，得像腳本一樣關掉 sandbox，因為 container 裡 read-only 的 sandbox 起不來時，Codex 讀不到說明檔，會以結束碼 0 回一份空的 `undecided`
  - `codex login status` 的結束碼，0 是已登入，非 0 是沒登入
  - `codex exec review` 或 `codex exec` (`compare`) 非 0 結束，而且 stderr 或 `-o` 的文字含 `usage limit`，就當撞到用量上限。真的撞到上限時的結束碼與輸出還沒驗證過，所以比對放得很寬，措辭變了就比對不到，撞到上限時會回 `skipped error` 而不等重置
  - `codex app-server` 是 Codex 的本機服務，腳本用標準輸入輸出對它講 JSON-RPC，依序送 `initialize`、`initialized` 通知與 `account/rateLimits/read`，從回應 `rateLimits` 的 `primary` 與 `secondary` 取 `resetsAt` (epoch 秒) 與 `usedPercent`，用來知道用量上限什麼時候重置。參數或回應的形狀變了，腳本讀不到 `resetsAt`，就不等重置而回 `skipped rate-limited`。回應裡有帳號 ID，腳本不印它
  - 環境變數 `CODEX_THREAD_ID`、`CODEX_SESSION_ID` 有值就代表跑在 Codex 裡
- `findings.md` 的〈派 reviewer 時附上的回報欄位〉改了標題，或底下沒有 fenced block。`codex-review.py review` 在 Codex 能用時會讀不到它，以結束碼 1 停下，不當成 `skipped error`，因為少了回報欄位的 review 不能默默照跑。腳本與 `findings.md` 也要留在同一個資料夾

它直接連到 `linting-a-manual` 目錄裡的 `page-rules.md` 與 `readability.md`，所以這兩支必須放在同一個 plugin，搬家時要一起搬。

## 與其他 skill、plugin 的關係

- [`closing-a-plan`](closing-a-plan.md) 和 [`linting-a-manual`](linting-a-manual.md) 是它在特定階段叫的，前者排在 ticket 層 plan 做完之後，後者是分岔的其中一條路
- [`setup-problem-router`](setup-problem-router.md) 準備它需要的設定檔與標籤，它發現缺東西時會叫人去跑
- [`upgrade-problem-router`](upgrade-problem-router.md) 在 problem-router 更新之後，把照舊版設定的 `docs/agents/` 更新到新版，它發現 repo 記的版本比較舊時會提醒人去跑
- **Codex CLI** 是選用的外部工具，review 點用它當第二個 reviewer，缺了也能運作。缺了它時的影響與升級時要看哪裡，見[選用的外部工具](../dependencies.md#選用的外部工具)，它不是 plugin，所以不在升級矩陣裡

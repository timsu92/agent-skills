# findings：review 回來之後，先確認、再分類、再處理

每個 review 點 (task review、ticket 層的最終 review、spec 層與小變更的 `mattpocock-skills:code-review`) 回來的 findings，controller 都先讀過它指的程式碼，確認之後歸進下面九類的其中一類，一類一種處理。reviewer 多了，誤報、重複與這次改動以前就有的問題也跟著多，所以不經確認就交給修正者，會讓修正者去修一個不存在或不該在這裡修的問題。

這份檔案加在 `superpowers:subagent-driven-development` (下面簡稱 SDD) 的處理之上，沒有取代它：

- Minor 不進 fix loop，這點照 `references/fix-loop.md`。下面的外觀 Minor 與其他 Minor 只決定它們什麼時候處理
- task review 的 ⚠️ Cannot verify 項目照 `references/cannot-verify.md` 由 controller 自己判斷。判斷之後還是不確定的，才是下面的〈確認不了〉
- 標記 `plan-mandated` 的 finding 照 `references/fix-loop.md` 裁決，裁決之後再依這裡分類
- SDD 的 task 完成條件是沒有未修、也沒有在上限那一輪附裁決停放的 Critical 或 Important 才進下一個 task。被分類成誤報、既有問題或很難發生又很難修的 finding 算處理過，比較過而決定不採用的替代做法也算 (見下面〈分類與處理〉的比較做法那一段)。要人決定的那條在人回答之前這個 task 仍然停著，回答之後才算處理過。task 的 completion line 在 `review clean` 或 `<K> parked` 之後，多寫 `<M> classified out`，M 是誤報、既有問題、很難發生又很難修、要人決定與不採用的替代做法這五種的條數，這樣之後讀 ledger 的人看得出哪些 finding 沒有被修
- 分類只做一次，在 review 點的報告回來、進 fix loop 之前。`references/fix-loop.md` 在進迴圈前只留 Minor 與 `plan-mandated` 兩條出口，這裡再加上誤報、既有問題、很難發生又很難修、要人決定，以及比較之後不採用的替代做法。進了迴圈之後，re-review 回來的結果 (NOT ADDRESSED 的項目、fix diff 裡的新問題) 照 `references/fix-loop.md`，包括「只在上限那一輪裁決」，不重新分類，也不因為這份檔案就把 NOT ADDRESSED 的項目判成誤報。唯一的例外是〈確認不了〉修正者重現不了的回報，它回到 controller 重新判斷

## 分類與處理

先看 finding 是不是重複，再讀程式碼判斷它成不成立。成立而且是這次改動造成的，才往下分成直接修、Minor、很難發生又很難修、要人決定。進 fix loop 或最後那次 fix dispatch 的清單是分類之後的結果，不是 reviewer 的原始回報。

| 類別 | 判斷 | 處理 |
|---|---|---|
| 重複 | 兩個以上 reviewer 指到同一處、同一個問題 | 合併成一條，註明哪些 reviewer 都提了 |
| 誤報 | 讀過程式碼確認不成立 | 不修，ledger 記「誤報：finding、為什麼不成立」，回報時列出 |
| 確認不了 | 光讀程式碼判斷不了 | 交給修正者先寫測試重現，紅了照真的修，重現不了就回報，由 controller 判成誤報或交人 |
| 既有問題 | 真的，但不是這次改動造成 | 照該 repo 的 `issue-tracker.md` 另開 issue。會讓這次改動本身出錯的除外，那種直接修 |
| 直接修 | 真的、這次造成、沒有要人決定的部分 | 交給該 review 點原本的修正者/實作者 |
| 外觀 Minor | 改名、改檔名、修措辭 | 放進最後那次 fix dispatch。名稱在這次 branch 新增的文件或 manual 裡就一起改，已經凍結的文件不動 |
| 其他 Minor | | 照 SDD 記進 ledger 延後 |
| 很難發生又很難修 | 由回報欄位判斷 | 回報時問人，附上不修的建議，不暫停 |
| 要人決定 | 符合 [pausing.md](pausing.md)〈什麼會暫停〉的判準 | 暫停 ticket，不暫停 session |

finding 提的是另一種做法而不是缺陷，而 spec、ADR 與 manual 都判斷不了誰對時，先照 [codex-review.md](codex-review.md)〈比較做法〉比較，結果只當分類時的參考。controller 決定採用的，照上表分類。決定不採用的不是上表的某一類，但它算處理過，task 的 completion line 要把它算進 `<M> classified out`，因為它在 ledger 裡只有 `compare` 那一行的話，SDD 收尾的〈Rulings I made〉與 `problem-router:closing-a-plan` 都收不到它。所以另寫一行 [pausing.md](pausing.md)〈不暫停的裁決〉的三段，`<N>` 在最終 review 寫 `final`：

```
Task <N>: Ruling: 保留實作者的做法 — <reviewer 的替代做法與不選的理由 (compare <k>)> — <後續要注意的事>
```

各類在這條 pipeline 裡的細節：

- **重複**：註明的是 reviewer 的名單，所以同一個問題只修一次，也看得出是哪幾個 reviewer 一起指到它。`mattpocock-skills:code-review` 的 Standards 與 Spec 報告仍然分開呈現，合併只發生在交給修正者的清單上
- **誤報**：ledger 的一行照這個形狀寫
  ```
  Task <N>: 誤報：<finding> — <為什麼不成立>
  ```
  最終 review 沒有 task 編號，`<N>` 寫 `final`。
  「為什麼不成立」寫出讀到的程式碼或規範，使用者才看得出哪個 reviewer 常誤報。回報時把誤報一條一行列出來，`problem-router:closing-a-plan` 也把它們寫進 ticket 的 resolution comment
- **確認不了**：連同 finding 一起交給修正者，要求先寫一條會紅的測試。紅了就照真的 finding 修，這條測試留下來。修正者重現不了就回報給 controller，不自己判成誤報。controller 重讀之後判成誤報，或照〈要人決定〉的判準交人
- **既有問題**：開 issue 的做法照 `docs/agents/issue-tracker.md`，貼 `docs/agents/triage-labels.md` 裡 `needs-triage` 角色對應的 label，因為還沒有人 triage 過。這條 branch 不順手修，範圍會越修越大。唯一的例外是這次的新程式碼或測試碰到它就出錯，那種留在這條 branch 修，歸進〈直接修〉
- **直接修**：修正者是那個 review 點原本的人。task review 的 finding 進 SDD 的 fix loop，交給原本的 implementer。ticket 層最終 review、spec 層與小變更 code-review 的 finding 都放進一次 fix dispatch，帶完整清單
- **外觀 Minor**：放進該層最後那次 fix dispatch，ticket 層是 SDD 最終 review 的 fix wave，spec 層是 code-review 的 fix dispatch，只有一張 ticket 時兩者是同一次，見 [spec-layer.md](spec-layer.md)〈收尾〉。小變更是它的 code-review 的 fix dispatch。task review 回報的外觀 Minor 不進 fix loop，所以在 ledger 記成 `Task <N>: minor (deferred, 外觀): <一句話>`，讓最後那次 fix wave 領走。ledger 裡標 `外觀` 的 minor 一律進最後那次 fix wave，不等最終 reviewer 挑，最終 review 自己報的外觀 Minor 也直接進同一次。那一次本來不需要派時，因為有外觀 Minor 要修，所以照樣派。名稱出現在這次 branch 新增的 spec、manual、ADR 時一起改，已經凍結的文件不動
- **其他 Minor**：task review 回報的記成 `Task <N>: minor (deferred): <一句話>`，最終 reviewer 照 SDD 的做法挑出哪些要在 merge 前修。挑出的放進最後那次 fix wave，不再延後。沒挑出的 ledger minor 與最終 review 自己新報的其他 Minor 沒有下一個 review 可以延後，所以一條一行列進給使用者的回報與 ticket 的 resolution comment (`problem-router:closing-a-plan` 第 5 項)，不然 workspace 一刪它們就無聲消失。spec 層與小變更 code-review 報的其他 Minor 列進各自的紀錄 (見 [spec-layer.md](spec-layer.md)〈收尾〉與 [SKILL.md](SKILL.md)〈小變更〉)，給使用者的回報可以再提。只有一張 ticket 時 ledger 還在，合成的 review 報的其他 Minor 沒挑進 fix dispatch 的，記成 `Task final: minor (unfixed): <一句話>`，`problem-router:closing-a-plan` 第 5 項才收得到
- **很難發生又很難修**：只看回報欄位 (見下一節) 的可能性與修正成本，判斷這條是真的，但代價遠超過它造成的麻煩。判斷之後不暫停，也不先修，把不修的建議連同三個欄位寫進 ledger，用 [pausing.md](pausing.md)〈不暫停的裁決〉的三段：
  ```
  Task <N>: Ruling: 建議不修 <finding> — 現在修不選，因為修正成本 <小/中/大，要改什麼>，而它只在 <觸發條件> 發生，可能性 <高/中/低，理由> — 使用者決定要修時另派一次 fix dispatch
  ```
  同一份建議帶進 ticket 的 resolution comment (`problem-router:closing-a-plan` 第 5 項)，也帶進給使用者的回報，由使用者決定要不要付那個代價。因為它是 `Ruling:` 行，所以 SDD 收尾的〈Rulings I made〉會自動收進去
- **要人決定**：判準是 [pausing.md](pausing.md)〈什麼會暫停〉，暫停的做法也照那份檔案，這裡不重述

spec 層沒有 SDD 的 ledger 可記時 (spec 有一張以上的 ticket 時，每張的 workspace 在 `problem-router:closing-a-plan` 之後就刪了)，誤報、不修建議、不採用的替代做法與沒修的其他 Minor 先記在紀錄的草稿，再貼成 spec issue 上標題為 `## spec 層 review 的紀錄` 的 comment，時機與形狀見 [spec-layer.md](spec-layer.md)〈收尾〉。小變更從來沒有 ledger，所以一律這樣記，comment 貼在它的 issue 上，標題是 `## 小變更 review 的紀錄`，見 [SKILL.md](SKILL.md)〈小變更〉。給使用者的回報可以再提它們，但紀錄是那則 comment。

## 派 reviewer 時附上的回報欄位

controller 派下面幾個 reviewer 時，把下面這一段加在 dispatch prompt 的最後，照原文貼：

- SDD 的 task reviewer
- ticket 層的最終 reviewer
- `mattpocock-skills:code-review` 的 Standards 與 Spec 兩個 sub-agent

````
你回報的每條 Critical 與 Important finding (沒有分級的 review，每一條 finding 都算) 都要附上三項，因為 controller 要靠這三項判斷值不值得修，也要在使用者問起時答得出來。三項各自寫出理由，不能只寫等級：

- **觸發條件**：什麼輸入、環境或操作順序會讓它發生
- **可能性**：高/中/低，加上為什麼是這個等級
- **修正成本**：小/中/大，加上要改什麼

Minor 不用附。prompt 原本的字數上限只算 finding 本身，這三項不算在內。
````

這三項是〈分類與處理〉判斷很難發生又很難修的依據，所以欄位名稱與等級照上面的原文，不換說法。

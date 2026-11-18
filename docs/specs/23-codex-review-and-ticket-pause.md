# problem-router：各 review 點加入 Codex，需要人決定的事改為暫停 ticket

## Problem Statement

problem-router 的每個 review 點都只有 Claude 的 subagent 在看，同一個模型家族的盲點會一起漏掉。我想讓 Codex 在每個 review 點一起 review，當成第二意見。但 codex plugin 的 `/codex:review` 與 `/codex:adversarial-review` 只有人打得動，agent 叫不到。Codex 在這台機器上原本連 sandbox 都起不來，也讀不到 repo 的 `CLAUDE.md`，這兩件事已經在 env_setup 處理掉 (env_setup [#34](https://github.com/timsu92/env_setup/pull/34)、[#35](https://github.com/timsu92/env_setup/pull/35))，剩下的是 problem-router 要怎麼用它。

review 點多了一個 reviewer，findings 也跟著變多，有些是誤報、有些是重複、有些是這次改動以前就有的問題，有些修起來的代價遠超過它造成的麻煩。現在的流程沒有把這些分開，controller 要嘛全部丟給修正者，要嘛自己默默決定。

需要我決定的事也處理得不好。SDD 只在四種情況停下來，其餘都由 controller 自己裁決後繼續做，我回來才在最後一則訊息裡看到〈Rulings I made〉，裁決錯了的話，後面的 task 已經建在錯的程式碼上。反過來每次都停下來問也不行，我常常不在電腦前，session 停在那裡空等，prompt cache 一小時後就冷掉。我也不想被一堆不重要的決定打擾。

另外，這個 repo 的測試檔全部散在 `tests/` 底下，看不出哪支測試屬於哪個 plugin、哪個 skill。

## Solution

problem-router 帶一支 wrapper，讓 agent 能呼叫 `codex exec review`。四個 review 點 (task review、ticket 層最終 review、spec 層 code-review、修了 Codex finding 的那輪 re-review) 都讓 Codex 與 subagent reviewer 平行跑，兩邊回來後由 controller 確認每條 finding 是真的，再分成直接修、延後、交人決定幾類。修正沿用三個 review 點原本的修正者。Codex 沒裝或沒登入時，開工前就停下來問我。撞到用量上限或逾時就略過，不打擾我。

需要我決定的事，暫停的是那張 ticket 而不是 session。問題寫在 tracker 上，ticket 本文多一節〈待決問題〉列出 checklist，每個問題各一則 comment，寫清楚背景與選項，同時發推播通知給我，session 繼續做其他不受影響的 ticket。我在對話裡貼 comment 連結回答，agent 有結論後把答案寫回那則 comment 並打勾。不重要的決定照舊由 controller 裁決，回報時附上考慮過的其他做法。

`tests/` 改成照 plugin 與 skill 分資料夾。

## User Stories

### Codex review

1. As a 使用者, I want Codex 在 ticket 層的每個 task review 都一起 review, so that 同一個模型家族的盲點有第二個模型補上
2. As a 使用者, I want Codex 也在 ticket 層最終 review 與 spec 層的 code-review 一起 review, so that 跨 task、跨 ticket 的問題也有第二意見
3. As a controller, I want 用一個指令就能對 task 範圍、branch 範圍或單一 commit 呼叫 Codex review, so that 不用每次自己組 `codex exec review` 的參數
4. As a controller, I want Codex review 與 subagent reviewer 同時開始, so that 等 Codex 的時間和等 subagent 的時間重疊
5. As a controller, I want 兩邊的 findings 都回來才進第 1 輪修正, so that 一輪修正就帶齊所有 findings，不用多一輪
6. As a controller, I want 那一輪修正含 Codex 提的 finding 時，Codex 也參加只看修正範圍的 re-review, so that Codex 確認它提的問題真的改好了
7. As a controller, I want 那一輪只修了 subagent 的 finding 時不叫 Codex, so that 不在 Codex 沒參與的地方多花時間
8. As a 使用者, I want Codex 每次 review 都知道 spec 與 plan 在哪, so that 它不會把刻意的改動誤報成 bug
9. As a 使用者, I want 傳給 Codex 的是 spec 與 plan 的路徑而不是全文, so that 不額外花 Claude 的 token
10. As a 使用者, I want Codex 依照 repo 的 `CLAUDE.md` review, so that 它的 findings 會引用專案規範
11. As a 使用者, I want 在 host 上 Codex 永遠用 read-only sandbox, so that reviewer 不會改動我的 worktree
12. As a 使用者, I want 在 container 裡 Codex 才關掉自己的 sandbox 而且 container 本身就是隔離層, so that container 不會遇到 seccomp 的問題，而 host 上不會有沒有 sandbox 的 Codex
13. As a 使用者, I want pipeline 本身跑在 Codex 上時不再呼叫 Codex review, so that 不會變成 reviewer 跟 Codex review 都同一個模型看自己的成果，根本是消耗2倍 token 卻沒有第二意見
14. As a 使用者, I want 只有一張 ticket 時，ticket 層最終 review 與 code-review 合成一次、四路 reviewer 平行跑, so that 同一份 diff 不會被修兩輪
15. As a controller, I want 一份 finding 確認不了是不是比較好的做法時，能讓 Codex 比較實作者的做法與 reviewer 的替代做法, so that 有第二個模型的意見再決定
16. As a controller, I want Codex 不能跑時改派 subagent 做這個比較, so that 比較不會因為 Codex 不在就跳過

### Codex 不能用時

17. As a 使用者, I want 開工時就檢查 Codex 有沒有裝、有沒有登入, so that 有問題時我人還在電腦前
18. As a 使用者, I want Codex 沒裝或沒登入時整個 session 停下來，問我要安裝、登入還是不用 Codex 繼續, so that 我能決定要不要先修好
19. As a 使用者, I want 選了不用 Codex 繼續之後，這個 session 不再問, so that 不會每個 review 點都被打斷
20. As a 使用者, I want Codex 中途才變成沒裝或沒登入時也停下整個 session 問我，撞到用量上限、逾時或其他錯誤則照樣略過, so that 我知道之後的 review 少了 Codex，而暫時性的失敗不會打斷我
21. As a 使用者, I want Codex 撞到用量上限、重置時間在 50 分鐘內時等到重置再試一次, so that 不會為了短暫的上限少一次 review
22. As a 使用者, I want Codex 重置時間超過 50 分鐘或查不到時直接略過、不告訴我, so that session 不為了 Codex 空等到 cache 冷掉或 auto compact
23. As a 使用者, I want Codex 超過 30 分鐘沒回來就略過, so that 卡住的 Codex 不會卡住整條流程

### findings 的處理

24. As a controller, I want 每條 Critical 與 Important finding 都附上觸發條件、可能性與修正成本，而且各自寫出理由, so that 我能判斷值不值得修，使用者問我時也答得出來
25. As a controller, I want 把 Codex 的 P0、P1 當 Critical，P2 當 Important，P3 當 Minor, so that 兩邊的 findings 用同一套等級處理
26. As a controller, I want 合併不同 reviewer 指到同一處、同一個問題的 findings, so that 同一個問題不會被修兩次
27. As a controller, I want 把確認不成立的 finding 記成誤報並寫出理由, so that 它不會被默默丟掉，使用者也看得出哪個 reviewer 常誤報
28. As a controller, I want 光讀程式碼確認不了的 finding 交給修正者先寫測試重現, so that 不會去修一個不存在的 bug
29. As a controller, I want 這次改動以前就有的問題另開 issue, so that branch 的範圍不會越修越大
30. As a controller, I want 會讓這次改動本身出錯的既有問題留在這條 branch 修, so that 這次的成果不會帶著已知的錯
31. As a 使用者, I want 改名、改檔名、修措辭這類外觀 Minor 在最後那次修正一起修, so that 成果更好讀
32. As a 使用者, I want 名稱出現在這次 branch 新增的 spec、manual、ADR 時一起改，已經凍結的文件不動, so that 新文件跟程式碼一致，歷史紀錄維持原樣
33. As a 使用者, I want 確實是問題但很難發生又很難修的 finding，附上不修的建議留到回報時問我, so that 我決定要不要花那個代價

### 暫停與待決問題

34. As a 使用者, I want 只有真的要我決定的事才暫停 ticket, so that 我不用在不重要的事情上一直做決定
35. As a controller, I want 再想一下答案就很明顯、有一個做法明顯較好、副作用不大的事自己裁決, so that 流程不為小事停下來
36. As a 使用者, I want 自己裁決的事回報時寫出做法、考慮過的其他做法與不選的理由、後續要注意的事, so that 我讀得出為什麼這樣選。這件事 ADR 可能也會寫，所以也可以在回報裡指向 ADR
37. As a controller, I want SDD 原本的四種停止情況也改成暫停那張 ticket, so that session 還有別的工作時不會整個停下來
38. As a coordinator, I want 一張 ticket 暫停時繼續派其他不受影響的 ticket, so that 使用者不在時工作照樣推進
39. As a 使用者, I want 沒有任何能做的工作時 session 才停下來，把所有待決問題一次列給我, so that 我回來時一次看完
40. As a 使用者, I want 暫停時收到推播通知, so that 我不在電腦前也知道有事要我決定
41. As a 使用者, I want 待決問題寫在 tracker 上而不是 agent 的記憶或 scratchpad, so that 重開機或 compaction 都不會讓問題消失，我在手機上也看得到
42. As a 使用者, I want ticket 本文有一節〈待決問題〉列出 checklist，每一行是問題標題並連到那則 comment, so that 不用點進每則 comment 就知道還有幾題沒回答
43. As a 使用者, I want 每個問題各自一則 comment，寫出在什麼情況下遇到什麼問題，以及有哪些解法或要我抉擇的難處, so that 我看完那一則就能決定
44. As a 使用者, I want 在對話裡貼 comment 連結就能回答某一題, so that 我不用描述是哪一題
45. As a controller, I want 收到回答後先讀那則 comment 取回背景，再判斷要追問、開新問題還是已經有結論, so that 回答不清楚時不會照錯的意思做
46. As a 使用者, I want 有結論後 agent 在那則 comment 的 `---` 分隔線下寫上我的決定與理由，再把本文那一行打勾, so that 之後的人讀那則 comment 就知道結果和原因
47. As a 使用者, I want implementer 遇到問題時照樣回報給 controller 而不是自己問我, so that 只有 controller 判斷過的問題才會到我這裡
48. As a 使用者, I want spec 層收尾時冒出的問題寫在 spec issue, so that 沒有 ticket 可放的問題也有地方放

### 各 repo 的設定

49. As a 使用者, I want 各種 tracker (GitHub、GitLab、本地 markdown) 開 comment、取連結、編輯的方式寫在每個 repo 的 `docs/agents/issue-tracker.md`, so that problem-router 不綁死某一種 tracker
50. As a 使用者, I want `setup-problem-router` 在初始化時寫入那一節, so that 新的 repo 一設定就能用
51. As a 使用者, I want `upgrade-problem-router` 替已經初始化過的 repo 補上那一節, so that agf、acal 這些 repo 升級後也能用

### 測試的位置

52. As a 維護者, I want `tests/` 照 plugin 與 skill 分資料夾, so that 一眼看得出哪支測試在測哪個 skill
53. As a 維護者, I want 測試共用的檔案放在用到它的那幾支測試最近的共同上層, so that 共用檔不會放得太高或太低
54. As a 維護者, I want 這個規則與 `__init__.py` 的陷阱寫在 `docs/agents/workflow.md`, so that 之後新增測試的 agent 照著放

## Implementation Decisions

### Codex wrapper

- problem-router skill 資料夾新增一支 Python 腳本，只用標準函式庫，三個子命令：
  - **check**：Codex 有沒有裝、有沒有登入 (用 Codex 自己的登入狀態指令)，以及是不是跑在 Codex 裡
  - **review**：範圍是 `--base <ref>` 或 `--commit <sha>`，另外接受 spec 路徑 (可帶錨點)、plan 路徑 (可多個)，re-review 時再接受 findings 清單檔與 brief 路徑
  - **compare**：輸入一個描述檔 (spec 段落路徑、實作者的做法與理由、reviewer 的替代做法)，用 `codex exec` 加 `--output-schema` 跑比較，輸出兩邊的優缺點與建議
- 結果的第一行是狀態，之後是 Codex 的原始文字，不另外解析 finding。狀態有三種：
  - `ok`
  - `unavailable`：附原因 `not-installed` 或 `not-logged-in`，controller 要停下來問人
  - `skipped`：附原因 `rate-limited`、`timeout`、`inside-codex` 或 `error`，controller 直接略過
- 每次呼叫都帶 `-c 'project_doc_fallback_filenames=["CLAUDE.md"]'`，不依賴使用者的 `config.toml`
- spec、plan 路徑、findings、回報欄位的要求都放進 `-c developer_instructions=...`，因為 `--base` 不能和自訂 prompt 並用 (見 [spike](../spikes/2026-11-18-codex-review-cli.md))
- 偵測到 container 才加 `--dangerously-bypass-approvals-and-sandbox`，host 上永遠不加。host 上 review 用 read-only sandbox，因為內建 review 模式不跑測試
- 撞到用量上限的判斷：`codex exec` 失敗，而且輸出含不分大小寫的 `usage limit`。之後改讀 app-server 的 `account/rateLimits/read` 取 `resetsAt`，50 分鐘內就等到重置再試一次，超過、或讀不到就回報 `skipped rate-limited`。不在開跑前預查，因為「快用完」不好定義，跑到一半才撞到最多損失一次 review
- 逾時 30 分鐘回報 `skipped timeout`
- 判斷「跑在 Codex 裡」的環境變數要先實測，候選是 `CODEX_THREAD_ID`、`CODEX_SESSION_ID`、`CODEX_SANDBOX` (見 spike〈還沒驗證的〉)

### review 點的整合

- 新增一份 `codex-review.md`，所有關於 Codex review 的規則只寫在這裡，`ticket-layer.md` 與 `spec-layer.md` 在各自的 review 點用一行連過去
- **開工檢查**：spec 層開 integration branch 之前，小變更在開 worktree 之前，跑一次 check。`unavailable` 時停下整個 session 問人：安裝、登入，或不用 Codex 繼續。選了不用 Codex 時，這個 session 之後都不呼叫、不再問。開工時正常、中途才 `unavailable` 時也停下來問。`inside-codex` 時整個 session 都不呼叫，也不問
- **四個 review 點**：

  | review 點 | 範圍 | 給 Codex 的路徑 |
  |---|---|---|
  | ticket 層 task review | `--base <task 的 BASE>` | spec (含錨點)、這張的 plan |
  | ticket 層最終 review | `--base <integration branch>` | 同上 |
  | spec 層 code-review | `--base <長期主線>` | spec、spec 底下每張 ticket 的 plan |
  | re-review (只在那一輪含 Codex 的 finding 時) | `--base <FIX_BASE>` | 上面那些，加上這輪要確認的 findings 與 brief |

- Codex 與 subagent reviewer 同時開始，兩邊都回來 (或 Codex 回報 `skipped`) 才進修正
- **一張 ticket 時**：ticket 層最終 review 與 code-review 合成一次，SDD 最終 reviewer、Standards、Spec、Codex 四路平行，之後一次 fix dispatch、一次 re-review。多張 ticket 時兩者範圍不同，維持分開
- **比較做法**：一條 finding 不是缺陷而是「換一種做法比較好」，而且 controller 從 spec、ADR、manual 都判斷不了誰對時，跑 compare。Codex 不能跑時改派 subagent。結果只當 controller 分類時的參考

### reviewer 的回報欄位

- controller 派 task reviewer、最終 reviewer、code-review 的 Standards 與 Spec 時加一段要求，Codex 則透過 `developer_instructions` 要求：每條 Critical 與 Important 附上
  - **觸發條件**：什麼輸入、環境、操作順序會讓它發生
  - **可能性**：高、中、低，加上理由
  - **修正成本**：小、中、大，加上要改什麼
- Codex 的等級對應：P0、P1 → Critical，P2 → Important，P3 → Minor

### findings 的分類

controller 讀過每條 finding 後歸進一類：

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
| 要人決定 | 見下一節的判準 | 暫停 ticket，不暫停 session |

### 暫停與待決問題

- 新增一份 `pausing.md` 寫完整流程，`ticket-layer.md`、`spec-layer.md` 與 SKILL.md 的〈小變更〉各用一行連過去。決策理由見 [ADR 0001](../adr/0001-pause-the-ticket-not-the-session.md)
- **什麼會暫停**：SDD 原本的四種情況，加上真的要人決定的事。後者排除「再想一下答案就很明顯」「有一個做法明顯較好」「副作用不大」，剩下的是：
  - 事實之間互相衝突 (標準、第三方實作、spec)，而且沒有明顯該以誰為準
  - 會改變 spec 承諾的功能或意思
  - 幾個做法優劣相近，但事後很難改，例如介面、資料格式
- 這條覆寫要寫在 SDD 重申「只有四種情況會停」的每個地方：開頭的 Rulings 段、修正迴圈的 breaker、最終 review。只寫一處的話，controller 讀到最近的原文時會照原文做
- **角色分工**：
  - implementer 照 SDD 回報 `NEEDS_CONTEXT` 或 `BLOCKED` 給 controller，不直接問人
  - controller 判斷是不是要人決定，是的話寫問題 comment、在本文加 checklist、暫停這張 ticket
  - 並行時 coordinator 收到暫停的回報，發推播通知，派其他不受影響的 ticket。spec 層收尾時的問題由它寫在 spec issue
  - 只有一張 ticket 或小變更時，同一個 session 兼兩種角色
- **ticket 本文的〈待決問題〉節**：本文凍結的規則多一個例外，與狀態、依賴並列。這一節只放 checklist，每一行是問題的編號與標題，連到那則 comment
- **問題 comment**：一個問題一則，寫
  1. 在什麼情況下遇到什麼問題
  2. 現有的解法有哪些，或有什麼難處要人抉擇
- **回答**：人在對話裡貼 comment 連結回答。controller 先讀那則 comment 取回背景，再判斷要追問、開新的問題 comment，還是已經有結論。有結論時在那則 comment 的 `---` 分隔線下寫上決定與理由，再把本文那一行打勾。追問的過程留在對話裡
- **session 什麼時候停**：還有不受暫停影響的工作就繼續，沒有了才停下來，把所有還沒回答的待決問題一次列出來
- **不暫停的裁決**：ledger 的格式擴充成 `Ruling: <做法> — <考慮過的其他做法與不選的理由> — <後續要注意的事>`，由 `closing-a-plan` 寫進 ticket 的結案 comment，spec 層再彙整進 PR 的〈偏離〉

### 各 tracker 的操作

- problem-router 只描述抽象操作：開問題 comment 並取得連結、在 comment 後面寫答案、在本文的〈待決問題〉節加一行、把那一行打勾
- 各 tracker 的實際做法，包括連結格式，由 `setup-problem-router` 寫進 `docs/agents/issue-tracker.md` 新增的〈待決問題的操作〉一節。`setup-matt-pocock-skills` 不歸我們管，所以由 `setup-problem-router` 在它之後補
- `upgrade-problem-router` 的遷移項目新增這一節，已經初始化過的 repo 升級時補上

### 文件

- `codex-review.md`、`pausing.md` 是 skill 的一部分，manual 的 problem-router 頁、setup 頁、upgrade 頁跟著更新
- 依賴與升級矩陣的 manual 加上 Codex CLI，當作選用的外部工具，說明沒有它時 review 點照樣運作
- 決策理由在 [ADR 0001](../adr/0001-pause-the-ticket-not-the-session.md)，詞彙在根目錄的 `GLOSSARY.md`
- problem-router 調版本，`CHANGELOG.md` 照慣例寫一筆，`upgrade-problem-router` 的遷移項目寫上已初始化的 repo 要補什麼

### 測試的位置

- `tests/` 照 `plugins/<plugin>/skills/<skill>/` 對應成 `tests/<plugin>/<skill>/`，repo 層級的 `scripts/` 對應成 `tests/scripts/`。每一層都放空的 `__init__.py`，因為 `unittest discover` 不會進沒有它的資料夾，結果是安靜地少跑測試 (實測：沒有 `__init__.py` 時 `Ran 0 tests`)
- 現有五支測試照這個規則搬家，測試裡寫死的腳本路徑跟著改。完整測試套件的指令不變
- 測試共用的檔案 (例如假的 `codex`) 放在用到它的測試最近的共同上層：只有自己用就放自己旁邊，有 sibling 也要用就往上搬，只有 child 用就往下搬
- 這些規則寫在 `docs/agents/workflow.md` 新增的〈測試檔的位置〉一節，只屬於這個 repo，不寫進 problem-router skill

## Testing Decisions

- **好的測試**只從外部可觀察的行為驗證，不測內部函式怎麼切。期望值來自獨立的來源 (spike 實測到的輸出、手寫的劇本)，不用受測程式算出來
- **唯一的程式 seam：wrapper 的命令列介面。** 測試把 wrapper 當成一般指令執行，PATH 最前面放一支假的 `codex`，它照劇本輸出並記錄收到的參數。要涵蓋：
  - 沒裝、沒登入回報 `unavailable`，跑在 Codex 裡回報 `skipped inside-codex`
  - 只在 container 裡加 bypass 參數，host 上永遠不加
  - 每次都帶 CLAUDE.md 備用檔名，以及含 spec、plan 路徑的 `developer_instructions`
  - 撞到上限：50 分鐘內等到重置再試一次，超過或讀不到 `resetsAt` 回報 `skipped rate-limited`
  - 逾時回報 `skipped timeout`
  - 正常時原樣輸出 Codex 的文字
- 時間與 container 判斷這類環境因素，比照 `test_check_links.py` 的做法，import 模組後用 mock 替換，測試不真的等待
- 測試放在 `tests/problem-router/problem-router/`，假的 `codex` 放在它旁邊的 `fakes/`
- **前例**：`test_check_links.py` (import 腳本模組、mock `os.execv` 與 uv)，以及 env_setup 的 `tests/fakes/` (PATH 最前面放假的 tmux、screen)
- **skill 文字沒有單元測試**：`validate.py` 檢查連結與依賴表，`check-links.py` 檢查 manual。行為在 phase 2 驗證 (見 Further Notes)
- **測試搬家**：搬家前後各跑一次完整測試套件，測試數量必須相同，用來抓漏放 `__init__.py`
- **spec 層只跑一次的測試**：`docker_test.sh` 照跑。wrapper 是現有 skill 資料夾裡的檔案，不是新的 skill，所以 `install_test.sh` 的 skill 清單不用改

## Out of Scope

- env_setup 的改動：Codex sandbox 的 AppArmor profile (env_setup #34) 與讓 Codex 讀 `CLAUDE.md` 的設定 (env_setup #35) 已經另外處理
- phase 2「env_setup 改為從 marketplace 安裝」，以及 agf、acal 的任何改動
- pipeline 跑在 Codex 上時改用 Claude Code 做第二意見
- 開跑前預查 Codex 用量
- codex plugin 的 slash command 的移除，它們留給人手動使用
- 修改 superpowers、mattpocock-skills 的原文，所有改變都以 problem-router 覆寫的方式寫

## Further Notes

- **phase 2 的驗證方式**：在 agf、acal 各開一條新 branch，在新的 tmux window 開一個 Claude Code (sonnet) 跑 `upgrade-problem-router`，不告訴它 agent-skills 改了什麼，這樣才測得出遷移項目寫得夠不夠完整。`upgrade-problem-router` 在盤點表格那一步會問人，透過 tmux 的 `send-keys` 與 `capture-pane` 回答。跑完後派 review agent 檢查更新的內容：該做沒做的，或多做了但值得參考回來的，都回頭改 `upgrade-problem-router`。改完把 repo 還原，再跑一次，直到結果正確。我自己也在 tmux 裡，所以開關 window 都要明確指定 `<session>:<window>`
- **未驗證的假設**：判斷「跑在 Codex 裡」的環境變數、撞到上限時 `codex exec` 的結束碼與輸出、`rateLimitReachedType` 的值。前者在實作時實測，後兩者沒辦法刻意重現，wrapper 對它們採取寬鬆判斷，誤判的後果只是少一次 Codex review
- Codex 的輸出格式可能隨版本改變，wrapper 不解析它，所以格式改了也不會壞，只是 controller 讀到的文字不同

## Tickets

| ticket | 內容 | blocked by |
|---|---|---|
| #24 | tests 依 plugin 與 skill 分資料夾 | 無 |
| #25 | 暫停 ticket 與待決問題 | 無 |
| #26 | 各 tracker 的待決問題操作 | #25 |
| #27 | findings 分類與 reviewer 回報欄位 | #25 |
| #28 | Codex 加入 task review | #24、#27 |
| #29 | Codex 用量上限與逾時 | #28 |
| #30 | Codex 加入其他 review 點 | #28 |
| #31 | 比較做法 | #28 |

problem-router 的版本由第一張改到它的 ticket 調到 0.4.0 並新增 `CHANGELOG.md` 的段落，之後的 ticket 在同一段補一行。

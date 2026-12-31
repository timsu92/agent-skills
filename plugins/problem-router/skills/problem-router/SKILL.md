---
name: problem-router
description: Routes a task into the right skill and carries it from idea to PR, naming the overrides that apply along the way. Use when starting a feature, investigation, or bug; when asked to implement, finish or resume a ticket, issue or spec; when the user wants to change something a published spec already decided ("我想改…") or says to pause ("先暫停"); when sizing work after grilling; when choosing among wayfinder, grill-with-docs, to-spec, to-tickets, or implement; and before opening a PR for such work.
---

# Problem Router

把一件工作送進正確的 skill，並指出這條 pipeline 上原始的 skill 不適用而被覆寫的地方。

## 先讀 repo 的事實

這支 skill 只講流程。專案專屬的事實住在 `docs/agents/workflow.md`：測試指令、長期主線、要遮蔽的機敏欄位、檔名慣例、既有文件政策。**那份檔案的規則覆寫本 skill。** 它不存在時，本 skill 單獨成立。

一併存在的 stock 組態：`docs/agents/issue-tracker.md`（issue 怎麼開、怎麼關）、`docs/agents/triage-labels.md`、`docs/agents/domain.md`（`GLOSSARY.md` 與 ADR 在哪）、`docs/agents/manual.md`（manual 怎麼寫）。

這幾份缺了任何一份 (沒有 manual 的 repo 不用有 `manual.md`)，或 tracker 上還沒有 triage、`wayfinder:*` 與種類標籤時，請使用者跑 `/problem-router:setup-problem-router`，它會盤點缺什麼並補齊。`docs/agents/workflow.md` 的[版本記錄](../upgrade-problem-router/version-record.md)比 plugin 現在的版本舊，或根本沒有版本記錄時，提醒使用者跑 `/problem-router:upgrade-problem-router`，然後照常繼續，只有接著做 0.5.0 以前開始的工作時要先等他決定，見下面的分岔。

## 名稱

**skill 一律寫全名**：`mattpocock-skills:code-review`、`superpowers:test-driven-development`。好幾支外掛都有同名的 skill，短名會叫錯。

**`pstack:<名稱>`** 的 skill 大多鎖成只有人能叫用，Skill 工具會拒絕，所以查出 pstack 的安裝路徑，讀 `skills/<名稱>/SKILL.md` 照做。路徑怎麼查見 [progress-file.md](progress-file.md)〈用 pstack 的 `log.sh` 寫，先找出它裝在哪裡〉。

**組**：會改到同一個狀態或同一批函式的 ticket 分在同一組，由一個 **owner** 負責，做完開一個 PR。一份 spec 有一組或好幾組。

**integration branch**：一組 ticket 一條。從長期主線分出來，這一組的每張 ticket 做完 merge 回它，最後從它開 PR。

**長期主線**：repo 自己的長期分支，例如整個重寫共用的那條，不一定是 default branch。它不叫 integration branch。

## 回答使用者：講用起來的差別，直接說同不同意

回答問題、說明一個改動的影響、寫待決問題的 comment，都照這樣：

- **講他看到的效果**：改之前他做什麼會看到什麼，改之後變成什麼
- **他提看法或提議時，明說同意、部分同意或不同意，以及原因**
- **給他審的是行為**：要寫進 spec 或 ticket 的句子是給總機與 owner 記需求用的，不拿給他審，本來就是他看得懂的那種 (例如 user story) 除外

## Step 1：分岔

| 這件事的形狀 | 去哪 |
|---|---|
| spec 發出去之後或小變更做到一半，使用者想改掉已經決定的事，例如「我想改…」「不要 X 了，改成 Y」 | [changing-decisions.md](changing-decisions.md) |
| 使用者說先暫停、停一下，沒有要改東西。暫停之後他說繼續也是，但是中間壓縮過或換了 session 的看「做到一半的工作」那兩列 | [main-session.md](main-session.md)〈使用者叫停：都停好了才回報，他說繼續之前不派新的工作〉 |
| 做到一半的工作，包括壓縮或換 session 之後他說繼續，主 checkout 的 `.problem-router/owners/` 有這份 spec 的指示 (進度檔有 `convert` 而還沒 `closed` 的看「0.5.0 以前」那一列) | [main-session.md](main-session.md)〈壓縮之後或換 session：先認出自己是總機還是 owner〉 |
| 做到一半的工作，主 checkout 的 `.problem-router/owners/` 沒有這份 spec 的指示，而 `.problem-router/progress/` 有這份工作的進度檔 (進度檔有 `convert` 而還沒 `closed` 的看「0.5.0 以前」那一列) | [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉 |
| 0.5.0 以前開始的工作：轉換到一半，或沒有進度檔而本機或遠端 (先 `git fetch`) 已經有這份工作的 ticket branch 或 integration branch，或 spec issue 本文只有摘要、全文在 repo 的檔案裡 (升級過的 `docs/agents/workflow.md` 還規定 spec 存成檔案的不算) | 先照 [resume-old-work.md](../upgrade-problem-router/resume-old-work.md) 轉換，不然 review 只看得到 spec 的摘要，ledger 裡的裁決與暫停也沒有人知道 |
| tracker 上已經有寫好的 ticket，要把它做完 | 照 [ticket-layer.md](ticket-layer.md) 的七步做，再接 [spec-layer.md](spec-layer.md)〈收尾〉開 PR。底下有好幾張 ticket 的 spec 從 [spec-layer.md](spec-layer.md)〈授權〉開始。底下沒有 ticket、也沒貼 `ticket` 的 spec 還沒走完 spec 層，從它的〈架構〉開始，寫好了就接下一步 |
| 壞了、報錯、變慢 | [debugging.md](debugging.md) |
| manual 長大了一截，或某頁看起來過期了 | `problem-router:linting-a-manual` |
| 霧很大：要好幾份 spec，或還看不到終點 | [clarify.md](clarify.md)〈`/mattpocock-skills:wayfinder`〉 |
| 其他 | [clarify.md](clarify.md) 從第 1 步走 |

`wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`、`implement` 這幾支 mattpocock-skills 只有人打得動。流程走到它們時停下來，給使用者可以直接貼上的完整一行，連這條流程的覆寫一起寫進去，等人執行。每一行都寫在用到它的那一步，`<…>` 先換成實際的內容再給。

## 尺寸

釐清層結束時，也就是 [clarify.md](clarify.md) 第 5 步的完成判準達到時，挑一個尺寸，用白話講出來。人可以推翻。

| 尺寸 | 描述住在哪 | 接下來 |
|---|---|---|
| 一兩處，當場講得清 | 請求本身 | 直接做 |
| 小變更 | 對話，再寫成一張 issue | 走下面的〈小變更〉 |
| 一份 spec、一張 ticket | spec | `/mattpocock-skills:to-spec`，跳過 `to-tickets`，spec issue 本身就是 ticket |
| 一份 spec、一組 ticket | spec 與 tickets | 完整的 spec 層加 ticket 層，主 session 當 owner |
| 一份 spec、好幾組 ticket | spec 與 tickets | 每一組照「一份 spec、一組 ticket」那一列走，各有自己的 owner、integration branch、進度檔與 PR。主 session 照 [main-session.md](main-session.md) 當總機 |
| 好幾份 spec | wayfinder 的 map | 每份 spec 各自照「一份 spec」開頭的那三列走 |

做到一半發現變大了，停下來說出來，往上換一級。

### 小變更

小變更是一張沒有 spec 的 ticket，照 [ticket-layer.md](ticket-layer.md) 的七步走，包括它的〈一組只有一張 ticket 時，ticket 的 branch 兼當 integration branch〉。不同的只有誰寫程式，因為改動小，由主 session 自己寫：

1. 照 `docs/agents/issue-tracker.md` 開一張 issue，寫下對話裡核准的描述，照〈種類標籤〉貼 `ticket`。前提剛在對話裡確認過，所以第 1 步只要看程式現在的樣子
2. 做第 2 步，開 worktree、列出單位
3. 第 3 步改成請使用者打這一行：

   ```
   /mattpocock-skills:implement <issue 編號>，在 <worktree 路徑> 做，照 problem-router 的 ticket-layer.md〈實作者的規則〉，每個單位做完就 commit，最後不跑 code-review，接著做 problem-router〈小變更〉的第 4 點
   ```

   修的是已經 merge 的組、問題也查證過時，不等使用者打。那支 skill 只有使用者叫得動，所以主 session 直接照 [ticket-layer.md](ticket-layer.md)〈實作者的規則〉寫

4. 接著做第 4 步到第 7 步，再照 [spec-layer.md](spec-layer.md)〈收尾〉開 PR

## 種類標籤

triage 標籤說的是接下來輪到誰，種類標籤說的是這張 issue 是什麼，在 tracker 上篩選 spec 或 ticket 時靠後者。開 issue 的那一步就貼上：

- **`spec`**：`/mattpocock-skills:to-spec` 開的 issue
- **`ticket`**：`/mattpocock-skills:to-tickets` 開的 issue，以及〈小變更〉的 issue，因為它一樣要實作，只是沒有 spec
- **兩個都貼**：一份 spec 只有一張 ticket 時，spec issue 本身就是那張 ticket，所以在跳過 `/mattpocock-skills:to-tickets` 的那一步替它補貼 `ticket`
- **只貼 `wayfinder:*`**：`/mattpocock-skills:wayfinder` 的 map 與子票，因為那是探索，不是 spec，也不用實作

## 三層

```
釐清層 ── 一件事一次
  讀懂程式與歷史 → /mattpocock-skills:grill-with-docs → 實測依賴的外部行為
  看不到終點時改走 /mattpocock-skills:wayfinder
          │ 尺寸表
spec 層 ── 一份 spec 一次
  開工對帳 → /mattpocock-skills:to-spec → 架構 → 要先問的他同意 → /mattpocock-skills:to-tickets → 授權
          │ 分成一組或好幾組，每一組一條 integration branch、一個 PR
ticket 層 ── owner 帶每一張 ticket 走七步
  1 讀 ticket 與每一則留言，檢查前提 → 2 worktree 與單位 → 3 派實作者 → 4 清理
  → 5 reviewer 加 Codex → 6 併入最新內容並測試 → 7 收尾，通知其他 ticket
          │ 這一組的 ticket 都做完
收尾 ── 一組一次
  併入最新內容 → 審整個 PR → 沒寫過的 agent 驗收 → 開 PR → 通知 → 使用者 merge → 關 issue
  有好幾組時，每一組都驗收過之後，把整份 spec 合起來再驗收一次
```

走到哪一層，讀那一層的檔案：

- **釐清層**：[clarify.md](clarify.md)。什麼事不問使用者、prototype 怎麼做、ADR 被取代時怎麼辦也在那裡
- **spec 層與收尾**：[spec-layer.md](spec-layer.md)。spec 寫什麼、架構怎麼定、ticket 怎麼切、好幾組之間怎麼等也在那裡
- **ticket 層**：[ticket-layer.md](ticket-layer.md)。它取代 superpowers 裡寫計畫、照計畫派工與收尾分支的那幾支 skill，所以不另外寫計畫檔
- **驗收與 PR**：[acceptance.md](acceptance.md)。整個 PR 怎麼審、誰驗收、PR 怎麼寫、什麼時候通知使用者、他問起時怎麼介紹、過夜的工作做到哪裡
- **做到哪裡**：[progress-file.md](progress-file.md)。每一步都記在進度檔，壓縮或換 session 之後從它接著做
- **好幾組 ticket**：主 session 讀 [main-session.md](main-session.md)，它是總機。owner 讀 [owners.md](owners.md)，傳訊息的規則與訊息送不到怎麼辦也在那裡
- **派 Claude 以外的模型回答問題或改檔案**：[external-models.md](external-models.md)。問題檔怎麼寫、派的時候給哪幾項、回來怎麼看
- **遇到要人決定的事**：[pausing.md](pausing.md)

## 文件之間的連結是單向的

```
spec     ──→ manual 章節 + ADR
ticket   ──→ ADR（主）+ manual 章節（次）
manual   ──→ ADR + 規範原文 + 其他 manual
ADR      ──→ ticket、spec（證據來源）
```

ticket 與 ADR 的內文都凍結，ADR 只有指到被取代的 ADR 的連結可以換。spec 做完之後也凍結，做完之前由主 session 更新。manual 持續修訂。凍結的指向活的，讀者跟過去看到的永遠是現況。manual 的連結只往 ADR 與規範走，這樣它不會累積一堆指向舊決策的線。

ticket 與 spec issue 的**狀態、依賴與〈待決問題〉節**是活的，ticket 的〈會改的檔案〉也是。frontier 由「blocker 都已解開」算出來，而暫停的 ticket 靠〈待決問題〉裡還沒打勾的那一行辨認，見 [pausing.md](pausing.md)〈暫停的 ticket 在 tracker 上〉。ticket 要補充時留 comment，內文不動。

## manual 的原則

manual 是給人讀的 top-down 說明書，用多個 md 檔、以資料夾分類。**元件頁**的骨架：

1. **Introduction**：這個元件在整體裡的位置
2. **Problem**：它要解決什麼
3. **Related work**：其他做法、標準怎麼規定、我們偏離在哪
4. **Method**：設計與實作細節

Method 段落用小標題切細，讓 spec 與 ticket 能連到精確的錨點。取捨的完整理由寫進 ADR，manual 在該處引用它一句，敘事就不會被長篇理由打斷。

元件由幾個大到各自值得一節的子模組組成時，Method 以子模組分節。每節先用一兩句話點出它負責頁首 Problem 的哪幾項，再說它怎麼做，最後總結它解決了什麼。子模組小到幾句話就講完時，直接寫做法，否則頭尾那兩句只是在重複。

**從寫第一段起就照 [單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md) 寫**：前者管擺放、內容與連結，例如每一層只寫這一層決定的事、規範性的說法附來源，後者管讀不讀得懂。這兩份就是 `problem-router:linting-a-manual` 檢查時用的判準，等 lint 才改，讀者已經卡過一次了。

介面、流程、跨元件主題各有自己的骨架，套這四段會逼出空章節。

頁型、骨架、資料夾怎麼切，見 `docs/agents/manual.md`。

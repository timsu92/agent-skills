---
name: problem-router
description: Routes a task into the right skill and names the overrides that apply along the way. Use when starting a feature, investigation, or bug; when sizing work after grilling; when choosing among wayfinder, grill-with-docs, to-spec, to-tickets, implement, writing-plans, or subagent-driven-development; and before writing a spec, a plan's test steps, a branch's closing sequence, or a spec's PR.
---

# Problem Router

把一件工作送進正確的 skill，並指出這條 pipeline 上原始的 skill 不適用而被覆寫的地方。

## 先讀 repo 的事實

這支 skill 只講流程。專案專屬的事實住在 `docs/agents/workflow.md`：測試指令、長期主線、要遮蔽的機敏欄位、檔名慣例、既有文件政策。**那份檔案的規則覆寫本 skill。** 它不存在時，本 skill 單獨成立。

一併存在的 stock 組態：`docs/agents/issue-tracker.md`（issue 怎麼開、怎麼關）、`docs/agents/triage-labels.md`、`docs/agents/domain.md`（`GLOSSARY.md` 與 ADR 在哪）、`docs/agents/manual.md`（manual 怎麼寫）。

這幾份缺了任何一份，或 tracker 上還沒有 triage、`wayfinder:*` 與種類標籤時，請使用者跑 `/problem-router:setup-problem-router`，它會盤點缺什麼並補齊。`docs/agents/workflow.md` 的[版本記錄](../upgrade-problem-router/version-record.md)比 plugin 現在的版本舊，或根本沒有版本記錄時，提醒使用者跑 `/problem-router:upgrade-problem-router`，然後照常繼續。

## 名稱

**skill 一律寫全名**：`mattpocock-skills:code-review`、`superpowers:writing-plans`。好幾支外掛都有同名的 skill，短名會叫錯。

**integration branch** 照 `mattpocock-skills:implement-spec` 的用法，指**一份 spec 的整合分支**：從長期主線分出來，spec 底下的每張 ticket 做完 merge 回它。repo 自己的長期分支（例如整個重寫共用的那條）叫**長期主線**，不叫 integration branch。

## Step 1：分岔

| 這件事的形狀 | 去哪 |
|---|---|
| 壞了、報錯、變慢 | [debugging.md](debugging.md) |
| manual 長大了一截，或某頁看起來過期了 | `problem-router:linting-a-manual` |
| 霧很大：要好幾份 spec，或還看不到終點 | `/mattpocock-skills:wayfinder` |
| 其他 | `/mattpocock-skills:grill-with-docs`，結束後照下面的尺寸表分流 |

`wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`、`implement` 這幾支 mattpocock-skills 只有人打得動。判斷結果落在它們時，說出要打哪一支的全名，等人執行。

## 尺寸

釐清層結束時（grilling 的 frontier 清空、人確認了共識），挑一個尺寸，用白話講出來。人可以推翻。

| 尺寸 | 描述住在哪 | 接下來 |
|---|---|---|
| 一兩處，當場講得清 | 請求本身 | 直接做 |
| 小變更 | 對話 | 走下面的〈小變更〉 |
| 一份 spec、一張 ticket | spec 檔 | `/mattpocock-skills:to-spec`，跳過 `to-tickets`，spec 層與 ticket 層疊成一層 |
| 一份 spec、多張 ticket | spec 檔與 tickets | 完整的 spec 層加 ticket 層 |
| 好幾份 spec | wayfinder 的 map | 每份 spec 各自走上面那一列 |

做到一半發現變大了，停下來說出來，往上換一級。

### 小變更

1. 照 `docs/agents/issue-tracker.md` 開一張 issue，寫下對話裡核准的描述，照〈種類標籤〉貼 `ticket`。`mattpocock-skills:code-review` 的 Spec 軸靠它回溯
2. 先照 [codex-review.md](codex-review.md)〈開工檢查〉檢查 Codex，再從長期主線開一個 worktree，做法見 [ticket-layer.md](ticket-layer.md)〈Worktree〉
3. 請人打 `/mattpocock-skills:implement` 並帶上 issue 編號。它最後的 `mattpocock-skills:code-review` 跑之前先把做完的改動 commit，因為 Standards 與 Spec 看的是已 commit 的三點 diff，Codex 的 `--base` 與 re-review 的 `FIX_BASE` 也都以 commit 為準。這次 review 照 [spec-layer.md](spec-layer.md)〈收尾〉第 1 步多張 ticket 時的做法跑，也就是同時派 Standards、Spec 與 Codex，分類之後照 `findings 一次處理`，再照 `spec 層 review 的紀錄` 記下沒修的東西，這則紀錄不論 review 報了什麼都要貼。Codex 用 [codex-review.md](codex-review.md)〈最終 review 與 code-review〉的小變更那一列。套用時 spec issue 換成這張 issue，`spec-<spec issue 編號>` 開頭的檔名換成 `issue-<n>` (`<n>` 是這張 issue 的編號)，標題換成 `## 小變更 review 的紀錄`
4. 改到 manual 描述的行為時，在同一條 branch 更新那幾節 manual
5. `superpowers:finishing-a-development-branch` 開 PR (tracker 是本地 markdown 時照 [spec-layer.md](spec-layer.md)〈收尾〉第 3 步建 PR 檔)，body 帶 `Closes #N` (issue 不在同一個 repo、或 tracker 是本地 markdown 時照 [spec-layer.md](spec-layer.md)〈引用 issue〉)，Summary 之後加一節 `## 沒有修的 findings`，列紀錄裡的 `Ruling:` (不取每次比較的那一行)、誤報與沒修的其他 Minor，一條一行，指向 `## 小變更 review 的紀錄` 那則 comment，沒有就寫「無」。小變更沒有〈偏離〉，所以裁決也列在這裡。PR 開了之後才修掉其中一條時，照 [spec-layer.md](spec-layer.md)〈收尾〉第 3 步〈沒有修的 findings〉的做法標記，追加的其他內容照同一步的〈額外的項目〉寫。issue 照 [spec-layer.md](spec-layer.md)〈關 issue〉關掉

結束小變更的報告照 [codex-review.md](codex-review.md)〈沒有 sandbox 時的通知〉，`## 小變更 review 的紀錄` 有那一句就說一次。

做的過程中遇到要人決定的事，照 [pausing.md](pausing.md) 暫停，問題寫在步驟 1 開的那張 issue 上。新的 session 接手做到一半的小變更時，先照 [codex-review.md](codex-review.md)〈開工檢查〉檢查 Codex，再從上次停下的那一步接著做。

## 種類標籤

triage 標籤說的是接下來輪到誰，種類標籤說的是這張 issue 是什麼，在 tracker 上篩選 spec 或 ticket 時靠後者。開 issue 的那一步就貼上：

- **`spec`**：`/mattpocock-skills:to-spec` 開的 issue
- **`ticket`**：`/mattpocock-skills:to-tickets` 開的 issue，以及〈小變更〉的 issue，因為它是一個要實作的單位，只是沒有 spec
- **兩個都貼**：一份 spec 只有一張 ticket、兩層疊成一層時，spec issue 本身就是那張 ticket，所以在跳過 `/mattpocock-skills:to-tickets` 的那一步替它補貼 `ticket`
- **只貼 `wayfinder:*`**：`/mattpocock-skills:wayfinder` 的 map 與子票，因為那是探索，不是 spec 或要實作的單位

## 三層

```
釐清層 ── 一件事一次
  /mattpocock-skills:wayfinder、/mattpocock-skills:grill-with-docs
          │ 尺寸表
spec 層 ── 一份 spec 一條 integration branch，多份 spec 可同時進行
  開工對帳 → /mattpocock-skills:to-spec → /mattpocock-skills:to-tickets → 授權 → 開 integration branch
      ┌─ ticket 層：依 frontier，互不搶資源時並行 ─────────────────────────────────────┐
      │ worktree → superpowers:writing-plans → superpowers:subagent-driven-development │
      │ → problem-router:closing-a-plan（含回寫 tracker）                              │
      │ → superpowers:finishing-a-development-branch：merge 回 integration branch      │
      └────────────────────────────────────────────────────────────────────────────────┘
  mattpocock-skills:code-review → spec 層的測試 → finishing 開 PR → 關 spec issue
```

走到哪一層，讀那一層的檔案：

- **釐清層**：[clarify.md](clarify.md)。grilling 過程中的 spike、prototype、visual companion 也在那裡
- **spec 層**：[spec-layer.md](spec-layer.md)。spec 的主體是檔案，測試位置在這裡定案並要人點頭，收尾的 PR 怎麼寫也在那裡
- **ticket 層**：[ticket-layer.md](ticket-layer.md)。plan 只寫實作者自己做不了的決定，測試步驟寫測試規格

**spec 層與 ticket 層遇到要人決定的事**：讀 [pausing.md](pausing.md)。

**一張 ticket 時兩層疊成一層。** 不開 integration branch，ticket 分支直接從長期主線分出來。兩個檔案的步驟都照做，順序是 SDD 的 task 迴圈、合成的 review、`problem-router:closing-a-plan`、spec 層的測試、`superpowers:finishing-a-development-branch` 開 PR。合成的 review 把 SDD 的最終 review 與 `mattpocock-skills:code-review` 併成一次，SDD 的最終 reviewer、Standards、Spec 與 Codex 四路平行，一次 fix dispatch、一次 re-review，做法見 [spec-layer.md](spec-layer.md)〈收尾〉。`problem-router:closing-a-plan` 排在它之後，看到的才是修完的程式碼，而 ticket 層與 spec 層的兩次 finishing 合成這一次。

## 文件之間的連結是單向的

```
spec / plan  ──→ manual 章節 + ADR
ticket       ──→ ADR（主）+ manual 章節（次）
manual       ──→ ADR + 規範原文 + 其他 manual
ADR          ──→ ticket、spike（證據來源）
```

spec、plan、ticket、ADR、spike 的內文都凍結，manual 持續修訂。凍結的指向活的，讀者跟過去看到的永遠是現況。manual 的連結只往 ADR 與規範走，這樣它不會累積一堆指向舊決策的線。

ticket 與 spec issue 的**狀態、依賴與〈待決問題〉節**是活的。frontier 由「blocker 都已關閉」算出來，而暫停的 ticket 靠〈待決問題〉裡還沒打勾的那一行辨認，見 [pausing.md](pausing.md)〈暫停的 ticket 在 tracker 上〉。ticket 要補充時留 comment，內文不動。

## manual 的原則

manual 是給人讀的 top-down 說明書，用多個 md 檔、以資料夾分類。**元件頁**的骨架：

1. **Introduction**：這個元件在整體裡的位置
2. **Problem**：它要解決什麼
3. **Related work**：其他做法、標準怎麼規定、我們偏離在哪
4. **Method**：設計與實作細節

Method 段落用小標題切細，讓 spec 與 plan 能連到精確的錨點。取捨的完整理由寫進 ADR，manual 在該處引用它一句，敘事就不會被長篇理由打斷。

元件由幾個大到各自值得一節的子模組組成時，Method 以子模組分節。每節先用一兩句話點出它負責頁首 Problem 的哪幾項，再說它怎麼做，最後總結它解決了什麼。子模組小到幾句話就講完時，直接寫做法，否則頭尾那兩句只是在重複。

**從寫第一段起就照 [單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md) 寫**：前者管擺放、內容與連結，例如每一層只寫這一層決定的事、規範性的說法附來源，後者管讀不讀得懂。這兩份就是 `problem-router:linting-a-manual` 檢查時用的判準，等 lint 才改，讀者已經卡過一次了。

介面、流程、跨元件主題各有自己的骨架，套這四段會逼出空章節。

頁型、骨架、資料夾怎麼切，見 `docs/agents/manual.md`。

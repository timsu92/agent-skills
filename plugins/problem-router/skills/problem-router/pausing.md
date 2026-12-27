# 暫停：需要人決定時，停的是 ticket

`superpowers:subagent-driven-development` (下面簡稱 SDD) 只在四種情況停下來問人，其餘都由 controller 裁決後繼續做。這份檔案在它之上加一條，也就是遇到那四種情況，或遇到真的要人決定的事，**暫停那張 ticket**，session 照樣做其他不受影響的工作。

## 什麼會暫停

暫停的條件有兩類：

- SDD 的四種停止情況：不可逆或破壞性的操作、安全敏感的操作、worktree 外需要先問的副作用 (merge、push 到共用分支、publish)、plan 壞到每條路都是猜
- 真的要人決定的事

要人決定的事先排除三種，那三種由 controller 裁決：

- 再想一下答案就很明顯
- 有一個做法明顯較好
- 副作用不大

排除之後，下面三種才是要人決定的：

- 事實之間互相衝突 (標準、第三方實作、spec)，而且沒有明顯該以誰為準
- 會改變 spec 承諾的功能或意思
- 幾個做法優劣相近，但事後很難改，例如介面、資料格式

spec 層的授權已經回答過的事 (例如 merge 回 integration branch) 不再暫停。

## 覆寫 SDD 的三個地方

SDD 在三處重申「只有四種情況會停」，controller 照最近的原文行動，所以三處都覆寫。這三處原文說停下來問人的地方，一律改成照這份檔案暫停那張 ticket，停的條件是〈什麼會暫停〉：

- `SKILL.md` 〈Rulings, not stalls〉列完四種情況之後的那句停下來問人
- `references/fix-loop.md` 〈The breaker〉裡 plan defect 那一項的最後一句，把停下來限定在 plan 壞到每條路都是猜
- `references/final-review.md` 說只有 SKILL.md 開頭那四件事會讓你停的那一句

## 角色

- **implementer**：照 SDD 回報 `NEEDS_CONTEXT` 或 `BLOCKED` 給 controller，不直接問人。只有 controller 判斷過的問題才會到人那裡
- **controller**：判斷這是不是要人決定的事。是的話寫問題 comment、在本文的〈待決問題〉加一行、在 ledger 寫一行 `Task <N>: paused — Q<k> <comment 連結>`、暫停這張 ticket
- **coordinator** (並行時)：收到暫停的回報，harness 有推播工具時發推播通知，然後派其他不受影響的 ticket。spec 層冒出的問題由它寫在 spec issue 上，因為那時沒有 ticket 可放，寫的時候 harness 有推播工具也發推播通知
- **一個 session 兼任**：一次一張、只有一張 ticket 或小變更時，同一個 session 同時是 controller 與 coordinator，兩邊的事都由它做，推播通知也由它發

## 暫停的 ticket 在 tracker 上

暫停的 ticket 保持開著，worktree 與 ledger 都留著，本文的〈待決問題〉有一行還沒打勾。

壓縮之後或在新的 session 裡，靠讀〈待決問題〉判斷哪張 ticket 暫停了，不靠記憶。

spec issue 的本文也有同樣的〈待決問題〉節。那裡有一行沒打勾，就是 spec 層暫停了，spec 層不往下一步走。

## 待決問題

**本文的〈待決問題〉節**：ticket 本文凍結，這一節是例外，與狀態、依賴並列。只放 checklist，每一行是問題的編號與標題，連到那則 comment：

```markdown
## 待決問題

- [ ] Q1 [<問題標題>](<comment 連結>)
```

**問題 comment**：一個問題一則，寫兩件事：

1. 在什麼情況下遇到什麼問題
2. 現有的解法有哪些，或有什麼難處要人抉擇

寫在 spec issue 上的問題用同一套格式，〈待決問題〉節也放在 spec issue 的本文。

## 回答

人在對話裡貼 comment 連結回答。

1. controller 先讀那則 comment 取回背景
2. 判斷接下來是哪一種：追問 (過程留在對話裡)、開新的問題 comment、已經有結論。開新的問題 comment 時，原本那一行打勾並註明由新的一題接手，再加新的一行，ticket 才不會一直暫停
3. 只有在有結論時，才在那則 comment 的 `---` 分隔線下寫上決定與理由，再把本文那一行打勾

回答不清楚時追問，照錯的意思做下去比多問一句貴。

一張 ticket 的〈待決問題〉全部打勾之後，它回到 frontier，在原本的 worktree 照 ledger 的 `paused` 那一行，從暫停的那一步接著做，帶著這個決定。

## session 什麼時候停

還有不受暫停影響的工作時，session 繼續做。沒有任何能做的工作時，才停下來，把所有還沒回答的待決問題一次列出來。

## 不暫停的裁決

不是要人決定的事，controller 自己裁決，記進 ledger，格式是：

```
Ruling: <做法> — <考慮過的其他做法與不選的理由> — <後續要注意的事>
```

三段都要填，這個格式取代 SDD 原本的三段。fix-loop 的 `Task <N>: parked` 與 `Task <N>: Ruling` 那幾行，`Ruling:` 後面的部分也用這三段。裁決的去向：

- `problem-router:closing-a-ticket` 把它們寫進 ticket 的結案 comment，有 ADR 記錄的連到 ADR
- spec 層把每張 ticket 結案 comment 裡的裁決，與 spec 層紀錄 (`## spec 層 review 的紀錄`) 裡自己的 `Ruling:`，彙整進 PR 的〈偏離〉
- 小變更沒有 ledger，code-review 的 `Ruling:` 記在 `## 小變更 review 的紀錄`，再列進 PR 的 `## 沒有修的 findings`
- 給使用者的回報帶同樣三段，有 ADR 時指向 ADR

## tracker 操作

問題寫在 tracker 上，這份檔案只用四個抽象操作：

- 開問題 comment 並取得連結
- 在 comment 後面寫答案
- 在本文的〈待決問題〉節加一行
- 把那一行打勾

各 tracker 的指令與連結格式在 `docs/agents/issue-tracker.md` 的〈待決問題的操作〉。那一節不存在時，請使用者跑 `/problem-router:upgrade-problem-router`。

# agent-skills

這個 repo 發布的 skill 怎麼把一件工作從釐清、spec、ticket 走到 PR，以及沿途誰負責什麼。

## 角色

**controller**:
執行一份 plan 的那個 session，派出 implementer 與 reviewer、讀它們的回報、做裁決。
_Avoid_: 主 agent、orchestrator

**coordinator**:
一份 spec 有好幾張 ticket 並行時，開這份 spec 的那個 session，負責派票、查 frontier 與 spec 層的收尾，自己不跑 ticket 層。
_Avoid_: 主 controller、dispatcher

## review

**review 點**:
流程裡固定會做一次 review 的位置，共有四個：ticket 層的 task review、ticket 層最終 review、spec 層的 code-review，以及小變更的 code-review。修正之後只看修正範圍的 re-review 不算另一個 review 點，它是所屬 review 點修正之後的那一次，視情況讓 Codex 加入。
_Avoid_: review 階段、checkpoint

**finding**:
一個 reviewer 回報的一個問題，帶位置與嚴重度。
_Avoid_: issue (會和 tracker 上的 issue 混淆)、comment

## 等人

**暫停**:
一張 ticket 因為等人決定而停止推進的狀態。暫停的對象是 ticket，session 照樣做其他工作。
_Avoid_: 卡住、blocked (那是 ticket 之間的依賴)

**待決問題**:
讓一張 ticket 暫停、只有人能回答的一個問題，在 tracker 上各自有一則 comment，並列在 ticket 本文的〈待決問題〉節。
_Avoid_: open question、TODO

**裁決**:
controller 不問人、自己做的決定，記在 ledger 裡，回報時連同考慮過的其他做法一起呈現。
_Avoid_: 暫定答案

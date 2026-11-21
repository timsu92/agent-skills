# agent-skills

這個 repo 發布的 skill 怎麼把一件工作從釐清、spec、ticket 走到 PR，以及沿途誰負責什麼。

## 分支與改動

**長期主線**:
repo 自己長期存在的分支，每份 spec 的 integration branch 與每個小變更都從它分出來，最後回到它。
_Avoid_: main、default branch (長期主線不一定是 default branch)

**integration branch**:
一份 spec 的整合分支，從長期主線分出來，spec 底下的每張 ticket 做完 merge 回它。只有一張 ticket 的 spec 不開。
_Avoid_: 用它稱呼長期主線、feature branch

**小變更**:
不寫 spec、只開一張 issue 的改動，描述住在核准它的對話裡，做完開一個 PR。
_Avoid_: hotfix、小修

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
controller 不問人、自己做的決定，記在 ledger 裡。沒有 ledger 的 spec 層與小變更，記在那一層 review 紀錄的 comment。回報時連同考慮過的其他做法一起呈現。
_Avoid_: 暫定答案

## 升級

**版本記錄**:
repo 記下的、上次設定或升級時的 problem-router 版本，決定升級時要看哪幾個版本的遷移項目。
_Avoid_: 版本號 (那是 plugin 自己的版本)

**遷移項目**:
某個版本要已經設定過的 repo 配合的一項改動，寫成怎麼偵測與偵測到之後要改什麼兩條。同一個版本可以有好幾項，每一項各自偵測、各自修改。
_Avoid_: 部分、遷移步驟

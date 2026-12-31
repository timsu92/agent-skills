# agent-skills

這個 repo 發布的 skill 怎麼把一件工作從釐清、spec、ticket 走到 PR，以及沿途誰負責什麼。

## 分支與工作尺寸

**長期主線**:
repo 自己長期存在的分支，所有工作最後都回到它，不一定是 default branch。
_Avoid_: main、default branch

**組**:
會改到同一個狀態或同一批函式的 ticket，由一個 owner 負責，共用一條 integration branch，做完開一個 PR。一份 spec 有一組或好幾組。
_Avoid_: 批次、milestone

**integration branch**:
一組 ticket 的整合分支，從長期主線分出來，這一組的每張 ticket 做完 merge 回它，最後從它開 PR。
_Avoid_: 用它稱呼長期主線、feature branch

**骨架**:
一組裡最先做的那張 ticket，做出這一組共用的函式並接上真的呼叫者，後面的 ticket 都接在它上面。
_Avoid_: prototype (那是用完就丟的)、stub

**小變更**:
不寫 spec、只開一張 issue 的改動，描述住在核准它的對話裡，做完開一個 PR。
_Avoid_: hotfix、小修

## spec 與 ticket

**spec**:
一次要做的事的完整描述，全文就是 tracker 上一張貼了 `spec` 的 issue 的本文，底下切成一張或好幾張 ticket。
_Avoid_: spec 檔、PRD

**架構**:
spec 的一節，在切 ticket 之前定案，寫模組與介面、每個狀態由誰負責、共用的資料形狀與會改的檔案。ticket 照它分組，測試從它列的公開介面切入。
_Avoid_: 設計文件、plan

**會改的檔案**:
ticket 本文的一節，列出這張會改哪些檔案的哪一部分，讓人在開工前看得出兩組會不會撞在一起。ticket 的本文凍結，這一節由 owner 隨時更新。
_Avoid_: 影響範圍 (那是 PR 的一節，寫 diff 以外可能跟著變的地方)

## 角色

**主 session**:
現在跟使用者對話、負責一份 spec 的那個 session，也是唯一會改 spec 的。原本的不在時由接手的擔任，一次只有一個。只有一組 ticket 時它是 owner，有好幾組時它是總機，開不了 owner 時 (例如不在 tmux 裡或跑在 Codex) 由它自己一組一組帶。
_Avoid_: 主 agent、coordinator

**owner**:
負責一組 ticket 的 session，派出實作者與 reviewer、讀它們的回報、做裁決，自己不寫程式 (小變更例外，由主 session 自己寫)。只有一組時，就是跟使用者討論的那個 session。
_Avoid_: 主 agent、orchestrator

**總機**:
有好幾組 ticket 時，跟使用者討論、一個接一個開出各個 owner 的那個 session，決定什麼時候開哪一組，回答 owner 決定不了的事，自己不帶組。
_Avoid_: dispatcher、主 owner

**在做事**:
owner 的 window 開著，而且沒有停著。同時在做事的有上限，總機靠它決定能不能開下一組。
_Avoid_: 開著 (window 開著的 owner 可能停著)

**停著**:
owner 和它派出去的都沒有事可做，也不是在等總機。被使用者叫停的也算。之後有了也要等總機或使用者叫。回答總機的問題與評估改法不算做事，停著的照樣停著。它只說有沒有在做事，使用者讓不讓它做看叫停期間。
_Avoid_: 暫停 (那是一張 ticket)

**叫停期間**:
有好幾組 ticket 時，從使用者叫停到整個恢復的這段時間，停哪一組都算。總機記著叫停了哪幾組、哪幾組可以動，這段期間只有可以動的能做事、被叫醒或開起來。
_Avoid_: 暫停期間 (暫停的是一張 ticket)

**驗收者**:
沒寫過也沒審過這份程式的 subagent，由主 session 派出，照使用者的方式操作成品，回報每一項過、沒過還是測不了。
_Avoid_: reviewer (那是讀程式碼找問題的)、tester

## 驗收

**驗收**:
審完之後由驗收者實際操作成品的那一步，沒過的修好才開 PR 並通知使用者。主要功能測不了時 PR 照樣開，但是不算驗收過。對象是一組 ticket，有好幾組時每一組各驗一次，全部併在一起再驗一次。
_Avoid_: 測試 (那是自動跑的)、QA

**前面那一組**:
分組寫明要等的那一組，因為這一組要用到它的程式碼或文件。它是一組 ticket 時驗收過才能併，是 wayfinder 的 map 時開了 PR 就能併。
_Avoid_: 上游 (那是第三方依賴的來源)、blocker (那是 ticket 之間的)

## 進度

**進度檔**:
一組 ticket 的工作紀錄，有好幾組時總機另有一份自己的。放在主 checkout 的 `.problem-router/progress/`，一列一件事，只往後加。session 壓縮或換人接手之後，從它知道做到哪裡。
_Avoid_: ledger、日誌

**單位**:
做完、驗證過、能單獨 commit 的一小步，一張 ticket 開工時在進度檔列出好幾個。
_Avoid_: task、步驟

## review

**review 點**:
流程裡固定會做一次 review 的位置，共有兩個：每張 ticket (含小變更) 的 review，以及每個 PR 的 final review，一組只有一張 ticket 時，後者只看那張的 review 之後多出來的改動。修正之後只看修正範圍的 re-review 不算另一個 review 點，它是所屬 review 點修正之後的那一次，視情況讓 Codex 加入。
_Avoid_: review 階段、checkpoint

**finding**:
一個 reviewer 回報的一個問題，帶位置與嚴重度。
_Avoid_: issue (會和 tracker 上的 issue 混淆)、comment

## 等人

**暫停**:
一張 ticket 因為等人決定而停止推進的狀態。暫停的對象是 ticket，session 照樣做其他工作。使用者要改決定而還沒確認時，會被改到的 ticket 也暫停。
_Avoid_: 卡住、blocked (那是 ticket 之間的依賴)

**待決問題**:
讓一張 ticket 暫停、只有人能回答的一個問題，在 tracker 上各自有一則 comment，並列在 ticket 本文的〈待決問題〉節。
_Avoid_: open question、TODO

**改法**:
使用者想推翻 spec、ADR 或回答過的決定而提出的新做法，確認之前只評估、不動手。
_Avoid_: 需求變更、change request

**裁決**:
owner 不問人、自己做的決定，回報時連同考慮過的其他做法一起呈現。
_Avoid_: 暫定答案

## 升級

**版本記錄**:
repo 記下的、上次設定或升級時的 problem-router 版本，決定升級時要看哪幾個版本的遷移項目。
_Avoid_: 版本號 (那是 plugin 自己的版本)

**遷移項目**:
某個版本要已經設定過的 repo 配合的一項改動。同一個版本可以有好幾項，每一項各自判斷要不要改。
_Avoid_: 部分、遷移步驟

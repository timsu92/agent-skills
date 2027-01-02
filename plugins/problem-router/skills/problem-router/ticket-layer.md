# ticket 層：owner 帶每一張 ticket 走七步

**owner** 負責一組 ticket：派 subagent、看結果、做裁決，自己不寫程式。只有一組時，主 session 就是 owner。

**等 subagent 時，做不受影響的工作，沒有就結束這一回合**，因為在 Claude Code 它做完的通知會叫醒你，別的環境不結束回合，改用那裡等 subagent 的工具。剛派出的與用 SendMessage 叫回來的都一樣會通知，雖然 SendMessage 的結果沒有寫。只要它改一小處時也這樣等，不在前景跑 `sleep`，因為 `sleep` 跑著時使用者與總機的訊息都進不來。

每張 ticket 照順序走這七步：讀 ticket 與留言、開 worktree 並列出單位、派實作者、清理、review、併入最新內容並測試、收尾。

**完成判準**：每個單位都是 `done` 或 `dropped`，review 的每條 finding 都有歸類而且要修的都修好了，併入最新內容之後的完整測試是綠的，ticket 上有交接留言。

下面的 `<base>` 是這一組的 integration branch。每做完一步、每做一個裁決，都先照 [progress-file.md](progress-file.md)〈其他的列〉在進度檔記一列，再往下做。這一組還沒有進度檔時，照 [progress-file.md](progress-file.md) 的組名規則先決定 branch 的名稱再建進度檔。壓縮之後或新的 session 接手時，先照它的〈壓縮之後或換 session 接手〉找出該接哪一步。

## 一組只有一張 ticket 時，ticket 的 branch 兼當 integration branch

分組寫這一組要等別組時，不照這一節，做到一半才要等的也一樣：照 [spec-layer.md](spec-layer.md)〈開 integration branch〉另開一條當 `<base>`，名稱最後一段用原本的組名，再照它的〈用到前面那一組的程式碼時，併它的 branch，不等使用者 merge〉把那一組併進去。直接併進 ticket branch 的話，`git diff <base>...HEAD` 會混進那一組的改動。

七步照走，只有這幾處不同：

- **`<base>`** 是 `origin/<長期主線>`，ticket branch 直接從它分出來。第 1、2、6 步用它之前先 `git fetch origin`，因為本機的長期主線可能是舊的。沒有 remote 時用本機的長期主線、不 fetch，remote 叫別的名字就換成那個名字。本機有還沒 push 的 commit 時先告訴使用者，因為新的 worktree 裡不會有它們
- **第 5 步**的 review 也算這個 PR 的 final review，〈收尾〉只再看那之後多出來的改動
- **第 6 步**把 `<base>` 併進 ticket branch、跑完測試就停在這裡，因為 merge 進長期主線由使用者按
- **第 7 步**做完，接 [spec-layer.md](spec-layer.md)〈收尾〉開 PR

## 1. 讀 ticket 與每一則留言，檢查前提還成不成立

ticket 是開工之前一次切好的。之後別張 ticket 或使用者改掉它的前提時，只會在底下留言，本文不動，所以只讀本文會照著過期的內容做。

照 `docs/agents/issue-tracker.md` 的指令讀齊：

- ticket 的本文與**每一則**留言
- spec 裡這張用得到的段落與架構，以及 spec issue 的每一則留言。這張之後要 merge 回 integration branch，而留言裡沒有使用者的授權時，現在就照 [spec-layer.md](spec-layer.md)〈授權〉問，等回答時先往下做
- `<base>` 上現在的程式，先更新到最新再看：ticket 點名的每個檔案、函式與行為，都去看它還在不在、是不是 ticket 說的那樣

前提不成立時分成兩類：

- **只是做法不對**：要解決的問題不變，也不屬於要先問使用者的，例如函式搬走了、改名了、介面換了。照實際情況做，在進度檔記一列裁決，派實作者時告訴它，第 7 步的交接留言也要寫。spec 的架構一節要跟著改時，照第 3 步的〈做到一半要改架構或清單外的檔案〉。裁決裡要直接告訴使用者的小事照 [pausing.md](pausing.md)〈什麼會暫停〉說
- **會改變要解決的問題，或屬於 [pausing.md](pausing.md)〈什麼會暫停〉要問的**：暫停這張 ticket 問人

拿不準是哪一類時，當成第二類。

**完成判準**：每一則留言都讀過，ticket 點名的東西都在 `<base>` 上看過，每個不成立的前提都有一列裁決或一個待決問題。

## 2. 從 integration branch 開 worktree，列出這張的單位

每張 ticket 一條 branch、一個 worktree，命名與位置見 `docs/agents/workflow.md`。先指定 base 建好，再讓 harness 的工具接手，因為 `EnterWorktree` 自己建的話會從 `origin/<default-branch>` 分出來：

```bash
git worktree add --no-track <path> -b <ticket branch> <base>   # --no-track：之後 push 才不會送進長期主線
```

開好先在進度檔記一列 `worktree`，再照 [progress-file.md](progress-file.md)〈單位的列〉把這張要做的單位一次列完，一個一列 `todo`。每一條驗收條件都要有單位涵蓋，ticket 改到 manual 描述的行為時，更新 manual 也是一個單位。

## 3. 派一個新的 subagent 實作整張 ticket

一張 ticket 一個實作者，從第一個單位做到最後一個。派工訊息要有：

- 這份檔案與 `progress-file.md` 的完整路徑，要它先讀〈實作者的規則〉
- ticket 與 spec 在 tracker 上的位置與讀法，spec 要讀哪幾段。不給存下來的副本，因為副本看不到之後的留言
- 第 1 步的結論：哪些前提不成立、實際情況是什麼、改成怎麼做
- worktree 的路徑、`log.sh` 與進度檔的完整路徑、單位的編號

它回報之後，owner 自己看過才往下：

- **單位**：每個都 `done` 而且有對應的 commit，worktree 是乾淨的
- **完整測試**：再跑一次。沒改到的測試紅了，就在最新的長期主線上跑同一條來比，偶爾才紅的兩邊跑同樣次數。那裡也紅，而且紅的原因與次數都差不多，才是既有問題，照 [findings.md](findings.md) 處理，之後說的「測試綠了」不算它。不拿 `<base>` 比，因為這一組前面的 ticket 弄壞的在那裡也會紅，而那也要在這一組修。其他紅的，包括長期主線還沒有那條測試的，都補一列 `todo` 單位交回同一個實作者，分不出來的也當成這一組弄壞的。次數只用來分是不是既有問題，偶爾才紅的不論分到哪一邊，接著都照 [debugging.md](debugging.md)〈偶爾才紅的：修的是先後順序，重跑轉綠不算沒事〉
- **回報裡的數字與行為**：要寫進交接留言、PR 或告訴使用者的，自己跑一次核對
- **它做的決定與理由、跟 ticket 不一樣的地方、沒做到或沒測到的事**：各補一列裁決再記這一步做完，因為這些只寫在回報裡，換 session 就讀不到了。要直接告訴使用者的小事照 [pausing.md](pausing.md)〈什麼會暫停〉說

整張還沒做完就停下的 (例如用量用完、叫停，或 smart compact 請它在單位之間停下)，先用 SendMessage 叫同一個接著做，因為它記得讀過什麼、試過什麼。叫不回來 (例如 owner 換了 session) 才派新的，從進度檔接著做。

它回報需要決定的事時，owner 照 [pausing.md](pausing.md)〈什麼會暫停〉判斷，不用問人的就裁決並記一列，再叫它繼續。

### 實作者用哪個模型

派實作者時照順序找，第一個有寫的就用它。第 1、2 項找到的一直用到這張做完，修 findings 時也不換：

1. **使用者這次指定的** (在進度檔記一列，壓縮之後才查得到)，**或 `docs/agents/workflow.md` 寫的**
2. **`~/.claude/rules/pstack-models.md`**：使用者跑過 `/pstack:setup-pstack` 才有。新功能與重構看 `feature, refactoring` 那一列，修 bug 看 `bug-fix`，沒有那一列就當成沒寫
3. **都沒有就用 `sonnet`**，卡住了才換成跟 owner 同一個模型，什麼時候換見第 5 步的第 4 小步

值怎麼換成 `Agent` 工具的 `model` 與 `effort`，照 pstack 的 `docs/harness/claude-code.md`〈Models〉的表，`opus xhigh` 這種與 Cursor 的型號都在裡面。`inherit-parent`、`auto`，以及這個 harness 沒有的模型都不指定 `model`，也就是跟 owner 同一個 (使用者替 subagent 設定過預設模型時是那一個)，之後不用換人。Codex 沒有 Claude 的模型，所以在那裡 `sonnet` 也是這樣。

### 做到一半要改架構或清單外的檔案

- **架構一節要改**：請主 session 照 [spec-layer.md](spec-layer.md)〈只有主 session 改 spec issue，每次修改留一則留言〉改，你就是主 session 時自己改
- **改了清單外的檔案**：由 owner 更新那張 ticket 的「會改的檔案」，這一節是本文凍結的例外。它跟架構一節的檔案清單不同時以它為準，架構那邊不用跟著改
- **別張正在改同一個狀態、函式或文件的同一節**：這張等那一張，worktree 留著。同一組的列為 blocker，別組的請主 session 照 [spec-layer.md](spec-layer.md)〈分組寫回 spec issue 的架構一節〉寫上這張要等那一組。等到之後先把 `<base>` 併進來，把那一張的交接留言轉告實作者，再接著做

## 4. review 之前先清理

先跑 alint 再清註解，因為修 alint 找到的問題時可能又多寫了註解：

1. **`zyx:alint` 有裝才跑，沒有就略過**：owner 自己在 ticket 的 worktree 照它跑，`--base` 給 `<base>`。它帶著自己的一套規則，跟 repo 的規定或現有寫法衝突的那一條不算，其他的一次交給實作者修，不修的寫一句理由
2. **清理註解**：一個 worktree 一次只讓一個人改，所以交回給實作者修的都做完、commit 了，才另派一個 subagent 看這張新增或改過的每一條註解與 docstring，逐條問：「刪掉它之後，改這段程式的人會不會做錯？」不會就刪，會就只留下現在的限制那一句。它只改註解，改完跑測試再 commit。`git diff <base>...HEAD` 裡一條都沒有才跳過

## 5. 一位獨立 reviewer 加 Codex 同時看，一次修完，再只看修正的範圍

檔案都放在主 checkout 的 `.problem-router/reviews/<組名>/`，檔名以 ticket 編號開頭，`<k>` 是第幾輪，從 1 開始。每一輪留下 `<ticket>-reviewer-<k>.md`、`<ticket>-codex-<k>.txt` (這一輪不用叫 Codex 時沒有) 與 `<ticket>-findings-<k>.md`。

壓縮之後看編號最大的那一輪。還沒有 findings 檔時，先照 [codex-review.md](codex-review.md) 判斷這一輪要不要叫 Codex，補跑該有而沒有的報告 (第 2 輪起，判斷看上一輪的 findings 檔，補跑照第 5 小步的範圍)，齊了接第 3 小步。有 findings 檔而「要修」不是空的，進度檔裡修這一輪的單位還沒 `done` 就接第 4 小步，`done` 了接第 5 小步，但是 re-review 只剩 Minor 而修正只有幾行的接 owner 看 diff 與跑測試。

1. **存下 ticket 與 spec**：兩張 issue 都存本文與**每一則**留言，因為 spec 後來的修改與理由只寫在留言。ticket 存成 `<ticket>-ticket.md`，spec 存成 `<ticket>-spec.md` (兩者是同一張 issue，或小變更沒有 spec 時，只存前一份)。每一輪都重存，因為中間可能多了留言
2. **同一個回合派出兩邊**：
   - **reviewer**：一個沒寫過這份程式的新 subagent，不改程式。給它 worktree、`git diff <base>...HEAD`、上面存好的檔案，要它逐條回答驗收條件做到了沒有並附證據，再找做得不對的地方：會出錯的輸入、沒有測到行為的測試、違反 repo 規則的寫法。prompt 最後貼上 [findings.md](findings.md)〈派 reviewer 時附上的回報欄位〉那一段，報告存成 `<ticket>-reviewer-<k>.md`
   - **Codex**：照 [codex-review.md](codex-review.md) 跑，不能用就略過
3. **兩邊都回來才分類**：照 [findings.md](findings.md) 逐條確認、分類，寫成這一輪的 findings 檔。「要修」是空的，這一步就做完了
4. **一次修完**：在進度檔補一列 `todo` 單位「修第 `<k>` 輪 findings」，把 findings 檔交給實作者一次修完，叫不回來就派一個同模型的，交出去之後照本頁開頭那樣等。這三種不同：
   - **第 4 輪起還有 Critical 或 Important**：先照 [findings.md](findings.md)〈修了三輪還有要修的，先檢查方向再往下修〉檢查
   - **照〈實作者用哪個模型〉第 3 項用 `sonnet`，re-review 還有 Critical 或 Important**：派一個新的，`model` 明寫 owner 自己的 (例如 `opus`)，因為不寫的話會用到使用者替 subagent 設定的預設模型。給它 ticket、findings 檔與 `git diff <base>...HEAD`，在進度檔記一列，之後這張都由它修，再派新的也用這個模型
   - **re-review 只剩 Minor** (那一輪有 reviewer 的報告)：修完由 owner 看過 diff、完整測試綠了就做完第 5 步，不接第 5 小步，做完那一列的 evidence 寫看過的 commit。修正超過幾行的照常接第 5 小步，因為這裡看的是改動大小，不只是等級
5. **re-review 只看修正的範圍**：`<k>` 加一，重做第 1 到第 3 小步，派出去的兩邊改成：
   - **reviewer**：原本那一個，叫不回來時派一個新的。給它上一輪的 findings 檔與 `git diff <修正前的 commit>..HEAD` (修正前的 commit 是那份 findings 檔寫的 HEAD)，要它逐條回答「要修」的修好了沒有，以及這次修正有沒有弄壞新的東西
   - **Codex**：這一輪要不要叫、參數差在哪裡，見 [codex-review.md](codex-review.md)

**完成判準**：最後一輪的 findings 檔「要修」是空的，或照第 4 小步是只剩 Minor 而修完看過了，每一輪「不修」的都有理由。

## 6. 併入 integration branch 最新的內容，測試綠了才 merge 回去

```bash
git -C <ticket worktree> merge <base>      # 有衝突在這裡解
# 在 ticket worktree 跑 docs/agents/workflow.md 的完整測試
git -C <integration branch 的 worktree> merge --no-ff <ticket branch>
```

測試紅了照第 3 步的分法處理。`workflow.md` 標明整份 spec 只跑一次的測試這裡不跑。兩張 ticket 同時要 merge 時一次一張，後到的那張把這一步重做一次。

## 7. 收尾：寫交接留言，通知每一張還開著的 ticket，關掉這張

1. **檢查與留言**：照 `problem-router:closing-a-ticket` 做完它的四步
2. **關 ticket**：照 [spec-layer.md](spec-layer.md)〈關 issue〉。ticket 的 branch 兼當 integration branch 時，這一項與下一項都等 PR merge 才做
3. **刪 worktree**：先跑 `bash <skill-dir>/worktree-leftovers.sh <path>` (`<skill-dir>` 是 `problem-router:problem-router` 的 `SKILL.md` 所在的目錄)，它列出只存在那裡、刪掉就救不回來的東西。有輸出就留著，告訴使用者列出了什麼，只剩標 `!!` 而且都能重新產生的 (例如 `__pycache__/`) 不算。可以刪才 `git worktree remove <path>`，git 因為有 submodule 而拒絕時加 `--force`

做完回到 [spec-layer.md](spec-layer.md)〈ticket 迴圈〉取下一張，這一組都做完了就進〈收尾〉。

## 實作者的規則

寫程式的人讀這一節，也就是第 3 步派出去的實作者。

**開工前**自己讀一次 ticket 的本文、每一則留言與指定的 spec 段落。發現派工訊息沒提到的前提不成立時，只是做法不對就照實際情況做並在回報寫明，會改變要解決的問題，或屬於要先問使用者的 ([pausing.md](pausing.md)〈什麼會暫停〉)，就停下來回報 owner。

**一次一個單位**，照編號做，前一個 `done` 才開始下一個：

1. 先寫一條會紅的測試，再寫程式讓它變綠，綠了才寫下一條
2. 在它實際執行的地方跑一次，例如命令列工具就真的下一次指令、網頁就真的打開操作，因為測試全綠不代表真的能用
3. 看到測試的結果是綠的，才另外下指令 commit，格式照 `docs/agents/workflow.md`
4. commit 之後馬上照 `progress-file.md` 補一列 `done`，寫 commit 與怎麼驗證的，再開始下一個單位，因為中途停掉時，接手的人只看得到寫下來的

**測試的紀律**，主要照 `superpowers:test-driven-development`：

- **測行為，不測實作**：從 spec 架構一節的公開介面切入。沒有架構一節時用現有最高層的介面，不用問使用者
- **每條新測試寫完，故意弄壞它要保護的行為一次**，確認會變紅，再改回來
- **偶爾才紅的測試當成 bug 修**：找出是哪兩件事的先後會出錯。調高等待上限、加 `sleep` 或重跑轉綠都不算修好，做法照 [debugging.md](debugging.md)〈偶爾才紅的：修的是先後順序，重跑轉綠不算沒事〉
- **期望值來自受測程式以外**：手算的值、規範條號、已知正確的樣本
- 避開 `mattpocock-skills:tdd` 的三個反模式：**implementation-coupled** (mock 內部協作者、測私有函式，重構就壞)、**tautological** (期望值用受測程式的邏輯算出來，恆真)、**horizontal slicing** (先寫完所有測試再寫實作)

**對外界的斷言附證據**：規範怎麼規定、函式庫怎麼表現、常數是多少，都附上規範條號、實測輸出或程式碼位置。拿不出證據的先跑一次確認，再照結果做。

**manual**：改到 manual 描述的行為時，在同一條 branch 更新。先用 `doc-formats:reading-obsidian-markdown` 印出目錄，找到該寫的那一節，再看著做完的程式寫，照 `docs/agents/manual.md`、[單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md)，寫完照單頁規則的〈連結的方向與斷連結〉跑一次 `check-links.py`。

**發現 ticket 涵蓋、做法卻漏掉的情況**，在這張修完，不寫成已知限制。

**只在指定的 worktree 裡改檔案。** merge、push、開 PR、開或關 issue、在 tracker 留言都由 owner 做。要人決定的事回報給 owner，不直接問人，[pausing.md](pausing.md)〈什麼會暫停〉要問的都算。ticket 與 spec 沒寫、使用者感覺得到的小事不停下來，照建議做，寫在回報裡。

**回報**寫：每個單位的 commit、跑了哪些指令與結果 (失敗附輸出)、跟 ticket 或 spec 不一樣的地方、做的決定與理由、沒做到的事。沒有實際跑過的不說成跑過。

# 驗收：一組做完之後，審過、由沒寫過的人操作過，才開 PR

這裡寫 [spec-layer.md](spec-layer.md)〈收尾〉每一步怎麼做，順序看那裡。`<PR base>` 也在那裡的第 1 步定出來。

## 五種檢查各在什麼時候跑、由誰跑

| 檢查 | 什麼時候跑 | 誰跑 |
|---|---|---|
| final review，也就是 Standards、Spec 與 Codex | 這一組有好幾張 ticket。只有一張時縮成一個 reviewer，見表格下面 | owner 派的兩個 subagent，加 Codex |
| 文件檢查 | 改到文件、新增了使用者會用到的東西，或這次改到的名稱與行為在文件裡搜得到 | owner 派的文件 reviewer |
| `pstack:blast-radius` | 改到共用的底層邏輯，也就是這次沒打算改的功能也會經過的函式、資料格式或設定 | owner 派的 subagent |
| `pstack:interrogate` | 這次改到讀寫資料的地方，而且好幾個程式可能同時改那份資料，或做錯會遺失使用者的資料 | owner 照它派出好幾個 subagent |
| verify | 改到程式、依賴或設定，小變更也一樣，給 agent 讀的 skill 與 prompt 也算程式。使用者碰得到的程式完全沒動 (只改文件、註解、CI 或測試) 才跳過 | 主 session 派的驗收者 |

一組只有一張 ticket 時，那張的 review 已經看過這一組的改動，所以只派一個 reviewer 看那之後多出來的，例如解過的衝突、收尾時改的 manual 與補上的 verify skill。下面兩個指令都沒有印出 diff 就跳過。

**上次審過之後多出來的改動**用這兩個指令列，好幾張 ticket 的組重做時也用：

- `git log -p --remerge-diff <上次審到的 commit>..HEAD --not <PR base>`：上次審到的 commit 是最後一份 `final-findings-<k>.md` 寫的 HEAD。只有一張 ticket、還沒有那一份時，用那張 ticket 最後一份 findings 檔寫的。最後一輪照 [ticket-layer.md](ticket-layer.md) 第 5 步第 4 小步由 owner 看過就結束的，改用那一步做完那一列寫的 commit
- `git show --remerge-diff <解過衝突的 commit>`：解在 `<PR base>` 裡的衝突，commit 在進度檔最後一列 `pr-base`，審過的不用再看。好幾張 ticket 時，第 1 輪也把它給 Standards 與 Spec

派出去的都是沒寫過這份程式的新 subagent。

## 審整個 PR：該跑的同時派出去，一次修完

1. **存下 ticket 與 spec，記下這一輪要哪幾份報告**：照 [ticket-layer.md](ticket-layer.md) 第 5 步的第 1 小步，重存這一組的每張 ticket 與 spec，spec 的檔名用 `spec.md`。對照上面的表，每一輪派出之前都在進度檔記一列，phase 寫 `review`，decision 寫這一輪要的檔名，壓縮之後照它補還沒有的。前四種都不用跑時，這一步就做完了
2. **確認 worktree 是乾淨的，再同一個回合派出**。報告都存在 `.problem-router/reviews/<組名>/`：
   - **Standards 與 Spec** (`final-standards-1.md`、`final-spec-1.md`)：呼叫 `mattpocock-skills:code-review`，要它在這一組的 worktree 裡看，比較的起點給 `<PR base>`，spec 的來源給存好的檔案，不讓它從 commit 訊息找。Spec 只對照這一組的 ticket，不然別組還沒做的會被報成漏做
   - **Codex** (`final-codex-1.txt`)：照 [codex-review.md](codex-review.md)，`--base` 給 `<PR base>`，`--spec` 給 spec 與這一組的每張 ticket
   - **一組只有一張 ticket 時的 reviewer** (`final-reviewer-1.md`)：取代上面三份，給它表格下面那兩個指令的輸出
   - **文件 reviewer** (`final-docs-1.md`)：給它〈文件檢查〉那一節
   - **`pstack:blast-radius`** (`final-blast-radius-1.md`)：它列的 Risks 是 findings，其他的留給 PR 的〈影響範圍〉，包括它證明不了的
   - **`pstack:interrogate`** (`final-interrogate-1.md`)：改動的意圖照 ticket 與 spec 寫，不問使用者。owner 重跑過每一條才寫進這份報告，再用 `git worktree remove --force` 刪掉它替每個 subagent 開的 worktree

   每個 subagent 的 prompt 最後都貼上 [findings.md](findings.md)〈派 reviewer 時附上的回報欄位〉那一段，並要它把完整報告寫進檔案。它們都不改這個 worktree，要動手試就複製到暫存資料夾，因為多出來的檔案會被別的 reviewer 當成這次的改動
3. **分類、修、re-review** 照 [ticket-layer.md](ticket-layer.md) 第 5 步的第 3 到第 5 小步，這幾處不同：
   - 檔名開頭用 `final`，修 findings 的單位編號是 `final.<第幾個>`，findings 的來源寫是哪一種檢查
   - 派一個新的 subagent，直接在這一組的 branch 上修，用哪個模型、什麼時候換人也照 [ticket-layer.md](ticket-layer.md)〈實作者用哪個模型〉，每張 ticket 換過的不算在這裡，而驗收或使用者要求多出來的那一輪不是 re-review，不用換人
   - 要人決定的事照 [pausing.md](pausing.md)〈待決問題〉寫在 spec issue 上，寫明是哪一組的，因為 ticket 都關了，沒有 spec 時寫在那張 issue
   - 第 2 輪起只派一個 reviewer (`final-reviewer-<k>.md`)，視情況加 Codex，其他檢查只有照〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉重做時才重新判斷

## 文件檢查：先看目錄，再讀相關的章節

文件是給人讀的檔案，例如 README、manual 與 `GLOSSARY.md`。寫完就凍結的 (ADR、做完的 spec、CHANGELOG 的舊條目) 不用跟著改。要文件 reviewer 做這四件事：

1. **改到的每一頁**：先用 `doc-formats:reading-obsidian-markdown` 印出目錄，再讀改到的節，以及標題跟它有關的節
2. **沒改到的頁**：列出這次動到的名稱與行為，連舊的名稱也要，在全部文件裡搜。搜到的每一頁也先用 `doc-formats:reading-obsidian-markdown` 印出目錄，再讀搜到的那一節
3. **找這幾種問題**：兩處互相矛盾、跟程式現在做的不一樣、同一件事寫了兩份、好幾張 ticket 各寫一段而接不起來、使用者會用到的新東西沒有寫。manual 另外對照 `docs/agents/manual.md`、[單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md)
4. **`zyx:human-voice` 有裝才跑，沒有就略過**：只看這次新寫的文字，找到的都算 Minor。跟使用者或 repo 的寫作規則衝突時照後者

**完成判準**：改到的與搜到的每一頁，報告裡都有結論。

## 驗收：沒寫過的人照使用者的方式操作一次

### 每個操作介面一支 verify skill，審 PR 之前先補好

verify skill 教 agent 怎麼啟動、操作一個程式並留下證據，放在 repo 的 `.claude/skills/verify-<名稱>/`，已經有別的 skill 做這件事就用它。先補好，它才會跟這個 PR 一起被審，補的工作也在進度檔列成單位，編號同樣用 `final.<第幾個>`。這一組改到的每個介面，例如命令列、網頁、API：

- **還沒有**：派一個 subagent 照 `pstack:create-verification-skill` 建並 commit。原文只挑一個主要的介面，這裡是改到的每個各一支
- **分組指定由別組建**：不等那一組，派一個 subagent 只寫分組指定給這一組的 `features/` 檔案，並照 README 啟動、照它寫的實際操作過一次
- **有，但它的 `features/` 沒有這次新增或改掉的操作**：派一個 subagent 照同一支 skill 的第 3 節補上，並照補的內容實際操作過一次
- **小變更**：沒有就不建，因為建一支比改動本身還大
- **給 agent 讀的 skill 與 prompt**：不用建，驗收者照改過的文字實際做一件事

### 驗收者只拿到要驗什麼，不知道是怎麼做的

由主 session 派一個沒寫過、也沒審過這份程式的新 subagent。好幾組時 owner 把下面這些與 `<PR base>` 傳給它，請它派並傳回結論。報告的路徑由 owner 定好 `<k>` 一起傳，主 session 照用，等結果的做法見 [owners.md](owners.md)〈要等主 session 做完才能往下時，不默默停著〉。給它：

- worktree 的路徑、commit、verify skill 的路徑，這個 branch 上還沒有的就給 README
- 要驗的項目：spec〈怎麼證明做完〉裡這一組的每一列，加上每張 ticket 裡使用者看得到的驗收條件。沒有那一節就只用驗收條件，issue 也沒寫條件的小變更用裡面核准的描述。沒打算改行為的 (重構、升依賴、調設定)，項目就是平常的操作
- 報告的路徑 `.problem-router/reviews/<組名>/verify-<k>.md`，原始輸出與截圖放旁邊的 `verify-<k>/`

實作者的回報與 review 的報告不給，因為它會照著別人試過的路走，碰不到使用者會碰到的問題。要它每一項寫下實際的操作、看到什麼、結論是過、沒過還是測不了，最後再走一次這次沒打算改的常用操作。它不改程式，也不動真的資料與帳號。

### 主 session 對照原始輸出，逐項判斷過了沒有

- **沒過**：owner 寫成下一輪的 `final-findings-<k>.md`，來源寫 `驗收`，照〈審整個 PR〉的第 3 點修完並 re-review，再派驗收者重驗沒過的與修正碰到的項目
- **測不了**：先看原因成不成立，換一種做法再試一次。還是測不了的寫進 PR 的〈證據〉
- **項目以外的問題**：驗收者順便發現的，照 [findings.md](findings.md) 分類，要修的跟沒過的一起修

沒過的都修好了才下結論。owner 在進度檔記一列，phase 寫 `verify`，evidence 寫驗收的 commit，result 寫結論與測不了的項目。spec 有好幾組時，主 session 另外在 spec issue 留一則驗收留言，標題寫結論，內容寫組名、branch、commit、`<PR base>` 與測不了的項目。結論只有兩種：

- **驗收過**：主要功能都操作過，或照五種檢查的表不用操作。通知分組裡在等它的每一組，因為它們只看這則留言決定能不能併，什麼時候通知見 [main-session.md](main-session.md)〈一組做完之後，由總機告訴使用者，由 owner 收拾〉
- **還沒驗收過**：主要功能測不了。PR 照樣開，在〈要決定的事〉問使用者。有好幾組時，只有要用到它程式碼的組會等，其他組照常做，所以主 session 也照 [pausing.md](pausing.md) 在 spec issue 寫成待決問題

使用者說可以、自己試過，或直接 merge 了那個 PR，都算同意。把他的話留言在 spec issue (小變更是它自己的 issue)，寫過待決問題的也打勾，然後馬上照上面把結論改成「驗收過」：owner 在進度檔補一列 `verify`，有好幾組時主 session 也補一則留言並通知等它的組。PR 還開著就更新本文。之後再驗時，沒有再改到的同一項不再問。整份 spec 的驗收找到問題才「還沒驗收過」的例外：只是 merge 了不算同意，照〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉開頭另開 PR 修。

之後又改了東西時，不論誰要改的，都照〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉退回第 2 步，驗收沒碰到的項目沿用結論。

只改幾行文件措辭、意思沒變的不用退回，不跑文件檢查，也不請使用者先不要 merge。owner 看過 diff，PR 開著就 push 上去。再看 PR，已經 merge 而最後的 commit 不是這次的，照下一節開頭另開 PR，把這次的修正搬過去，不補 `verify`。其他情況**沿用結論**：補一列 `verify` 寫新的 commit，有好幾組時請主 session 再留一則驗收留言，只換 commit，結論與測不了的項目照原本的寫。

### 進了收尾又要改時，退回前面的步驟重做碰到的部分

使用者要求的修改推翻了 spec、ADR 或回答過的決定時，先照 [changing-decisions.md](changing-decisions.md)，他確認之後才照這一節做。

這一組的 PR 已經 merge 時不退回，退回到一半才 merge 的也停下：要修的由主 session 照 [SKILL.md](SKILL.md)〈小變更〉從最新的長期主線另開一個 PR，做好的修正搬過去，前面那一組的變動不用管。spec 有好幾組時，這個小變更多做下面幾件：

- **組名**：照 [progress-file.md](progress-file.md) 的規則取自它的 ticket branch
- **開始修之前記一列 `waiting`**：記在主 session 自己的 `<spec 編號>-acceptance.tsv`，decision 寫 `<組名> 另開小變更`，why 寫修哪一組的什麼問題，evidence 寫 issue 連結，result 寫 `open: 進度檔是 <組名>.tsv`。它的 PR merge 而且收拾完才記 `closed`
- **驗收留言**：跟其他組一樣在 spec issue 留一則寫它組名的，因為〈整份 spec 的驗收〉併的是驗收過的 commit
- **不寫進 spec issue 的分組**：總機照分組開 owner，寫進去會多開一個

其他時候照下面三點。但是原因只有前面那一組又改了或它的 PR merge 了、而這一組已經驗收過的，先照本節最後的〈併進來的內容沒變，就沿用驗收結論〉比對，有差別才照這三點：

1. **馬上記一列 `step`**，decision 寫 `收尾退回第 <n> 步：<原因>`，result 寫接下來做什麼，例如 `next: 先做完第 3 步，再從第 1 步重走`，接手的人才知道要退回。這一組在 spec issue 最新的驗收留言是「驗收過」時 (退回時還在跑的驗收，之後才留的也算)，也馬上請主 session 再留一則，標題「還沒驗收過」，寫退回的原因，別組才不會併舊的結論。這一則不用寫待決問題。兩種原因都有就退回第 1 步，兩個原因都寫：
   - **退回第 1 步**：前面那一組又改了，或它的 PR merge 了
   - **退回第 2 步**：使用者要求修改、owner 自己在驗收之後又改了東西，或整份 spec 的驗收、紀錄檢查找到要修的，但是只改幾行文件措辭、意思沒變的照上一節最後那一段，不退回。spec 沒寫或寫得不一樣時，主 session 先改好 spec issue。owner 把要修的寫成下一輪的 `final-findings-<k>.md` (整份 spec 的驗收找到的，從主 session 的 findings 檔抄屬於這一組的)，來源寫 `使用者`、`owner`、`整份 spec 的驗收` 或 `紀錄檢查`，HEAD 寫上次審到的 commit
2. **先做完手上那一步**，包括等報告回來、修好要修的，不然沒審完的會被當成審過。PR 已經開著的，也請使用者先不要按 merge，主 session 說過的不用再說
3. **照順序重走到第 5 步**，每一步記成 `重做收尾第 <n> 步做完`。沒走過的步驟照平常做，走過的只差在：
   - **第 2 步**：先修，再把新的行為補進 verify skill，然後派一個 reviewer 看〈五種檢查各在什麼時候跑、由誰跑〉表格下面那兩個指令列出來的，修正與併入都在裡面。文件檢查等另外三種照表重新判斷，只看這次的改動
   - **第 3 步**：只重驗這次改動碰到的項目與新要求的行為，都沒有碰到就沿用上次的結論，換成新的 commit。補過「還沒驗收過」的，沿用也請主 session 再留一則
   - **第 4 步**：push、更新本文，另外留言寫改了什麼、為什麼，看過的人才知道差在哪裡。push 之後看 PR，已經 merge 而最後的 commit 不是這次的，就照這一節開頭另開 PR，把這次的修正搬過去

#### 併進來的內容沒變，就沿用驗收結論

前面那一組 merge 時，這一組常常早就含有它的 commit，併入最新的內容之後程式一個字都沒變，這時退回重做只是白白擋住使用者 merge。適用的條件是退回的原因只有「前面那一組又改了，或它的 PR merge 了」，而且這一組最新的驗收留言是「驗收過」(沒有留言的單組看進度檔最後一列 `verify`)。還沒驗收過、正在重做，或同時有退回第 2 步的原因時，照上面三點。

1. **馬上記一列 `step`**，decision 寫 `收尾退回第 1 步：<原因>`，result 寫 `next: 併入後跟 <驗收過的 commit> 比對`。這時不請主 session 留「還沒驗收過」，也不請使用者先不要 merge
2. **手上那一步做完，併入再比對**：照 [spec-layer.md](spec-layer.md)〈收尾〉第 1 步那一段指令併入，再跑 `git diff --stat <驗收過的 commit> HEAD`，本地 markdown 的 issue 與 PR 檔不算差別。壓縮或換 session 之後接到這一列時，不論上次併到哪裡都從併入做起，因為再併一次不會改變比對的結果
3. **沒有差別**：測試、review 與驗收都不重做，因為內容跟驗收過的一模一樣。PR 開著就 push 上去並更新本文，例如拿掉「先 merge 哪一個」那一條，再照〈主 session 對照原始輸出，逐項判斷過了沒有〉最後的**沿用結論**做。push 時 PR 已經 merge 的沒有東西要搬，不另開 PR，直接照〈收尾〉第 5 步收拾。最後記一列 `step` 寫回到哪裡，接手的人才接得下去：decision 寫 `重做收尾第 <n> 步做完`，`<n>` 是退回前做完的最後一步，`next:` 照原本的
4. **有差別**：從這時起照上面三點，請主 session 留「還沒驗收過」、請使用者先不要 merge，重走到第 5 步。已經併好的不用再併一次

## PR：第一屏 40 行以內，讓使用者幾分鐘就能決定要不要 merge

push 這一組的 branch、開 PR，base 是長期主線。**merge 由使用者按。** 開在哪裡、用什麼指令，照 `docs/agents/issue-tracker.md`。

本文從第一行到 `Closes` 那一行最多 40 行，空行與程式碼區塊都算，本地 markdown 的 PR 檔開頭的欄位與 `## Comments` 不算。使用者不會逐行讀程式碼，也沒看過你們的對話，所以名稱第一次出現時說出它是什麼，而且只有下面四節，各用一個 `##` 標題，標題文字就是粗體的那幾個字：

- **行為的前後對照**：以前會怎樣，現在會怎樣，用使用者看得到的行為寫，範例看不出來的規則也寫，例如怎麼進位。圖或 diff 的畫法從 `mattpocock-skills:pr` 的 Summary 一節挑最小的一種，它的其他節不用
- **要決定的事**：merge 之前要使用者決定的，一條一行，寫出選項、各會怎樣與你的建議，沒有就寫「無」：
  - **一定要列的**：findings 檔與交接留言裡開頭寫著「要使用者決定」的、主要功能測不了所以還沒驗收過的 (寫他可以怎麼試)、影響範圍裡沒確認而只有他查得到的 (寫怎麼查)。交接留言〈使用者的決定〉裡的已經回答過，不列
  - **diff 還帶著前面那一組的改動時**：第一條寫先 merge 哪一個，「merge 完告訴我，我更新之後再按這個」，並附上只看這一組改動的比較連結 (`<PR base>...<branch>`)
- **證據**：一項只回答一個問題，寫出問題、在什麼條件下做了什麼、看到什麼。寫實際試過哪些操作，不只寫「驗收條件都過」。證明同一件事的只留最有力的一項。自動測試佔一項，寫它守住哪些行為，不只寫幾條全過。數字要帶著條件，例如多大的輸入、跟什麼比。還沒證明的也列出來
- **影響範圍**：這次的 diff 以外哪裡可能跟著變，怎麼確認沒壞，沒確認的寫沒確認

四節裡的數字與輸出，從驗收存下的原始輸出抄，或自己再跑一次，不從任何人的回報抄。

四節之後是連到留言的一行，留言貼好之後才補上連結，再一行 `Closes #<n>`，寫這一組的 ticket，整份 spec 只有這一組時加上 spec issue，寫法見 [spec-layer.md](spec-layer.md)〈引用 issue〉。

PR 的留言放這兩項：

- **跟 spec 不一樣的地方、裁決、使用者的決定、誤報與沒修的 Minor**：一條一行，材料是各張 ticket 的交接留言與 `final` 的 findings 檔。交接留言寫「spec 還沒改」的，收尾時都改好了，寫成已經改好
- **完整的報告**：`.problem-router/reviews/<組名>/` 裡每一輪的 review、驗收與 findings 檔的全文，每份各用 `<details>` 收起來，一則放不下就分成好幾則。本地 markdown 的 PR 檔裡再包一層程式碼區塊，報告的標題才不會混進 PR 檔的大綱。Codex 的檔案第一行是 `ok` 才貼。這個資料夾不進版控，沒貼的使用者就看不到

本文與留言貼出去之前，把本機的絕對路徑 (包括 `/tmp` 底下的)、session 的識別碼，以及 `docs/agents/workflow.md` 列的都遮掉，再搜一次確認沒有漏的。

**完成判準**：從 tracker 讀回 PR，本文不超過 40 行，四節與 `Closes` 都在，每個數字都對過原始輸出，兩項留言都在，而且搜不到要遮的東西。

## 通知：一組驗收過、PR 開好就說一聲，說完接著做

通知的單位是可以寫進 changelog、使用者感覺得到的完整變更，最小是一組 ticket。好幾組合起來才完整的，每一組照樣說，整份 spec 驗收過時再說一次。

由主 session 說，有推播工具時也發一次推播。幾句話就好：現在能做什麼、PR 的連結、有沒有要決定的事。下面幾種要多說一句：

- **主要功能測不了**：說還沒驗收過，不說成做完。待決問題已經問過的，只說還在等他回答哪一題
- **有好幾組，整份 spec 還沒驗收過**：說各組合起來還沒驗收過，他可以先 merge 這一組，也可以等整份 spec 驗收過再一起按。spec 或他說過要一起 merge 的，就請他等
- **這次另開過既有問題的 issue**：照下一節逐張給建議、一起問
- **要先 merge 別的 PR**：先按哪一個，並請他 merge 完說一聲，更新之後再按這個，因為他在網頁上按的這裡看不到
- **`.problem-router/reviews/<組名>/` 裡 Codex 的檔案有 `codex-review.py: codex ran without its sandbox` 開頭的那一行**：Codex 在這台機器上沒有 sandbox

## 這次另開的既有問題 issue，PR 開好時連同建議問使用者

開了 issue 不算結束，因為沒有人接著判斷的 issue 會一直留著。發現它的 session (owner、沒有總機的獨立 session 都一樣) 在告訴使用者 PR 開好之前，對自己這次新開的每一張：

1. **確認是不是真的問題**：是實際遇到的，還是用假資料或刻意製造的情況看到的，使用者平常會不會碰到。結果與依據補進 issue。只做到足夠給建議，不開始修
2. **給一個建議**：現在修、先留著或關掉，寫明理由
3. **全部放進 PR 開好的那一則訊息一次問完**：不擋開 PR，也不列進 PR 本文〈要決定的事〉，因為那一節是 merge 之前要決定的。沒有新開的就不提

有總機時 owner 把確認的結果與建議跟 PR 連結一起傳給總機，由總機問，回答的原話傳回 owner。總機在整份 spec 驗收時自己開的，由它自己照這一節做，放進驗收完的那一則通知。使用者不在時照樣確認並給建議，列進最後的回報。

每一張在進度檔用 `waiting` 列記到哪裡，decision 一直寫 `既有問題 <issue>`，以最後一列為準：

| 什麼時候 | result |
|---|---|
| 剛開 issue | `open: 收尾第 5 步確認、給建議、問使用者` |
| 問了 (有總機時是傳給總機了)，why 寫確認的結果與建議，之後才重問得出來 | `open: 問了，等使用者回答` |
| 他說要修 | `open: 要修，另開 PR`，開工了寫 `closed: 要修，進度檔 <檔名>` |
| 他說先留著或關掉 | `closed: 先留著` 或 `closed: 關掉了` |

他回答之後把決定留言在那張 issue 上。說先留著的不再問第二次，說關掉就關掉並寫原因，這兩種寫回 tracker 不算叫停著的 owner 接著做。要修的照沒有 spec 的單張 ticket 做，那張 issue 就是 ticket，從最新的長期主線分 branch，由發現它的 session 做，因為它還記得細節。接手時，`closed: 要修` 寫的那份進度檔還沒收拾完的，照它接著做。有總機時照 [main-session.md](main-session.md) 第 3 節看空位，會跟還沒併的組改到同一個地方時由總機排順序。

## 使用者問起時，從他原本遇到的問題講起

他問「做了什麼」「做到哪裡」時才介紹，不論做完了還是做到一半。先重讀平時留下的材料，不憑記憶：spec 的問題描述、PR、CHANGELOG、交接留言、驗收報告與進度檔。用使用者看得到的行為講，不講程式裡的名稱，已經告訴過他的小事不用再列一次，照這個順序：

1. 原本遇到什麼問題
2. 現在比以前好在哪裡，平常的操作會變成怎樣，舉一個實際的例子
3. 哪裡變差了，例如多一個步驟、變慢、多花用量，以及哪些還沒證明
4. 要他決定什麼，PR 在哪裡

做到一半時，每一項都說清楚是哪一種：**驗收過** (進度檔或 spec issue 寫著驗收過的 commit)、**做完了還沒驗收過** (單位都是 `done`，只有寫的人與 reviewer 看過，或主要功能測不了)、**還沒做**。

## 過夜的工作做到開好 PR 為止

使用者要去睡或離開一陣子、交代你接著做時，照同一套流程，merge 與發版留給使用者。

沒有能做的工作之後，由主 session 請另一家的模型做紀錄檢查，因為同一家的模型會漏掉同樣的事。沒有別家可用就略過。交接留言先從 tracker 存成檔案，再把這些檔案、每一組的進度檔與 findings 檔的絕對路徑，以及每一組 `git log` 的範圍寫進問題檔，怎麼叫見 [external-models.md](external-models.md)，要它找出這四種：

- 沒有證據的決定，或證據對不上它寫的
- 跳過的驗證，或說做了卻看不出來的
- 現在看來有風險的選擇
- 使用者快速看過會漏掉的事

對話紀錄不給，因為裡面有跟這份工作無關的私人內容。找到的逐條查證，進度檔寫錯的由那一組的 owner 補一列更正。成立的寫進那一組的 PR，因為使用者早上看的是 PR：要他決定的進〈要決定的事〉，其他寫進〈證據〉還沒證明的。要修的照〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉做。

最後的回報寫：開好的 PR、自己做的決定與理由 (一條一行，只列 [pausing.md](pausing.md)〈什麼會暫停〉要直接告訴他的那種，也就是進度檔裡裁決那一列的 result 寫上「告訴使用者」的，他不在時在 window 說過的也列，因為他還沒看到)、待決問題、另開的既有問題 issue 與各自的建議，以及紀錄檢查裡查證後成立的，並寫是哪一個模型看的。

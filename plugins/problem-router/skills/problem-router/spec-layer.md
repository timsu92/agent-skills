# spec 層：從寫好 spec 到每一組 ticket 開出 PR

一份 spec 底下的 ticket 分成一組或好幾組，每一組有自己的 integration branch、自己的 ticket 迴圈，最後開一個 PR。好幾份 spec 可以同時各走各的。

## 開工對帳

開新的 spec 之前，PR 已經 merge 而還沒收拾的，照〈4. 告訴使用者，PR merge 之後收拾〉補做，因為 PR merge 的時候 agent 常常不在場：

- **issue**：查 tracker 上還開著、貼 `spec` 或 `ticket` 的
- **worktree**：查 `git worktree list`，不從 issue 找，因為 PR merge 時 issue 可能已經自動關了。只收路徑與 branch 都記在 `.problem-router/progress/` 某一份進度檔的 `worktree` 列的，那份進度檔所屬的組 PR 已經 merge 才刪

**完成判準**：PR 全部 merge 了的每一張 issue 都讀回來確認是關閉的，留下的 worktree 刪了，或告訴使用者為什麼沒刪。

## `/mattpocock-skills:to-spec`：spec 全文寫在 tracker 的 issue 上

請使用者貼這一行：

```
/mattpocock-skills:to-spec 照 problem-router 的 spec-layer.md：全文發在 issue 上，不另外寫檔案，範本之外多寫「依賴的外部行為」與「怎麼證明做完」兩節，可以寫檔案路徑，測試切入點不用問我，貼 ready-for-agent 與 spec，發完接著做架構
```

issue 的本文是唯一的一份 spec。範本的七節之外多三節：

- **依賴的外部行為**：這份 spec 要靠別人的東西 (函式庫、平台、命令列工具、規範) 怎麼表現才成立，一列一個假設，寫怎麼測的與測到的結果。還沒測過的先照 [clarify.md](clarify.md) 實測，測完才發 spec，因為前提錯了，寫完程式才發現就要重做
- **怎麼證明做完**：一列一個要驗證的功能，寫照使用者的方式怎麼操作、看到什麼才算完成，驗收時直接照它做
- **架構**：發完之後的下一步才寫

**spec 連 manual 與 ADR。** 設計的來由住在 manual，決策的理由住在 ADR，spec 引用它們，不重述。還沒寫成 ADR 的，理由先寫在 spec 並指定 ADR 的號碼，避開還開著的 spec 已經指定的，由實作它的 ticket 寫，因為同時做的 ticket 各自取號會撞。每個決策只寫在一個地方：

| 決策 | 落點 |
|---|---|
| 難以逆轉、有真實取捨的設計選擇 | ADR，manual 引用它，spec 再引用 |
| 大方向行為 | spec 的 Implementation Decisions |
| 模組與介面，也就是測試從哪裡切入 | spec 的架構 |
| 邊界與錯誤的分類（畸形輸入、缺欄位、格式錯） | ticket 的 acceptance criteria |

### 只有主 session 改 spec issue，每次修改留一則留言

主 session 是現在跟使用者對話、負責這份 spec 的那一個，原本的不在了就由接手的擔任，一次只有一個。更新本文會整份覆寫，兩個 session 同時改就會蓋掉對方的，所以其他 owner 發現 spec 要改時，請主 session 改，傳法見 [owners.md](owners.md)〈用 SendMessage 傳，要對方做事的都要求做完回報〉。

每次修改都先讀回 issue 現在的本文，改好寫回去，再留一則留言，寫改了什麼、為什麼。改到架構的介面時，還要在這份 spec 每一張還開著的 ticket 留言寫明新的介面，並通知每一組的 owner 轉告已經開工的實作者，因為開工之後不會再讀留言。

## 架構：切 ticket 之前，由主 session 先定案

spec 發出去之後直接接著做，不用使用者下指令。只有一張 ticket 的 spec 也做，因為實作與測試都從這裡定的介面開始。

設計由主 session 選。會改變使用者得到的功能，或比較都做完還分不出好壞、事後又很難改的，才照 [pausing.md](pausing.md) 問使用者。

1. **對整個改動畫兩種切法，照三個標準挑一種**：先讀過這次會動到的每個系統，再畫出兩種不同的模組、介面與資料形狀。標準出自 `pstack:architect`，不用另外讀它：
   - 每個狀態只有一個負責的人
   - 每件事只有一種做法
   - 呼叫的人需要知道的最少
2. **某個介面拿不定時，做好幾版來比**：照標準還選不出來時，照 `mattpocock-skills:codebase-design` 的 `DESIGN-IT-TWICE.md`，讓好幾個 subagent 各做一版差很多的設計。原文要先說明給使用者看、再逐版介紹，這裡都省略，由主 session 自己比較並選定
3. **大設計有爭議時，換成不同家的模型各做一版**：比完還有爭議，而且選錯要重做好幾張 ticket 時才做，因為同一家的模型會有同樣的盲點。把問題、限制與三個標準寫成一份檔案，不透露自己傾向哪一種，交給 Codex、Gemini 與一個 subagent，前兩個怎麼叫見同一個資料夾的 `external-models.md`。沒有回答的就少一版，兩家都沒有回答就用第 2 步的結果。照標準逐條比，選一版當底，再補進其他版較好的部分
4. **使用者或別的程式會直接使用的東西，先寫教學文件當目標**：例如新的指令、函式庫的公開 API、設定檔格式、HTTP 介面，只有 repo 內部會呼叫的不用。寫給第一次用的人看，從怎麼開始寫到最常做的事與出錯時會看到什麼，附上照抄就能跑的範例與預期輸出。寫起來很繞就回頭改介面。實作它的 ticket 再把文件搬到 repo 裡使用者會讀的位置，範例變成測試或「怎麼證明做完」的項目
5. **把結果寫進 spec issue 的架構一節**：
   - **模組與介面**：每個模組負責什麼，公開介面怎麼呼叫、回傳什麼、出錯時怎樣。測試也從這些介面切入，所以優先沿用既有的，越高層越好、越少越好，理想是一個
   - **每個狀態由誰負責**：一列一個狀態，寫唯一能改它的模組或角色
   - **共用的資料形狀**：不只一個模組會讀寫的格式
   - **會改的檔案**：每個檔案改什麼，不標行號，因為別的改動會讓它過期
   - **考慮過而不選的做法**：各寫一句理由。難以逆轉的由實作它的 ticket 寫成 ADR
   - **教學文件**：第 4 步寫的那一份

**完成判準**：整個改動逐條對過三個標準，架構一節的六項都寫了，沒有的寫「無」，每個公開介面都看得出怎麼呼叫與出錯時怎樣。

## `/mattpocock-skills:to-tickets`：照架構一節切，不問使用者怎麼切

一份 spec 只有一張 ticket 時跳過這一步，spec issue 本身就是那張 ticket，照 [SKILL.md](SKILL.md)〈種類標籤〉補貼標籤。

請使用者貼這一行，`<n>` 先換成 spec issue 的編號：

```
/mattpocock-skills:to-tickets #<n> 不用問我切法，照 spec 的架構一節與 problem-router 的 spec-layer.md 分組，每張多寫「會改的檔案」一節，可以寫檔案路徑，貼 ready-for-agent 與 ticket，發完把分組寫回 spec issue
```

ticket 寫端到端的行為與 acceptance criteria，加上連回 spec、manual、ADR 的連結。怎麼做由實作者決定，所以檔案路徑只出現在「會改的檔案」一節。

### 會改到同一個狀態或函式的放同一組

- **同一組**：照架構一節看，會改到同一個狀態或同一個函式的 ticket。分開做會互相卡住，或 merge 之後又要重改
- **不算同一組**：只是改到同一個大檔或共用文件，或在同一個註冊用的函式、清單裡各加幾行，因為改的是不同的地方，merge 時解得開，也不用重改
- **每組第一張是骨架**：做出這一組共用的函式，並接上一個真的呼叫者，從頭到尾跑得通。同組其他 ticket 都把它列為 blocker
- **大檔先拆**：好幾張 ticket 要改的檔案大到改動會交錯在一起時，先拆檔再改，拆的時候只搬程式、不改行為。分組照拆完之後的樣子判斷。只有一組要改它時，拆檔放在骨架那張最先做，好幾組都要改它時，拆檔自己成一組最先做，那一組不用骨架
- **共用文件各寫各的**：manual 由每張 ticket 寫自己改到的部分，先看目錄找到該寫的章節。衝突由後 merge 的那張解，解的時候重讀整節，因為兩邊各自都對，合起來可能重複或互相矛盾
- **版本號**：每一組只由第一張 ticket 調一次。好幾組時，照預計的 merge 順序替每一組選好遞增的號碼，寫在分組裡，因為兩組調成同一個號碼時 git 不會報衝突

### 每張 ticket 列出會改的檔案，開頭那一段照抄

照抄是因為實作者讀的是 ticket，不讀這份檔案：

```markdown
## 會改的檔案

做到一半要改清單外的檔案時，先看同一份 spec 其他 ticket 的這一節與別組的 worktree。別張正在改同一個狀態、函式或文件的同一節時，停下來回報 owner。沒有就直接改，並回報 owner 更新這裡。

- `<路徑>` (<改哪一部分>)
```

### 分組寫回 spec issue 的架構一節

一組一列，寫組名 (怎麼取見 [progress-file.md](progress-file.md))、照順序排的 ticket、跟別組的關係 (哪一張要等哪一組，或沒有)，以及這一組的版本號。之後的 session 靠它知道有哪幾組、各從哪張開始。

跨組的依賴只寫在這裡，不列成 ticket 的 blocker。寫上之前先看那一組有沒有直接或間接在等這一組，有的話由主 session 決定誰先做，不然兩邊會一直等下去。

**完成判準**：每條 user story 與「怎麼證明做完」的每一列都有 ticket 做，spec 裡每一項 `GLOSSARY.md`、ADR 與註解的改動都在某張 ticket 的 acceptance criteria，除了上面「不算同一組」的情況，沒有兩組改到同一個狀態或函式，每組第一張是骨架 (只拆檔的那一組除外)，分組已經寫回 spec issue。

## 授權

`to-tickets` 發布完、進 ticket 迴圈之前，向使用者一次問完這三項，這份 spec 的每一組都適用。spec issue 的留言裡已經有的不再問：

- **merge**：把做完的 ticket merge 回它那一組的 integration branch
- **關 ticket**：關掉做完的 ticket
- **開 PR**：push 每一組的 branch，並開 PR

merge 進長期主線與發版不在裡面，那兩件每次都由使用者做。

把使用者同意了什麼、哪一天同意的，留言在 spec issue 上，因為每一組的 owner 與之後接手的 session 只從那裡讀得到。沒有這則留言，每張 ticket 走到 merge 時都會照 [pausing.md](pausing.md) 暫停。

只有一組、而且 ticket 的 branch 兼當 integration branch 時三項都不用問：merge 由使用者按，ticket 等 PR merge 才關，而 push 這一組的 branch 與開 PR 只是把做完的東西交給他決定要不要 merge。

接下來，只有一組時主 session 自己當 owner，從下一節做起。有好幾組時照 [owners.md](owners.md) 替每一組開一個 owner，後面幾節由各個 owner 做。

## 開 integration branch

一組 ticket 一條，從長期主線分出來，命名見 `docs/agents/workflow.md`。另外替它開一個 worktree，之後 merge 都在那裡做，不動使用者的主 checkout：

```bash
git fetch origin
git worktree add --no-track <path> -b <integration branch> origin/<長期主線>
```

開好在進度檔記一列 `worktree`。沒有 `origin`，或本機的長期主線有還沒 push 的 commit 時，照 [ticket-layer.md](ticket-layer.md)〈一組只有一張 ticket 時，ticket 的 branch 兼當 integration branch〉的 `<base>` 那一項。一組只有一張 ticket、又不用等別組時，不開 integration branch，也見那一節。

## ticket 迴圈

每張 ticket 照 [ticket-layer.md](ticket-layer.md) 走完七步，每關掉或暫停一張就查一次 frontier：

**frontier**：這一組裡還開著、tracker 上的 blocker 都已關閉、分組寫它要等的組都做完並驗收過 (wayfinder 的 map 開了 PR 就算)、而且〈待決問題〉沒有未打勾那一行的 ticket。要等別組的，開工或接著做之前，那一組的 PR 還沒 merge 時先把那一組的 branch 併進這一組的 integration branch，不等使用者 merge。暫停的 ticket 不在 frontier 裡，辨認方式見 [pausing.md](pausing.md)〈暫停的 ticket 在 tracker 上〉。

frontier 空了而這一組還有開著的 ticket，要先看剩下的是不是都是暫停的 ticket 或被它們擋住的 ticket。是的話照 [pausing.md](pausing.md)〈session 什麼時候停〉停下來，列出待決問題。不是的話，在等分組裡寫明的那一組就繼續等，其他的代表依賴圖有環或某個 blocker 在別的 spec，請主 session 照 [pausing.md](pausing.md) 把問題寫在 spec issue 上。

**搶不搶外部資源**：固定名稱的 network namespace、介面、socket、port、資料庫這類，同時跑的兩組測試碰到同一份就會互相打掉。`docs/agents/workflow.md` 有寫的照它，沒寫的自己判斷，判斷結果在 spec issue 留一則 comment，其他組的 owner 才讀得到。這個判斷同時適用於同一組的 ticket 之間、跟別組之間，以及跟別份 spec 之間。

### 一次一張還是並行

frontier 上有好幾張 ticket，而且它們的測試彼此不搶外部資源、結果不影響彼此、實作項目不互相依賴時，**並行**。其他情況**一次一張**，取 frontier 裡、ticket 清單排最前面的那張。

並行時 owner 同時派好幾個實作者，每張 ticket 各自的 worktree、各自走七步。merge 回 integration branch 仍然一次一張，見 [ticket-layer.md](ticket-layer.md)〈6. 併入 integration branch 最新的內容，測試綠了才 merge 回去〉。

**跟別組或別份 spec 同時跑時**，會搶外部資源的那幾組測試要排隊跑。

## 收尾：一組 ticket 都走完七步，開一個 PR

這一組的每張 ticket 都走完 [ticket-layer.md](ticket-layer.md) 的七步才進來，照順序做下面四步，每做完一步先在進度檔記一列，再做下一步。spec issue 本文的〈待決問題〉有一行沒打勾時不往下走，見 [pausing.md](pausing.md)。

### 1. 整個 PR 的 final review

這一組只有一張 ticket 或是小變更時跳過，因為 ticket 的 review 看的就是同一份 diff。

好幾張 ticket 時，對這一組從長期主線分出來之後的全部改動跑 `mattpocock-skills:code-review`，它看得到單張 ticket 看不到的東西，例如兩張 ticket 各寫了一份一樣的邏輯。Spec 那一軸只對照這一組的 ticket，不然別組還沒做的會被報成漏做。兩個 sub-agent 的 prompt 都附上 [findings.md](findings.md)〈派 reviewer 時附上的回報欄位〉那一段。

同一個回合也跑 Codex，之後的分類、一次修完與 re-review 都照 [ticket-layer.md](ticket-layer.md)〈5. 一位獨立 reviewer 加 Codex 同時看，一次修完，再只看修正的範圍〉，三處不同：`--base` 是長期主線 (寫法照〈開 integration branch〉)、`--spec` 給 spec 與這一組的每張 ticket、檔名開頭用 `final`。

### 2. 整份 spec 只跑一次的測試

跑 `docs/agents/workflow.md` 標明「整份 spec 只跑一次」的那些，沒有就跳過。小變更沒有 spec，也跳過。

### 3. 開 PR，第一屏讓使用者判斷能不能 merge

push 這一組的 branch、開 PR，base 是長期主線。這是流程的一部分，不用再問。**merge 由使用者按。**

PR 開在哪裡、用什麼指令，照 `docs/agents/issue-tracker.md`。tracker 是本地 markdown 時，PR 是 `docs/PR/` 底下的一個檔案。

使用者不會逐行讀程式碼，只花幾分鐘判斷要不要 merge，所以本文 40 行以內，只有下面四節，各用一個 `##` 標題，標題文字就是粗體的那幾個字：

- **行為的前後對照**：以前會怎樣，現在會怎樣，用使用者看得到的行為寫。圖或 diff 的畫法從 `mattpocock-skills:pr` 的 Summary 一節挑最小的一種，它的其他節不用
- **要決定的事**：findings 裡寫著要使用者決定的每一條，加上其他 merge 之前要決定的，一條一行，沒有就寫「無」。自己裁決掉的只放留言
- **證據**：在哪裡、怎麼跑、看到什麼結果，讓人相信上面的行為是真的
- **影響範圍**：這次的 diff 以外哪裡可能跟著變，怎麼確認沒壞

四節裡的數字與輸出都來自自己剛跑的結果，不從別人的回報抄。

四節之後是連到留言的一行，再一行 `Closes #<n>`，寫這一組的 ticket，整份 spec 只有這一組時加上 spec issue，寫法見〈引用 issue〉。

PR 的留言放這兩項：

- 跟 spec 不一樣的地方、裁決、誤報與沒修的 Minor，一條一行，材料是各張 ticket 的交接留言
- 完整的 review 報告，也就是 `.problem-router/reviews/<組名>/` 裡 reviewer、Codex 與 findings 的每一份檔案全文，因為那個資料夾不進版控，使用者從 PR 看不到

本文與留言貼出去之前，把本機的絕對路徑 (包括 `/tmp` 底下的)、session 的識別碼，以及 `docs/agents/workflow.md` 列的都遮掉。

PR 開了之後又 push 的改動，另外留一則留言寫改了什麼、為什麼，已經看過的人才知道差在哪裡。

### 4. 告訴使用者，PR merge 之後收拾

告訴使用者這一組完成了什麼、PR 在哪裡，然後接著做其他工作，不停下來等 merge。

PR merge 之後照〈關 issue〉關掉這一組還開著的 issue，照 [ticket-layer.md](ticket-layer.md) 第 7 步刪掉這一組留著的 worktree。spec issue 等每一組的 PR 都 merge 了才關。merge 時 agent 不在場的，由下一份 spec 的〈開工對帳〉補。

**收尾的完成判準**：每條 finding 都有歸類，整份 spec 只跑一次的測試綠，PR 已開，本文有上面四節、留言有上面兩項，使用者已經知道 PR 在哪裡。

## 關 issue

照 `docs/agents/issue-tracker.md` 的方式關，不假設是哪一種 tracker。關完讀回 issue 的狀態，確認真的關了。

**`Closes #N` 只在 PR merge 進 default branch 時自動關 issue。** PR 的 base 是長期主線或 integration branch 時它不會觸發，所以這條 pipeline 上的 issue 一律明確關掉，`Closes #N` 留著讓 `mattpocock-skills:code-review` 的 Spec 軸回溯。

## 引用 issue

這條 pipeline 上寫的 `#N`、`Closes #N`、`Refs #N` (commit 訊息、PR body 與它的 ticket 清單、comment)，issue 跟它在同一個 repo 時就這樣寫。不在同一個 repo 時，`#N` 連到的是所在 repo 的同號 issue，所以改用 tracker 的跨 repo 寫法，讓連結連得到。有短寫法就不寫完整網址：

- **GitHub**：`<owner>/<repo>#N`，同一個 owner 底下的 repo 也要寫 owner。關鍵字照樣有效，例如 `Closes <owner>/<repo>#N`
- **GitLab**：同一個 namespace 底下寫 `<project>#N`，其他 namespace 寫 `<namespace>/<project>#N`。關鍵字照樣有效
- **issue 在另一個平台或另一台主機**：只有完整網址連得到。關鍵字不會關掉那一邊的 issue，所以照〈關 issue〉明確關
- **本地 markdown**：issue 沒有 GitHub 或 GitLab 上的編號，同一個 repo 也不能寫成 `#N`，照 `docs/agents/issue-tracker.md` 的〈連結〉寫：檔案之間連結文字寫 `#N`、目標是檔案，commit 訊息寫檔案路徑。關鍵字不會關 issue，所以照〈關 issue〉明確關

`docs/agents/workflow.md` 有自己的引用寫法時照它。

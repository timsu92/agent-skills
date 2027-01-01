# spec 層：從寫好 spec 到每一組 ticket 開出 PR

一份 spec 底下的 ticket 分成一組或好幾組，每一組有自己的 integration branch、自己的 ticket 迴圈，最後開一個 PR。好幾份 spec 可以同時各走各的。

## 開工對帳

開新的 spec 之前，PR 已經 merge 而還沒收拾的，照〈5. 告訴使用者，PR merge 之後收拾〉補做，因為 PR merge 的時候 agent 常常不在場：

- **issue**：查 tracker 上還開著、貼 `spec` 或 `ticket` 的
- **worktree**：查 `git worktree list`，不從 issue 找，因為 PR merge 時 issue 可能已經自動關了。只收路徑與 branch 都記在 `.problem-router/progress/` 某一份進度檔的 `worktree` 列的，那份進度檔所屬的組 PR 已經 merge 才刪
- **prototype**：查 `.problem-router/prototypes/`，對得出是哪一張 spec 或小變更 issue、而那張已經關掉的資料夾，照〈關 issue〉刪

**完成判準**：PR 全部 merge 了的每一張 issue 都讀回來確認是關閉的，留下的 worktree 與該刪的 prototype 刪了，或告訴使用者為什麼沒刪。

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

設計由主 session 選。會改掉使用者說過的，或比較都做完還分不出好壞、事後又很難改的，才照 [pausing.md](pausing.md) 問使用者。架構替他補上、他感覺得到的行為，照下一節處理。

1. **對整個改動畫兩種切法，照三個標準挑一種**：先讀過這次會動到的每個系統，再畫出兩種不同的模組、介面與資料形狀。標準出自 `pstack:architect`，不用另外讀它：
   - 每個狀態只有一個負責的人
   - 每件事只有一種做法
   - 呼叫的人需要知道的最少
2. **某個介面拿不定時，做好幾版來比**：照標準還選不出來時，照 `mattpocock-skills:codebase-design` 的 `DESIGN-IT-TWICE.md`，讓好幾個 subagent 各做一版差很多的設計。原文要先說明給使用者看、再逐版介紹，這裡都省略，由主 session 自己比較並選定
3. **大設計有爭議時，換成不同家的模型各做一版**：比完還有爭議，而且選錯要重做好幾張 ticket 時才做，因為同一家的模型會有同樣的盲點。把問題、限制與三個標準寫成一份檔案，不透露自己傾向哪一種，交給 Codex、Gemini 與一個 subagent，前兩個怎麼叫見 [external-models.md](external-models.md)。沒有回答的就少一版，兩家都沒有回答就用第 2 步的結果。照標準逐條比，選一版當底，再補進其他版較好的部分
4. **使用者或別的程式會直接使用的東西，先寫教學文件當目標**：例如新的指令、函式庫的公開 API、設定檔格式、HTTP 介面，只有 repo 內部會呼叫的不用。寫給第一次用的人看，從怎麼開始寫到最常做的事與出錯時會看到什麼，附上照抄就能跑的範例與預期輸出。寫起來很繞就回頭改介面。實作它的 ticket 再把文件搬到 repo 裡使用者會讀的位置，範例變成測試或「怎麼證明做完」的項目
5. **把結果寫進 spec issue 的架構一節**：
   - **模組與介面**：每個模組負責什麼，公開介面怎麼呼叫、回傳什麼、出錯時怎樣。測試也從這些介面切入，所以優先沿用既有的，越高層越好、越少越好，理想是一個
   - **每個狀態由誰負責**：一列一個狀態，寫唯一能改它的模組或角色
   - **共用的資料形狀**：不只一個模組會讀寫的格式
   - **會改的檔案**：每個檔案改什麼，不標行號，因為別的改動會讓它過期
   - **考慮過而不選的做法**：各寫一句理由。難以逆轉的由實作它的 ticket 寫成 ADR
   - **教學文件**：第 4 步寫的那一份

**完成判準**：整個改動逐條對過三個標準，架構一節的六項都寫了，沒有的寫「無」，每個公開介面都看得出怎麼呼叫與出錯時怎樣。

## 切 ticket 之前：替使用者補上而要先問的行為，他同意了才往下

寫 spec 與定架構時會補上使用者沒說過的行為，例如什麼時候停下、用量怎麼花、輸入格式錯時怎麼辦。架構寫完之後，把 spec 全文 (含架構一節) 對照他說過的話 (設計草稿、記下的決定、對話裡的回答)，找出他感覺得到而沒說過的，找不到他說過的依據就當成他沒說過。其中要先問的 (見 [pausing.md](pausing.md)〈什麼會暫停〉) 一次列給他，每一項寫用起來會怎樣與代價。小事寫進 spec 就算記下來了，要直接告訴他的當場說，不等他同意。只有一張 ticket 而跳過 to-tickets 的 spec 也一樣。

他要改的照〈只有主 session 改 spec issue，每次修改留一則留言〉改。他同意了才往下，並在 spec issue 留言寫他同意了哪幾項、哪一天同意的，留言裡已經有的不再問。沒有要先問的就直接往下。

## `/mattpocock-skills:to-tickets`：照架構一節切，不問使用者怎麼切

一份 spec 只有一張 ticket 時跳過這一步，spec issue 本身就是那張 ticket，照 [SKILL.md](SKILL.md)〈種類標籤〉補貼標籤。

請使用者貼這一行，`<n>` 先換成 spec issue 的編號：

```
/mattpocock-skills:to-tickets #<n> 不用問我切法，照 spec 的架構一節與 problem-router 的 spec-layer.md 分組，每張多寫「會改的檔案」一節，可以寫檔案路徑，貼 ready-for-agent 與 ticket，發完把分組寫回 spec issue
```

ticket 寫端到端的行為與 acceptance criteria，加上連回 spec、manual、ADR 的連結。acceptance criteria 要從 spec 推得出來，推不出來而使用者感覺得到的照上一節分，要先問的問他，小事照建議寫進去。怎麼做由實作者決定，所以檔案路徑只出現在「會改的檔案」一節。

### 會改到同一個狀態或函式的放同一組

- **同一組**：照架構一節看，會改到同一個狀態或同一個函式的 ticket。分開做會互相卡住，或 merge 之後又要重改
- **不算同一組**：只是改到同一個大檔或共用文件，或在同一個註冊用的函式、清單裡各加幾行，因為改的是不同的地方，merge 時解得開，也不用重改
- **每組第一張是骨架**：做出這一組共用的函式，並接上一個真的呼叫者，從頭到尾跑得通。同組其他 ticket 都把它列為 blocker
- **大檔先拆**：好幾張 ticket 要改的檔案大到改動會交錯在一起時，先拆檔再改，拆的時候只搬程式、不改行為。分組照拆完之後的樣子判斷。只有一組要改它時，拆檔放在骨架那張最先做，好幾組都要改它時，拆檔自己成一組最先做，那一組不用骨架
- **共用文件各寫各的**：manual 由每張 ticket 寫自己改到的部分，先用 `doc-formats:reading-obsidian-markdown` 印出目錄，找到該寫的章節。衝突由後 merge 的那張解，解的時候重讀整節，因為兩邊各自都對，合起來可能重複或互相矛盾
- **版本號**：每一組只由第一張 ticket 調一次。好幾組時，照預計的 merge 順序替每一組選好遞增的號碼，寫在分組裡，因為兩組調成同一個號碼時 git 不會報衝突
- **verify skill**：好幾組都改到同一個操作介面，而 repo 還沒有它的 verify skill 時，指定一組建，因為各建一支一定衝突。分組裡寫哪一組建 `verify-<名稱>`、其他組各補 `features/` 的哪個檔案，建的那一組寫索引時把它們也列進去，見 [acceptance.md](acceptance.md)〈每個操作介面一支 verify skill，審 PR 之前先補好〉

### 每張 ticket 列出會改的檔案，開頭那一段照抄

照抄是因為實作者讀的是 ticket，不讀這份檔案：

```markdown
## 會改的檔案

做到一半要改清單外的檔案時，先看同一份 spec 其他 ticket 的這一節與別組的 worktree。別張正在改同一個狀態、函式或文件的同一節時，停下來回報 owner。沒有就直接改，並回報 owner 更新這裡。

- `<路徑>` (<改哪一部分>)
```

### 分組寫回 spec issue 的架構一節

一組一列，寫組名 (怎麼取見 [progress-file.md](progress-file.md))、照順序排的 ticket、跟別組的關係 (哪一張要等哪一組，或沒有)、這一組的版本號，以及 verify skill 由誰建。之後的 session 靠它知道有哪幾組、各從哪張開始。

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

接下來，只有一組時主 session 自己當 owner，從下一節做起。有好幾組時主 session 照 [main-session.md](main-session.md) 當總機，每一組從下一節到〈收尾〉由它的 owner 做。

## 開 integration branch

一組 ticket 一條，從長期主線分出來，命名見 `docs/agents/workflow.md`。另外替它開一個 worktree，之後 merge 都在那裡做，不動使用者的主 checkout：

```bash
git fetch origin
git worktree add --no-track <path> -b <integration branch> origin/<長期主線>
```

開好在進度檔記一列 `worktree`。沒有 `origin`，或本機的長期主線有還沒 push 的 commit 時，照 [ticket-layer.md](ticket-layer.md)〈一組只有一張 ticket 時，ticket 的 branch 兼當 integration branch〉的 `<base>` 那一項。一組只有一張 ticket、又不用等別組時，不開 integration branch，也見那一節。

## ticket 迴圈

每張 ticket 照 [ticket-layer.md](ticket-layer.md) 走完七步，每關掉或暫停一張就查一次 frontier：

**frontier**：這一組裡還開著、tracker 上的 blocker 都已關閉 (是同一份 spec 別組的 ticket 時，那一組驗收過就算，也當成要等的組)、分組寫它要等的組都做完並驗收過 (wayfinder 的 map 開了 PR 就算)、而且〈待決問題〉沒有未打勾那一行的 ticket。要等別組的，開工或接著做之前先照〈用到前面那一組的程式碼時，併它的 branch，不等使用者 merge〉併進來。暫停的 ticket 不在 frontier 裡，辨認方式見 [pausing.md](pausing.md)〈暫停的 ticket 在 tracker 上〉。

frontier 空了而這一組還有開著的 ticket，要先看剩下的是不是都是暫停的 ticket 或被它們擋住的 ticket。是的話照 [pausing.md](pausing.md)〈session 什麼時候停〉停下來，列出待決問題。不是的話，在等分組裡寫明的那一組就繼續等，其他的代表依賴圖有環或某個 blocker 在別的 spec，請主 session 照 [pausing.md](pausing.md) 把問題寫在 spec issue 上。

**搶不搶外部資源**：固定名稱的 network namespace、介面、socket、port、資料庫這類，同時跑的兩組測試碰到同一份就會互相打掉。`docs/agents/workflow.md` 有寫的照它，沒寫的自己判斷，判斷結果在 spec issue 留一則 comment，其他組的 owner 才讀得到。這個判斷同時適用於同一組的 ticket 之間、跟別組之間，以及跟別份 spec 之間。

### 用到前面那一組的程式碼時，併它的 branch，不等使用者 merge

**前面那一組**是分組寫明要等的，什麼時候能併，看它是哪一種：

- **一組 ticket**：spec issue 上主 session 替它留的最新一則驗收留言，標題是「驗收過」，不是「還沒驗收過」，見 [acceptance.md](acceptance.md)〈主 session 對照原始輸出，逐項判斷過了沒有〉。併留言寫的那個 commit，不用自己再驗一次
- **wayfinder 的 map**：開了 PR 就能併，因為裡面只有文件。併它的 branch 最新的 commit

**怎麼併**：不論什麼時候都用〈收尾〉第 1 步那一段指令併入，跑完整測試 (已經驗收過而重併的，照 [acceptance.md](acceptance.md)〈併進來的內容沒變，就沿用驗收結論〉先比對，沒有差別就不跑)，再替併進來的每一組在進度檔記一列，phase 寫 `upstream`，decision 寫哪一組，evidence 寫它的 commit。

**再併一次的時機**：主 session 通知它又改了，或它的 PR merge 了。這一組已經在〈收尾〉的，照 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉做。

### 一次一張還是並行

frontier 上有好幾張 ticket，而且它們的測試彼此不搶外部資源、結果不影響彼此、實作項目不互相依賴時，**並行**。其他情況**一次一張**，取 frontier 裡、ticket 清單排最前面的那張。

並行時 owner 同時派好幾個實作者，每張 ticket 各自的 worktree、各自走七步。merge 回 integration branch 仍然一次一張，見 [ticket-layer.md](ticket-layer.md)〈6. 併入 integration branch 最新的內容，測試綠了才 merge 回去〉。

**同時在做的最多 3 張**，從派實作者算到 merge 回 integration branch，暫停的不算，因為同時做的越多，額度用得越快。暫停的那一張有了回答也要有空位才接著做，有空位時先做它，再派新的。只有一組、主 session 自己當 owner 時也一樣。

**跟別組或別份 spec 同時跑時**，會搶外部資源的那幾組測試要排隊跑。

## 收尾：一組 ticket 都走完七步，驗收過才開 PR

照順序做下面五步，每做完一步先在進度檔記一列，再做下一步。spec issue 本文的〈待決問題〉有跟這一組有關、還沒打勾的，就不往下走，見 [pausing.md](pausing.md)，只有問「主要功能測不了」的那一題照樣往下。

### 1. 併入最新的內容，定出 `<PR base>`，補好 verify skill

`<PR base>` 是審查時的起點，也就是長期主線加上前面那幾組 (見〈用到前面那一組的程式碼時，併它的 branch，不等使用者 merge〉)，只用長期主線的話，它們的改動會一起被審。在這一組 branch 的 worktree 做，先確認 `git status` 是乾淨的，沒有 `origin` 時照〈開 integration branch〉：

```bash
git fetch origin &&
git switch --detach origin/<長期主線> &&
git merge -s ours --no-edit <它的 PR 最後的 commit> &&   # 已經 merge 的，每一組一行
git merge --no-edit <前面那一組的 commit> &&             # 還沒 merge 的，每一組一行
git rev-parse HEAD &&                                    # 這就是 <PR base>
git switch <這一組的 branch> &&
git merge --no-edit <PR base>
```

沒有前面那一組就拿掉那兩種行。哪一行有衝突就在那裡解完並 commit，再從下一行接著做。`<PR base>` 在進度檔記一列，phase 寫 `pr-base`，evidence 寫它，在它裡面解過衝突的 merge commit 也寫上，審的時候才找得到解法。

`-s ours` 只記下「這一組併過了」，內容以長期主線為準。少了它，用 squash 或 rebase 進去的那一組，在主線上後來刪掉的東西會不出聲地跑回來，所以：

- **已經 merge 的都列，而且排在還沒 merge 的前面**：這一組開工前就 merge 的，與前面那一組自己在等的，也都算
- **commit 從 PR 上查，不拿那條 branch 最新的**：merge 之後才多出來的 commit 會被當成已經在主線上，它的改動就不見了，所以那些要另外開 PR

看一次 `git diff --stat <PR base>...HEAD`，有不是這一組改的檔案就先查原因。主線刪掉又加回來的東西，會不報衝突地被這一組再刪一次，這種從 `<PR base>` 還原。

跑完整測試，紅了照 [ticket-layer.md](ticket-layer.md) 第 3 步分，那裡的 `<base>` 換成長期主線而不是 `<PR base>`，因為解衝突弄壞的在 `<PR base>` 上也會紅。既有問題照 [findings.md](findings.md) 分類，分到不修的才不修，其他紅的都派一個 subagent 修，再照 [acceptance.md](acceptance.md)〈每個操作介面一支 verify skill，審 PR 之前先補好〉補齊。

### 2. 審整個 PR

這一組的交接留言寫著「spec 還沒改：<哪一句>」時，先從 tracker 讀 spec issue，確認每一句都改好了，還沒改的請主 session 現在改，照 [owners.md](owners.md)〈要等主 session 做完才能往下時，不默默停著〉等它改好才往下，不然 Spec 那份會拿舊的 spec 對照。

再照 [acceptance.md](acceptance.md)〈審整個 PR：該跑的同時派出去，一次修完〉。

### 3. 驗收

照 [acceptance.md](acceptance.md)〈驗收：沒寫過的人照使用者的方式操作一次〉。

整份 spec 只有這一組時 (map 不算)，這就是整份 spec 的驗收，所以要驗的是〈怎麼證明做完〉的每一列，owner 也跑 `docs/agents/workflow.md` 標明「整份 spec 只跑一次」的測試，輸出存進同一個 `verify-<k>/`，之後又修過就重跑。有好幾組時，那些測試留到〈整份 spec 的驗收〉，小變更不跑。

### 4. 開 PR

照 [acceptance.md](acceptance.md)〈PR：第一屏 40 行以內，讓使用者幾分鐘就能決定要不要 merge〉。

### 5. 告訴使用者，PR merge 之後收拾

照 [acceptance.md](acceptance.md)〈通知：一組驗收過、PR 開好就說一聲，說完接著做〉。說之前先在進度檔記這一步，result 寫 `next: PR merge 之後收拾`，因為說完可能就沒有下一個回合。這一組這次另開過既有問題的 issue 時，照 [acceptance.md](acceptance.md)〈這次另開的既有問題 issue，PR 開好時連同建議問使用者〉放在同一則訊息問。

自己一組接一組帶的主 session 在這裡接整份 spec 的驗收：有好幾組，每一組最新的一則驗收留言都是「驗收過」，而整份 spec 的驗收還沒開始 (主 session 自己的 `<spec 編號>-acceptance.tsv` 沒有 `worktree` 那一列)，就做〈整份 spec 的驗收〉。最後一則「驗收過」是之後才補上的也一樣。已經開始而退回這一組修的，回到它的第 3 點接著做。

PR merge 之後，有別組併過這一組的，由主 session 通知它們再併一次。這一組的 owner 照〈關 issue〉關掉這一組還開著的 issue，照 [ticket-layer.md](ticket-layer.md) 第 7 步刪掉這一組留著的 worktree。收拾完不用再記一列，看 tracker 與 `git worktree list` 就知道做完了沒有。spec issue 由主 session 照〈關 issue〉關，等每一組的 PR 都 merge、`另開小變更` 的列都 `closed`，而且照〈全部 merge 之後，內容跟驗收過的不一樣才再驗一次〉比對過才關。merge 時 agent 不在場的，由下一份 spec 的〈開工對帳〉補。

## 整份 spec 的驗收：每一組都驗收過之後，使用者 merge 之前

只有一組時跳過，wayfinder 的 map 不算一組。每一組單獨都對，合在一起不一定對，而在 merge 之前找到的問題還能退回那一組修，所以每一組最新的一則驗收留言都是「驗收過」時，由主 session 做：

1. **併在一起**：照〈開 integration branch〉從長期主線另開一條 branch 與 worktree，名稱最後一段用 `<spec 編號>-acceptance`，PR 已經 merge 的 (map 也要 merge 了才算) 先照〈收尾〉第 1 步 `-s ours` 那一行記下，再依預計的 merge 順序併入其他組最新那一則寫的 commit。進度檔與報告照這個名稱放。它不 push，也不開 PR。兩組衝突時不在這裡解，由後 merge 的那一組把先 merge 的當成前面那一組併進去解，並把這個關係寫回 spec issue 的分組，先 merge 的又改時才知道要通知誰
2. **檢查三件事**，每做完一件就在進度檔記一列 `step`，evidence 寫檢查的 commit 與報告或輸出的路徑，result 的 `next:` 列出還沒做的，壓縮之後才只補那幾件：
   - **測試**：完整測試，加上 `docs/agents/workflow.md` 標明「整份 spec 只跑一次」的
   - **verify**：照 [acceptance.md](acceptance.md)〈驗收：沒寫過的人照使用者的方式操作一次〉派新的驗收者，項目是〈怎麼證明做完〉的每一列
   - **Spec**：派一個沒寫過的 subagent，用 `mattpocock-skills:code-review` 給 Spec 那個 subagent 的寫法，拿整份 spec 與它的每一則留言，對照合在一起的程式與每一組的 `git diff <它的 PR base>...<驗收過的 commit>`。不跟長期主線比，因為先 merge 的組已經在裡面，會被報成漏做
3. **有問題退回那一組修**：照 [findings.md](findings.md) 分類，整份寫成 `.problem-router/reviews/<spec 編號>-acceptance/final-findings-<k>.md`，`<k>` 從 1 開始，每條寫清楚屬於哪一組。再照 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉修，由誰修、怎麼併看那一組的 PR merge 了沒有，在 tracker 上查。兩種都是驗收過就併，不等使用者 merge，併完重跑完整測試、沒過的與碰到的：
   - **還沒 merge**：主 session 先自己留「還沒驗收過」(什麼時候要留、寫什麼見那一節第 1 點)，並請使用者先不要按那個 PR 的 merge。兩件做完才交給那一組的 owner，訊息寫 findings 檔的路徑，以及已經請使用者先不要按。修好把新的 commit 併進來
   - **已經 merge**：主 session 照那一節開頭另開 PR 修，屬於它的寫進那個小變更的 issue。把它當成多出來、排在最後的一組。先用 `git -C <驗收的 worktree> fetch origin && git -C <驗收的 worktree> reset --hard origin/<長期主線>` 清掉那條 branch，再到那個 worktree 照第 1 點重併：原本那個 PR 用 `-s ours` 記下，新的還沒 merge 就併它最後的 commit，已經 merge 就也用 `-s ours`。主線多出來的改動碰到的也重跑
4. **都過了**：在 spec issue 留一則留言，寫整份 spec 驗收過的 commit，再照 [acceptance.md](acceptance.md)〈通知：一組驗收過、PR 開好就說一聲，說完接著做〉說一次

### 全部 merge 之後，內容跟驗收過的不一樣才再驗一次

由主 session 比對驗收過的 commit 與長期主線，只有一組時用那一組的：

```bash
git fetch origin && git diff --stat <驗收過的 commit> origin/<長期主線>
```

本地 markdown 的 issue 與 PR 檔不算差別。有差別就在長期主線上重做上面的第 2 點，找到問題照 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉開頭另開一個小變更的 PR。最後刪掉為了整份 spec 驗收開的 worktree 與 branch。

## 關 issue

照 `docs/agents/issue-tracker.md` 的方式關，不假設是哪一種 tracker。關完讀回 issue 的狀態，確認真的關了。

**spec issue 關掉之後，主 session 刪掉這個主題的 prototype。** 沒有 spec 的小變更在它的 issue 關掉之後做。先確認 `.problem-router/prototypes/<主題>/` 的 `NOTES.md` 與 prototype 的結論都已經寫進 ticket、spec 或 ADR，沒寫的先補，再刪掉那個資料夾。它是這條流程自己建的工作檔，所以不用問使用者。同一個主題還有 spec 沒發出去，或別的 spec 或 map 沒結束時先不刪。裡面有看不出是這條流程放的檔案時，整個資料夾留著並告訴使用者，因為刪了救不回來。

**`Closes #N` 只在 PR merge 進 default branch 時自動關 issue。** PR 的 base 是長期主線或 integration branch 時它不會觸發，所以這條 pipeline 上的 issue 一律明確關掉，`Closes #N` 留著讓 `mattpocock-skills:code-review` 的 Spec 軸回溯。

## 引用 issue

這條 pipeline 上寫的 `#N`、`Closes #N`、`Refs #N` (commit 訊息、PR body 與它的 ticket 清單、comment)，issue 跟它在同一個 repo 時就這樣寫。不在同一個 repo 時，`#N` 連到的是所在 repo 的同號 issue，所以改用 tracker 的跨 repo 寫法，讓連結連得到。有短寫法就不寫完整網址：

- **GitHub**：`<owner>/<repo>#N`，同一個 owner 底下的 repo 也要寫 owner。關鍵字照樣有效，例如 `Closes <owner>/<repo>#N`
- **GitLab**：同一個 namespace 底下寫 `<project>#N`，其他 namespace 寫 `<namespace>/<project>#N`。關鍵字照樣有效
- **issue 在另一個平台或另一台主機**：只有完整網址連得到。關鍵字不會關掉那一邊的 issue，所以照〈關 issue〉明確關
- **本地 markdown**：issue 沒有 GitHub 或 GitLab 上的編號，同一個 repo 也不能寫成 `#N`，照 `docs/agents/issue-tracker.md` 的〈連結〉寫：檔案之間連結文字寫 `#N`、目標是檔案，commit 訊息寫檔案路徑。關鍵字不會關 issue，所以照〈關 issue〉明確關

`docs/agents/workflow.md` 有自己的引用寫法時照它。

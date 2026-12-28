# 好幾組 ticket 時主 session 當總機，owner 一個接一個開

**總機**就是主 session，也就是有好幾組時它的另一個名字。它自己不帶組，留著決定什麼時候開哪一組、回答 owner 決定不了的事、改 spec issue、在組與組之間轉告。每個 owner 是使用者的 tmux 裡一個 window 的獨立 session，使用者看得到，也能直接打字進去。傳訊息、等結果與訊息送不到怎麼辦，照 [owners.md](owners.md)〈用 SendMessage 傳，要對方做事的都要求做完回報〉與〈要等主 session 做完才能往下時，不默默停著〉。

這些情況不開 owner，由主 session 自己當：

- **只有一組**
- **主 session 不在 tmux 裡、跑在 Codex 裡，或 `tmux show-options -gv default-shell` 不是 zsh 或 bash**：照分組的順序一組做完再做下一組，前一組只剩暫停的 ticket 時先做下一組。下面只做第 1 節

## 誰決定什麼：總機只決定從 spec 推得出的事，推不出的問使用者

| 要決定的事 | 誰決定 |
|---|---|
| 不屬於 [pausing.md](pausing.md)〈什麼會暫停〉的事 | owner 裁決，記在進度檔 |
| 屬於它，但是從整份 spec 與 ticket 推得出答案 | 總機，決定與理由留言在那張 ticket |
| 組與組誰先做、分組與 spec 本文怎麼改、哪一組什麼時候開或接著做 | 總機 |
| 總機推不出來，或會改變使用者要的東西 | 使用者，照 [pausing.md](pausing.md)〈待決問題〉寫下來 |
| 動手之前一定要有同意的事，merge 進長期主線與發版也算 | 使用者，總機與 owner 都不能代 |

## 1. 先把只在對話裡談過的寫進 spec

owner 看不到主 session 的對話，主 session 自己之後也會被壓縮。所以開 owner 之前，前期討論過的決定與理由，還沒寫進 spec issue 或 ADR 的先補進 spec issue。使用者同意過的事照 [spec-layer.md](spec-layer.md)〈授權〉留在 spec issue 上。

## 2. 每一組寫一份第一則指示

存成主 checkout 的 `.problem-router/owners/<組名>.md`。組名與主 checkout 怎麼找見 [progress-file.md](progress-file.md)。

主 session 的名字用這個指令查，因為沒有自己取名時是 Claude Code 給的：

```bash
claude agents --json | python3 -c 'import json,os,sys; print(next(s["name"] for s in json.load(sys.stdin) if s.get("sessionId") == os.environ["CLAUDE_CODE_SESSION_ID"]))'
```

指示照這個寫，`<>` 裡的都換掉：

```markdown
你是 spec <#n> 的〈<組名>〉這一組的 owner。先用 Skill 工具叫 problem-router:problem-router，讀它的 owners.md、ticket-layer.md，以及 spec-layer.md 的〈開 integration branch〉與〈ticket 迴圈〉，再帶這一組的每一張 ticket 走完七步，全部做完接 spec-layer.md 的〈收尾〉。

- **spec**：<在哪裡、怎麼讀>，分組在架構一節
- **這一組的 ticket**：<照順序列出編號>，<哪一張要等哪一組，或「不用等別組」>
- **branch**：integration branch 是 <名稱，或「ticket 的 branch 兼當，見 ticket-layer.md」>，從 <長期主線> 開，<還沒開或已經開在哪個 worktree>
- **進度檔**：<完整路徑>
- **使用者已經同意，不用再問**：<照授權那則留言逐項寫，附那則留言的連結，tracker 沒有留言連結時寫檔案與日期>。不包含 merge 進長期主線與發版
- **總機**：主 session，名字是 `<名字>`。你決定不了的事、spec issue 要改的地方、要讓別組知道的事，都用 SendMessage 傳給它。這一組剩 1 張 ticket 時、停下來時、做完時也告訴它
- **spec 與 ticket 沒寫，但是你要知道的**：<例如使用者指定實作者用哪個模型。沒有就刪掉這一行>
```

使用者的同意要寫在這裡，因為 owner 之後收到的訊息都來自別的 session，不算使用者同意。

## 3. 平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個

同時做的 ticket 越多，額度用得越快，所以不一次全開，同時**在做事**的 owner 最多 2 個。

- **在做事**：window 開著，而且沒有停著。做到一半、只在等你回答問題或等驗收結果的也算，因為結果一回來它就接著做。正在開、腳本還沒印出名字的那一組也算
- **停著**：剩下的 ticket 都在等使用者回答或等別組驗收過、PR 開好只等 merge，或 window 關掉了。停著的 owner 之後就算有事可做 (例如問題回答了)，也要等你叫它接著做，或使用者叫它現在就做，才又算在做事，所以正在問你能不能接著做的不算

**收到 owner 的訊息、使用者跟你說話、接手、自己在 spec issue 留了驗收留言時，都照下面做一次**。還剩幾張自己從 tracker 數，不只靠 owner 說，因為它忘了說的話，後面的組會一直不開。有一組正在開時，記下它的名字之前不開也不叫別組，因為 ListAgents 與指示上還看不出它開了。

1. **看每一組現在的樣子**：還開著幾張 ticket、沒打勾的待決問題、有沒有 PR、驗收留言、ListAgents 裡有沒有它的 window，以及自己進度檔裡記了哪幾組在等空位
2. **先接做到一半的**：在做事的不到 2 個時，照分組順序叫有事可做卻停著的接著做，也就是問題回答了、等的組驗收過了或又改了、有要它修的，或 window 關掉了 (這種要重開)
3. **再開新的**：在做事的不到 2 個，而且每一個都只剩 1 張以下 (沒有半個在做事也算) 時，開一組。可以開的是還沒開過、第一張 ticket 要等的組都驗收過了的 (wayfinder 的 map 開了 PR 就算)。其中沒有跟它有關又沒打勾的待決問題的，照分組順序先開。剩下的都有這種題時，開分組順序最前面、還有 ticket 能做的那一組。一組都不符合就等
4. **開了或叫了一個，回到第 1 步**，因為只有一張 ticket 的組一開就剩 1 張

owner 問能不能接著做時，一定回「接著做」或「等空位，有空位我叫你」，因為它收不到回音會一直等，最後去找使用者。

開過的組有事可做而沒有空位的，在自己的進度檔記一列 `waiting`，decision 寫 `<組名> 等空位`，why 寫要它接著做什麼，result 寫 `open`。還沒開過的不用記，因為每次數都看得到。叫了它，或它說使用者叫它現在就做時，再記一列 `closed`。使用者叫的讓在做事的超過 2 個時不叫誰停，做完自然降回來。

**完成判準**：第 2、3 步都挑不出組。

## 4. 用腳本開，記下它印的名字

指示是先前寫的，開之前把過期的地方改好，例如 branch 已經開在哪個 worktree。

```bash
bash <這支 skill 的資料夾>/open-owner.sh <組名> <主 checkout> <主 checkout>/.problem-router/owners/<組名>.md
```

成功時印出 `name:`，傳訊息用這個名字。同名的 session 已經存在時，它跟組名不一樣。馬上把它加成那份指示的最後一行，壓縮之後或換人接手時才找得到這個 owner：

```markdown
總機的紀錄，不是給 owner 的指示：這一組現在的 owner 是 `<name>`
```

重開同一組之前先刪掉這一行，開好再寫新的。owner 還沒開始做就傳過去的訊息，會排到第一則指示前面，所以等腳本印出名字才傳。

失敗時 stderr 寫了原因與當時的畫面，視窗已經關掉，所以處理好原因就能重跑。只有寫著 `has begun` 時不重跑，因為那個 owner 已經在做事，window 還開著，照它寫的名字記下來就好。要使用者動手的 (例如信任資料夾、登入、zsh 啟動時在問問題)，告訴使用者在哪個資料夾開一個新的 window 處理，再重跑。

開好之後告訴使用者這個 window 做哪一組，以及可以直接在裡面打字。

**完成判準**：名字記在指示的最後一行，使用者知道這個 window 是做什麼的。

## owner 問上來時，從 tracker 推得出的直接回，推不出才問使用者

owner 照 [owners.md](owners.md)〈owner 決定不了的事先問總機〉傳問題過來。

1. **先從 tracker 重讀 spec 與那張 ticket**，包括每一則留言，不靠記憶。推得出答案的就決定，在那張 ticket 留言寫下決定與理由，再回覆 owner，到這裡就結束。留言是給之後的實作者與壓縮過的 session 看的
2. **判斷不了，或會改變使用者要的東西**：回覆 owner「照 pausing.md 寫成待決問題，把連結傳給我」
3. **拿到連結才在自己的 window 問使用者**，選項與建議照那則 comment，因為先問的話，寫好的 comment 可能跟問出去的不一樣。把回答的原話傳給 owner，由 owner 寫回 tracker 再接著做。它停著而現在沒有空位時，同一則訊息請它寫回 tracker 就好、先不要接著做，並照第 3 節記等空位。要使用者同意才能動手的，只說哪一個 window 在等他同意，使用者在總機這裡說可以時，也請他到那個 window 說，因為總機轉述的不算使用者同意

**兩組互相在等**時由總機決定誰先做，再照 [spec-layer.md](spec-layer.md)〈分組寫回 spec issue 的架構一節〉改分組，並告訴兩邊。

## 一組做完之後，由總機告訴使用者，由 owner 收拾

- **PR 開好時**：owner 把 PR 的連結、要使用者決定的事傳過來。照 [acceptance.md](acceptance.md)〈通知：一組驗收過、PR 開好就說一聲，說完接著做〉告訴使用者，並請他 merge 之後在總機這裡說一聲，因為沒有人看得到他按了
- **使用者說 merge 了** (在 owner 的 window 說的由 owner 轉告)：那一組還是「還沒驗收過」的，先照 [acceptance.md](acceptance.md)〈主 session 對照原始輸出，逐項判斷過了沒有〉補上「驗收過」的留言。再轉告那個 owner，併過這一組的其他組要再併一次，停著的照第 3 節有空位才叫。owner 照 [spec-layer.md](spec-layer.md)〈收尾〉第 5 步關這一組的 ticket、刪 worktree，owner 的 window 已經關掉時由總機做。spec issue 由總機關，要等每一組都 merge，時機也見第 5 步
- **spec issue 多了「驗收過」的留言**：把連結傳給分組裡在等它、而且正在做事的 owner。停著的與還沒開的照第 3 節，叫它的訊息附上連結。「還沒驗收過」的留言不用通知
- **merge 之後又找到要修的**：由總機另開一個 PR，不交給 owner，見 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉
- **window 留著**：使用者看 PR 時可能還要它改，要不要關由使用者決定

## 壓縮之後或換 session：先認出自己是總機還是 owner

用第 2 節的指令查自己的名字，對照 `.problem-router/owners/` 裡這份 spec 的每一份指示，從上面第一個符合的算：

| 情況 | 你是 |
|---|---|
| 指示裡寫的總機就是你的名字 | 總機 |
| 下面有一種就算：第一則訊息就是某一份指示、某一份最後一行記的是你的名字、使用者指名要你做那一組 | 那一組的 owner，接著照 [owners.md](owners.md)〈壓縮之後或換 session 接手：owner 從進度檔接著做〉 |
| 指示裡寫的總機已經不在 ListAgents 裡 | 接手的總機 |
| 指示裡寫的總機還在 | 都不是，因為一次只有一個總機。告訴使用者去跟哪一個 session 說 |

認出是總機或接手的總機時：

1. 從 tracker 重讀 spec issue 的分組、授權與〈待決問題〉，以及每張還開著的 ticket 的〈待決問題〉，再整份讀過自己的進度檔，檔名見 [progress-file.md](progress-file.md) 開頭。讀完在那一份記一列 `start` (還沒有那一份就建)，decision 寫總機接手，evidence 寫 spec issue，result 寫 `open`
2. 指示裡總機的名字不是你的，就把每一份都改成你的，還沒開的那一組也改
3. 照每一份指示最後一行的名字在 ListAgents 裡找 owner，不用組名猜，因為叫那個名字的可能是別的 session：
   - **還在**：傳訊息告訴它你的名字，並請它把正在等你的事重傳一次，沒有就不用回覆，因為之前問過的可能沒有人記得了
   - **記了名字但是不在，那一組還沒開 PR**：照第 3 節有空位就重開，新的 owner 會從進度檔接著做。平常發現 owner 的 window 關掉了也這樣做
   - **記了名字但是不在，PR 開好了**：先不重開，有要它修的 (包括修到一半的) 才照第 3 節重開
   - **沒有最後一行，也還沒有進度檔**：那一組還沒開，照第 3 節輪到才開
   - **沒有最後一行，但是有進度檔**：問使用者哪一個 window 是那一組
4. 還沒打勾的待決問題與還沒 merge 的 PR 一次列給使用者，寫明是還在等他的，可能說過了。動手之前一定要有使用者同意的，只說哪一個 window 在等他
5. 做輪到總機而還沒做的事：
   - 自己的進度檔裡還沒 `closed` 的 `waiting`，是替那一組做到一半的。等空位的照第 3 節叫它，其他照 [owners.md](owners.md)〈要等主 session 做完才能往下時，不默默停著〉主 session 那一項找報告與 subagent，接著做完
   - PR 已經 merge 的組照〈一組做完之後，由總機告訴使用者，由 owner 收拾〉收拾
   - 每一組都「驗收過」了，而整份 spec 的驗收還沒開始 (自己的進度檔沒有 `worktree` 那一列)，就做 [spec-layer.md](spec-layer.md)〈整份 spec 的驗收：每一組都驗收過之後，使用者 merge 之前〉
   - 整份 spec 的驗收，與 merge 之後另開的小變更 (它有自己的一份進度檔)，做到一半的照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉的第 2 點起接著做，那裡的 owner 就是你
6. 照第 3 節做一次

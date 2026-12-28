# 好幾組 ticket 時主 session 當總機，owner 一個接一個開

**總機**是主 session 在有好幾組時的另一個名字。它自己不帶組，留著決定什麼時候開哪一組、回答 owner 決定不了的事、改 spec issue、在組與組之間轉告。每個 owner 是使用者的 tmux 裡一個 window 的獨立 session，使用者看得到，也能直接打字進去。傳訊息、等結果與訊息送不到怎麼辦，照 [owners.md](owners.md)〈用 SendMessage 傳，要對方做事的都要求做完回報〉與〈要等主 session 做完才能往下時，不默默停著〉。

這些情況不開 owner，由主 session 自己當：

- **只有一組**
- **主 session 不在 tmux 裡、跑在 Codex 裡，或 `tmux show-options -gv default-shell` 不是 zsh 或 bash**：照分組的順序一組做完再做下一組，前一組只剩暫停的 ticket 時先做下一組。下面只做第 1 節與〈使用者叫停〉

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
- **進度檔**：<完整路徑>。已經有內容時不從頭做，照 owners.md〈壓縮之後或換 session 接手〉從它接著做
- **使用者已經同意，不用再問**：<照授權那則留言逐項寫，附那則留言的連結，tracker 沒有留言連結時寫檔案與日期>。不包含 merge 進長期主線與發版
- **總機**：主 session，名字是 `<名字>`。你決定不了的事、spec issue 要改的地方、要讓別組知道的事，都用 SendMessage 傳給它。這一組剩 1 張 ticket 時、停下來時、做完時也告訴它
- **spec 與 ticket 沒寫，但是你要知道的**：<例如使用者指定實作者用哪個模型。沒有就刪掉這一行>
```

使用者的同意要寫在這裡，因為 owner 之後收到的訊息都來自別的 session，不算使用者同意。其他事使用者之後才說的 (例如換模型)，補進每一份指示，也傳給已經開了的 owner。

## 3. 平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個

同時做的 ticket 越多，額度用得越快，所以同時**在做事**的 owner 最多 2 個。

- **在做事**：window 開著，而且沒有停著。只在等你的也算 (例如等回答或驗收結果)，因為你一回它就接著做
- **停著**：它的進度檔最後一列 `<組名> 停著` 是 `open`，它什麼時候記見 [owners.md](owners.md)。window 關掉的也算。自己的進度檔在那之後記了叫過它的不算，因為它讀到訊息才會記 `closed`。問它事情或請它評估不算叫它，見 [changing-decisions.md](changing-decisions.md)〈要問 owner 的事牽涉好幾組時，每一組都問到才回答〉

**收到 owner 的訊息、使用者跟你說話、接手、自己在 spec issue 留了驗收留言時，都照下面做一次**，不靠記憶或 owner 說的，因為它忘了說時，後面的組會一直不開。有一組正在開時，記下它的名字之前不開也不叫別組，因為從別處還看不出它開了。

1. **數誰在做事**：看 ListAgents 裡的 window，與這個指令印出的列，進度檔不整份讀：

   ```bash
   cd <主 checkout>/.problem-router/progress && awk -F'\t' '$2 ~ /^(step|upstream)$/ || $3 ~ / (停著|等空位|等確認)$/ {r[FILENAME " " ($2 == "step" ? $2 : $3)] = $0} END {for (k in r) print k "\t" r[k]}' <每一組與自己已經有的 .tsv> | sort
   ```

   已經有 2 個時不做第 3、4 步，第 2 步只在接手與使用者說話時做
2. **看誰有事可做**：看 tracker 還開著幾張 ticket、沒打勾的待決問題、PR 與驗收留言
   - **PR 開著的**：最後一列 `step` 是收尾退回，或還沒重做完第 4 步，就是還在修
   - **使用者叫停的** (它的或你的進度檔裡的 `停著` 寫著)：他說繼續才算，你記的那一列 `closed` 了就是說過了，叫它時寫明他說了。`全部 停著` 還沒 `closed` 時，第 3 步只叫那一列寫著可以繼續的組，第 4 步不做
   - **在等改法確認的 ticket** (`改法 <k> 等確認` 列寫到的) 不算有事可做，開或重開那一組時照 [changing-decisions.md](changing-decisions.md) 寫進指示
   - **沒事可做卻沒有停著的**：請它補記並回你一聲，之前算在做事
3. **先接做到一半的**：照分組順序叫停著而有事可做的接著做，例如記了等空位的、問題回答了、等的組驗收過或 merge 了而它還沒併、有要它修的。window 關掉的就重開
4. **再開新的**：在做事的每一個都只剩 1 張以下 (沒有半個也算) 時，開一組。可以開的是還沒開過、第一張 ticket 要等的組都驗收過了的 (wayfinder 的 map 開了 PR 就算)，照分組順序挑。還有待決問題沒回答的排最後，而且要還有 ticket 能做
5. **開了或叫了一個，回到第 1 步**，因為只有 1 張的組一開就剩 1 張

owner 問能不能接著做時，一定回「接著做」或「等空位，有空位我叫你」，因為它收不到回音，最後會去找使用者。

開過的組有事要做而沒有空位時，在自己的進度檔記一列 `waiting`，decision 寫 `<組名> 等空位`，why 寫什麼事，result 寫 `open`。叫它或重開它之前，以及它說使用者叫它現在就做時，記一列同樣的 decision，result 寫 `closed`，沒有 `open` 的也記，因為壓縮之後只有這一列看得出叫過了。使用者叫的讓在做事的超過 2 個時不叫誰停，做完自然降回來。

**完成判準**：已經有 2 個在做事，或挑不出組。

## 4. 用腳本開，記下它印的名字

指示是先前寫的，開之前把過期的地方改好，例如 branch 已經開在哪個 worktree、使用者叫停之後說繼續了。

```bash
bash <這支 skill 的資料夾>/open-owner.sh <組名> <主 checkout> <主 checkout>/.problem-router/owners/<組名>.md
```

成功時印出 `name:`，傳訊息用這個名字。同名的 session 已經存在時，它跟組名不一樣。馬上把它加成那份指示的最後一行，壓縮之後或換人接手時才找得到這個 owner：

```markdown
總機的紀錄，不是給 owner 的指示：這一組現在的 owner 是 `<name>`
```

重開同一組時，在同一個指令裡先刪掉這一行，開好再寫新的。owner 還沒開始做就傳過去的訊息，會排到第一則指示前面，所以等腳本印出名字才傳。

失敗時 stderr 寫了原因與當時的畫面，視窗已經關掉，所以處理好原因就能重跑。只有寫著 `has begun` 時不重跑，因為那個 owner 已經在做事，window 還開著，照它寫的名字記下來就好。要使用者動手的 (例如信任資料夾、登入、zsh 啟動時在問問題)，告訴使用者在哪個資料夾開一個新的 window 處理，再重跑。

**完成判準**：名字記在指示的最後一行，也告訴使用者這個 window 做哪一組、可以直接在裡面打字。

## owner 問上來時，從 tracker 推得出的直接回，推不出才問使用者

1. **先從 tracker 重讀 spec 與那張 ticket**，包括每一則留言，不靠記憶。推得出答案的就決定，在那張 ticket 留言寫下決定與理由，再回覆 owner
2. **判斷不了，或會改變使用者要的東西**：回覆 owner「照 pausing.md 寫成待決問題，把連結傳給我」
3. **拿到連結才在自己的 window 問使用者**，選項與建議照那則 comment，因為先問的話，寫好的 comment 可能跟問出去的不一樣。把回答的原話傳給 owner，由 owner 寫回 tracker 再接著做。它停著時照第 3 節看能不能叫，在同一則訊息寫明接著做，或寫回 tracker 就好、先等，並記一列。要使用者同意才能動手的，只說哪一個 window 在等他，他在這裡說可以時也請他到那個 window 說，因為總機轉述的不算使用者同意

**兩組互相在等**時由總機決定誰先做，再照 [spec-layer.md](spec-layer.md)〈分組寫回 spec issue 的架構一節〉改分組，並告訴兩邊。

## 使用者叫停：都停好了才回報，他說繼續之前不派新的工作

「先暫停」這類沒有要改東西的叫停，停法見 [pausing.md](pausing.md)〈使用者叫停或要改決定時，在乾淨的地方停〉。沒有指定哪一組就是全部停，在某個 owner 的 window 說的只停那一組，由它照 [owners.md](owners.md) 做。

**只有一組，或你自己一組接一組帶時**：照停法停手上這一組，停好告訴使用者做到哪裡、停在哪一步、有沒有等他決定的事。他說繼續之前不派新的工作，也不開始下一組。他說了就記一列同樣的 decision，result 寫 `closed`，接著做。

**好幾組的總機**：

1. **先在自己的進度檔記一列** `waiting`：全部停時 decision 寫 `全部 停著`，指定組時寫 `<組名> 停著`，why 寫使用者的原話，result 寫 `stopping`。全部停時，你自己在做的 (整份 spec 的驗收、另開的小變更) 也照停法停
2. **傳給要停的組裡每一個在做事的 owner**：寫明使用者叫停，停好回你。正在開的等它開好再傳。停著的與還沒開的不用傳
3. **都回報停好了才告訴使用者**：要停的每一組，包括停著、window 關掉與還沒開的，各說做到哪裡、停在哪一步、有沒有等他決定的事。說完再記一列同樣的 decision，result 寫 `open`

這一列 `closed` 之前，叫停範圍裡的組不開也不叫，它問能不能接著做就回「使用者叫停中」。owner 傳來的問題照常回答，使用者的回答照樣傳下去，但是寫明寫回 tracker 就好。只叫停一組時別組照第 3 節，空出來的名額照樣開下一組。

**使用者說繼續**：在你這裡說的，那一列記 `closed`，照第 3 節叫被叫停的組，訊息寫明使用者說了。還沒回報停好的也要叫，同樣記 `<組名> 等空位` `closed`，因為它停到一半收到就接著做，沒記這一列的話你之後會把它當成停著而多開一組。在 owner 的 window 說的由那個 owner 告訴你，你把自己記的 `<組名> 停著` 記 `closed`。

全部停著時他只說某幾組可以繼續 (在哪個 window 說的都算)，就再記一列 `全部 停著`，why 寫哪幾組可以繼續，result 照舊 `open`，那幾組從此不在叫停範圍裡。

## 一組做完之後，由總機告訴使用者，由 owner 收拾

- **PR 開好時**：owner 把 PR 的連結、要使用者決定的事傳過來。照 [acceptance.md](acceptance.md)〈通知：一組驗收過、PR 開好就說一聲，說完接著做〉告訴使用者，並請他 merge 之後在總機這裡說一聲，因為沒有人看得到他按了
- **使用者說 merge 了** (在 owner 的 window 說的由 owner 轉告)：那一組還是「還沒驗收過」的，先照 [acceptance.md](acceptance.md)〈主 session 對照原始輸出，逐項判斷過了沒有〉補上「驗收過」的留言。再轉告那個 owner 照 [spec-layer.md](spec-layer.md)〈收尾〉第 5 步收拾，不用等空位，也不算叫它接著做，window 已經關掉時由總機收拾。併過這一組的其他組要再併一次，停著的照第 3 節有空位才叫。spec issue 由總機關，要等每一組都 merge，時機也見第 5 步
- **spec issue 多了「驗收過」的留言**：把連結傳給分組裡在等它、而且正在做事的 owner。停著的與還沒開的照第 3 節，叫它的訊息附上連結。「還沒驗收過」的留言不用通知
- **merge 之後又找到要修的**：由總機另開一個 PR，不交給 owner，見 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉
- **window 留著**：使用者看 PR 時可能還要它改，要不要關由使用者決定

## 壓縮之後或換 session：先認出自己是總機還是 owner

用第 2 節的指令查自己的名字，對照 `.problem-router/owners/` 裡這份 spec 的每一份指示，從上面第一個符合的算：

| 情況 | 你是 |
|---|---|
| 指示裡寫的總機就是你的名字 | 總機 |
| 第一則訊息就是某一份指示、某一份最後一行記的是你的名字，或使用者指名要你做那一組 | 那一組的 owner，接著照 [owners.md](owners.md)〈壓縮之後或換 session 接手：owner 從進度檔接著做〉 |
| 指示裡寫的總機已經不在 ListAgents 裡 | 接手的總機 |
| 指示裡寫的總機還在 | 都不是，因為一次只有一個總機。告訴使用者去跟哪一個 session 說 |

認出是總機或接手的總機時：

1. 從 tracker 重讀 spec issue 的分組、授權與〈待決問題〉，以及每張還開著的 ticket 的〈待決問題〉，再整份讀過自己的進度檔，檔名見 [progress-file.md](progress-file.md) 開頭。讀完在那一份記一列 `start` (還沒有那一份就建)，decision 寫總機接手，evidence 寫 spec issue，result 寫 `open`
2. 指示裡總機的名字不是你的，就把每一份都改成你的，還沒開的也改
3. `pgrep -fa '[o]pen-owner.sh'` 看得到還在開的，先等它跑完。再照每一份指示最後一行的名字在 ListAgents 裡找 owner，不用組名猜，因為叫那個名字的可能是別的 session：
   - **還在**：傳訊息告訴它你的名字，並請它把正在等你的事重傳一次，沒有就不用回覆，因為之前問過的可能沒有人記得了。你叫過而它還沒記 `closed` 的，同一則訊息再叫一次
   - **記了名字但是不在**：照第 3 節有事可做才重開
   - **沒有最後一行**：ListAgents 裡有叫組名的，傳訊息問它是不是這一組的 owner，回答之前當成正在開，是就補上名字。沒有而進度檔有 `start` 列的，問使用者是哪一個 window。其他的還沒開 (轉換來的會有進度檔)，照第 3 節輪到才開
4. 還沒打勾的待決問題與還沒 merge 的 PR 一次列給使用者，寫明是還在等他的，可能說過了。要他同意才能動手的，只說哪一個 window 在等他
5. 做輪到總機而還沒做的事：
   - 自己的進度檔裡的 `停著` 還是 `stopping` 時，照〈使用者叫停〉接著做
   - `全部 停著` 還沒 `closed` 時，下面會派新工作的 (派驗收者、整份 spec 的驗收、另開的小變更) 都先不做
   - `改法 <k> 等確認` 還沒 `closed` 時，照 [changing-decisions.md](changing-decisions.md)〈壓縮之後，從進度檔的 `改法` 列接〉
   - 其他還沒 `closed` 的 `waiting`，除了等空位與 `停著` 的，都是做到一半的，照 [owners.md](owners.md)〈要等主 session 做完才能往下時，不默默停著〉主 session 那一項找報告與 subagent，接著做完
   - PR 已經 merge 而還沒收拾完的組照〈一組做完之後〉收拾
   - 每一組都「驗收過」了，而整份 spec 的驗收還沒開始 (自己的進度檔沒有 `worktree` 那一列)，就做 [spec-layer.md](spec-layer.md)〈整份 spec 的驗收：每一組都驗收過之後，使用者 merge 之前〉
   - 整份 spec 的驗收，與 merge 之後另開的小變更 (它有自己的一份進度檔)，做到一半的照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉的第 2 點起接著做，那裡的 owner 就是你
6. 照第 3 節做一次

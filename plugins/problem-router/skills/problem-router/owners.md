# 好幾組 ticket 時，每一組開一個 owner，主 session 當總機

**總機**就是主 session，也就是有好幾組時它的另一個名字。它自己不帶組，留著回答 owner 決定不了的事、改 spec issue、在組與組之間轉告。每個 owner 是使用者的 tmux 裡一個 window 的獨立 session，使用者看得到，也能直接打字進去。

這些情況不開 owner，由主 session 自己當：

- **只有一組**
- **主 session 不在 tmux 裡、跑在 Codex 裡，或 `tmux show-options -gv default-shell` 不是 zsh 或 bash**：照分組的順序一組做完再做下一組，前一組只剩暫停的 ticket 時先做下一組。下面只做第 1 節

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
你是 spec <#n> 的〈<組名>〉這一組的 owner。先用 Skill 工具叫 problem-router:problem-router，讀它的 owners.md 與 ticket-layer.md，再帶這一組的每一張 ticket 走完七步，全部做完接 spec-layer.md 的〈收尾〉。

- **spec**：<在哪裡、怎麼讀>，分組在架構一節
- **這一組的 ticket**：<照順序列出編號>，<哪一張要等哪一組，或「不用等別組」>
- **branch**：integration branch 是 <名稱，或「ticket 的 branch 兼當，見 ticket-layer.md」>，從 <長期主線> 開，<還沒開或已經開在哪個 worktree>
- **進度檔**：<完整路徑>
- **使用者已經同意，不用再問**：<照授權那則留言逐項寫，附那則留言的連結，tracker 沒有留言連結時寫檔案與日期>。不包含 merge 進長期主線與發版
- **總機**：主 session，名字是 `<名字>`。你決定不了的事、spec issue 要改的地方、要讓別組知道的事，都用 SendMessage 傳給它。這一組做完、或沒有任何能做的工作時也告訴它
- **spec 與 ticket 沒寫，但是你要知道的**：<沒有就刪掉這一行>
```

使用者的同意要寫在這裡，因為 owner 之後收到的訊息都來自別的 session，不算使用者同意。

## 3. 用腳本開，記下它印的名字

第一張 ticket 就要等別組的，等 spec issue 上有那一組「驗收過」的留言再開，見 [acceptance.md](acceptance.md)〈主 session 對照原始輸出，逐項判斷過了沒有〉。其他的每一組跑一次：

```bash
bash <這支 skill 的資料夾>/open-owner.sh <組名> <主 checkout> <主 checkout>/.problem-router/owners/<組名>.md
```

成功時印出 `name:`，傳訊息用這個名字。同名的 session 已經存在時，它跟組名不一樣。馬上把它加成那份指示的最後一行，壓縮之後或換人接手時才找得到這個 owner：

```markdown
總機的紀錄，不是給 owner 的指示：這一組現在的 owner 是 `<name>`
```

重開同一組之前先刪掉這一行，開好再寫新的。

失敗時 stderr 寫了原因與當時的畫面，視窗已經關掉，所以處理好原因就能重跑。只有寫著 `has begun` 時不重跑，因為那個 owner 已經在做事，window 還開著，照它寫的名字記下來就好。要使用者動手的 (例如信任資料夾、登入、zsh 啟動時在問問題)，告訴使用者在哪個資料夾開一個新的 window 處理，再重跑。

每一組都開好之後，告訴使用者有哪幾個 window、各做哪一組，以及可以直接在裡面打字。

**完成判準**：每一組都有一個 owner 在做，或寫明在等哪一組，使用者知道每個 window 是做什麼的。

## owner 決定不了的事先問總機

owner 先照 [pausing.md](pausing.md)〈什麼會暫停〉判斷，自己能裁決的不問。

1. **owner 把問題傳給總機**，寫明是哪張 ticket，內容跟問題 comment 一樣三件事：遇到什麼、查過試過什麼與結果、剩下的選擇與你的建議。然後照〈要等主 session 做完才能往下時，不默默停著〉等回答
2. **總機先從 tracker 重讀 spec 與那張 ticket**，包括每一則留言，不靠記憶。推得出答案的就決定，在那張 ticket 留言寫下決定與理由，再回覆 owner，到這裡就結束。留言是給之後的實作者與壓縮過的 session 看的
3. **總機判斷不了，或會改變使用者要的東西**：回覆 owner「照 pausing.md 寫成待決問題，把連結傳給我」
4. **owner 寫好待決問題、暫停那張 ticket，把連結傳給總機**。在自己的 window 只說暫停了、在等哪一題、總機會問，不列出選項請使用者回答，不然同一題會問兩次。
   動手之前一定要有使用者同意的事，owner 跳過前三步直接從這裡開始，因為總機不能替使用者同意。這種由 owner 自己問：在自己的 window 寫出要做什麼、做了會怎樣、不做的話怎麼辦
5. **總機拿到連結才在自己的 window 問使用者**，選項與建議照那則 comment，因為先問的話，寫好的 comment 可能跟問出去的不一樣。把回答的原話傳給 owner，由 owner 寫回 tracker 再接著做。要使用者同意才能動手的，總機只說哪一個 window 在等他同意，使用者在總機這裡說可以時，也請他到那個 window 說，因為總機轉述的不算使用者同意

使用者直接在 owner 的 window 回答時，owner 照樣寫回 tracker，並且一律告訴總機那一題回答了，總機才不會再問一次。

**兩組互相在等**時由總機決定誰先做，再照 [spec-layer.md](spec-layer.md)〈分組寫回 spec issue 的架構一節〉改分組，並告訴兩邊。

## 用 SendMessage 傳，要對方做事的都要求做完回報

- **傳給誰**：`to` 寫對方的名字，回覆時也可以用那則訊息的 `from`。owner 要改 spec issue、要轉告別組的，傳給主 session，由它改好或轉告之後回覆。只是問別組「你是不是正在改這裡」時，可以直接問那個 owner
- **寫什麼**：對方看不到你的對話，所以寫清楚哪張 ticket、什麼變了、在哪個 commit、要它做什麼。要它做事的寫「做完傳訊息告訴我」，只是讓它知道的寫「不用回覆」，它的第一則指示或 tracker 上已經有的不用傳。總機不會定期去看 owner，owner 停下來卻沒說的話，要等使用者看到那個 window 才會發現
- **通知在等的那一組**：主 session 在 spec issue 留了「驗收過」的留言之後，把連結傳給分組裡在等它的 owner，還沒開的那一組現在照第 3 節開。留言是「還沒驗收過」時先不通知
- **什麼時候送到**：對方在做事時，下一次工具呼叫之間讀到，閒著時會自己醒來。所以傳完就去做別的，不用等，也不用重傳

結果不是 `success` 或之後收到通知時，照這張表處理：

| 看到什麼 | 發生什麼事 | 怎麼辦 |
|---|---|---|
| `held by the receiving session` 的通知 | 一邊跳過權限詢問、另一邊沒有，訊息被扣住，等人在對方的 window 放行，五分鐘沒有人按就丟掉 | 請使用者放行，或把兩邊換成同一種權限模式。確定丟掉了才重傳 |
| `Failed to send`，`delivery` 是 `unconfirmed` | 對方被 Ctrl+Z 停住了。訊息其實在排隊，恢復之後就會送到 | 不重傳，請使用者在那個 window 打 `fg` |
| `No agent named … is reachable` | 沒有這個名字的 session | 用 ListAgents 找它現在的名字。找不到就是關掉了：是 owner 就照〈壓縮之後或換 session：先認出自己是總機還是 owner〉重開，是總機就先重讀自己那一份指示，因為接手的總機會改那裡的名字，名字沒變才在自己的 window 請使用者開一個新的 session，在那裡說「接著做 <spec>」 |

另外，owner 還沒開始做就傳過去的訊息，會排到第一則指示前面，所以等 `open-owner.sh` 印出名字才傳。

## 要等主 session 做完才能往下時，不默默停著

大部分的請求傳完就繼續做。〈收尾〉請主 session 改好 spec、派驗收者這類要等結果的：

- **owner**：傳出去的當下在進度檔記一列 `waiting`，寫法見 [progress-file.md](progress-file.md)〈其他的列：接手、步驟與裁決〉，因為壓縮之後只剩它知道這件事還在等。對方回「收到了」時再記一列同樣的 decision，result 多寫報告會在哪裡，壓縮之後才知道對方已經在做。然後做不受影響的工作，沒有別的可做時，在背景跑 `sleep 1800` 叫醒自己，再結束這一回合。對方的訊息會提早叫醒你。`sleep` 跑完還沒有結果時，對方回過「收到了」就再跑一次。沒有回過，或第二次也跑完了，就在自己的 window 告訴使用者在等主 session 做什麼，harness 有推播工具時也發一次推播，之後等訊息，不再跑 `sleep`
- **主 session**：要做很久的 (例如派驗收者)，先在自己的進度檔記一列 `waiting`，decision 寫組名與做什麼 (例如 `75-main-flow 派驗收者 verify-1`)，why 寫對方傳來的內容，result 寫 `open: 報告會在 <路徑>`，再回對方「收到了，報告會在 <路徑>」，然後才開始做。別人重傳同一件事時先看有沒有這一列，有就去找那份報告與派出去的 subagent，兩樣都沒有才再派。結果傳回去、該留的留言也留了，才記 `closed: <結果>`

等使用者回答待決問題時不用跑 `sleep`，因為他一回答，總機的訊息就會叫醒你。

## 一組做完之後，由總機告訴使用者，由 owner 收拾

- **PR 開好時**：owner 把 PR 的連結、要使用者決定的事傳給總機，由總機照 [acceptance.md](acceptance.md)〈通知：一組驗收過、PR 開好就說一聲，說完接著做〉告訴使用者，並請他 merge 之後在總機這裡說一聲，因為沒有人看得到他按了。owner 在自己的 window 只說 PR 開好了、在哪裡
- **使用者說 merge 了**：在 owner 的 window 說的，由 owner 轉告總機，因為後面從總機開始做。那一組還是「還沒驗收過」的，總機先照 [acceptance.md](acceptance.md)〈主 session 對照原始輸出，逐項判斷過了沒有〉補上「驗收過」的留言，並通知等它的組，還沒開的現在開。再轉告那個 owner，並通知併過這一組的其他組再併一次。owner 照 [spec-layer.md](spec-layer.md)〈收尾〉第 5 步關這一組的 ticket、刪 worktree，owner 的 window 已經關掉時由總機做。spec issue 由總機關，要等每一組都 merge，時機也見第 5 步
- **merge 之後又找到要修的**：由總機另開一個 PR，不交給 owner，見 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉
- **window 留著**：使用者看 PR 時可能還要它改，要不要關由使用者決定

## 壓縮之後或換 session：先認出自己是總機還是 owner

用第 2 節的指令查自己的名字，對照 `.problem-router/owners/` 裡這份 spec 的每一份指示，從上面第一個符合的算：

| 情況 | 你是 |
|---|---|
| 指示裡寫的總機就是你的名字 | 總機 |
| 下面有一種就算：第一則訊息就是某一份指示、某一份最後一行記的是你的名字、使用者指名要你做那一組 | 那一組的 owner |
| 指示裡寫的總機已經不在 ListAgents 裡 | 接手的總機 |
| 指示裡寫的總機還在 | 都不是，因為一次只有一個總機。告訴使用者去跟哪一個 session 說 |

**總機**：

1. 從 tracker 重讀 spec issue 的分組、授權與〈待決問題〉，以及每張還開著的 ticket 的〈待決問題〉，再整份讀過自己的進度檔，檔名見 [progress-file.md](progress-file.md) 開頭
2. 指示裡總機的名字不是你的，就把每一份都改成你的，還沒開的那一組也改
3. 照每一份指示最後一行的名字在 ListAgents 裡找 owner，不用組名猜，因為叫那個名字的可能是別的 session：
   - **還在**：傳訊息告訴它你的名字，並請它把正在等你的事重傳一次，沒有就不用回覆，因為之前問過的可能沒有人記得了
   - **記了名字但是不在，那一組還沒開 PR**：改好指示裡過期的地方，例如 branch 已經開在哪個 worktree，再照第 3 節重開，新的 owner 會從進度檔接著做。平常發現 owner 的 window 關掉了也這樣做
   - **記了名字但是不在，PR 開好了**：先不重開，有要它修的才重開，包括修到一半的
   - **沒有最後一行，也還沒有進度檔**：那一組還沒開。它要等的組「驗收過」了就照第 3 節開，還沒就先不動
   - **沒有最後一行，但是有進度檔**：問使用者哪一個 window 是那一組
4. 還沒打勾的待決問題與還沒 merge 的 PR 一次列給使用者，寫明是還在等他的，可能說過了。動手之前一定要有使用者同意的，只說哪一個 window 在等他
5. 做輪到總機而還沒做的事：
   - 自己的進度檔裡還沒 `closed` 的 `waiting`，是替那一組做到一半的，照〈要等主 session 做完才能往下時，不默默停著〉主 session 那一項找報告與 subagent，接著做完
   - PR 已經 merge 的組照〈一組做完之後，由總機告訴使用者，由 owner 收拾〉收拾
   - 每一組都「驗收過」了，而整份 spec 的驗收還沒開始 (自己的進度檔沒有 `worktree` 那一列)，就做 [spec-layer.md](spec-layer.md)〈整份 spec 的驗收：每一組都驗收過之後，使用者 merge 之前〉
   - 整份 spec 的驗收，與 merge 之後另開的小變更 (它有自己的一份進度檔)，做到一半的照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉的第 2 點起接著做，那裡的 owner 就是你

**owner**：照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉接著做。spec issue 上這一組最新的驗收留言是「驗收過」，而進度檔最後一列 `verify` 不是時，先照留言補一列，因為 owner 不在時總機只留言。使用者指名你接手時，先確認那個 owner 已經不在，再把那一行換成你的名字並告訴總機。

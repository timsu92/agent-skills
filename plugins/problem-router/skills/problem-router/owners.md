# owner 要做的，以及 owner 與總機怎麼傳訊息

**owner** 照 [ticket-layer.md](ticket-layer.md) 的七步帶這一組的每一張 ticket，做完接 [spec-layer.md](spec-layer.md)〈收尾〉。好幾組時它是總機照 [main-session.md](main-session.md) 開起來的一個 window，這份檔案只寫它跟總機、跟別組有關的事，以及兩邊共用的傳訊息規則。

## owner 決定不了的事先問總機

先照 [pausing.md](pausing.md)〈什麼會暫停〉判斷，自己能裁決的不問。

1. **把問題傳給總機**，寫明是哪張 ticket，內容跟問題 comment 一樣三件事：遇到什麼、查過試過什麼與結果、剩下的選擇與你的建議。然後照〈要等主 session 做完才能往下時，不默默停著〉等回答
2. **總機決定得了就直接回**，決定與理由它會留言在那張 ticket，照著做
3. **總機回「寫成待決問題」**：照 pausing.md 寫好、暫停那張 ticket，把連結傳給總機。在自己的 window 只說暫停了、在等哪一題、總機會問，不列出選項請使用者回答，不然同一題會問兩次

**動手之前一定要有使用者同意的事**跳過第 1、2 步，直接寫成待決問題，因為總機不能替使用者同意。這種由 owner 自己問：在自己的 window 寫出要做什麼、做了會怎樣、不做的話怎麼辦。連結照樣傳給總機。

使用者直接在 owner 的 window 回答時，owner 照樣寫回 tracker，並且一律告訴總機那一題回答了，總機才不會再問一次。

## PR 開好之後，告訴總機，merge 了再收拾

- **PR 開好時**：把 PR 的連結、要使用者決定的事傳給總機，由它告訴使用者。在自己的 window 只說 PR 開好了、在哪裡
- **使用者在你的 window 說 merge 了**：轉告總機，因為後面從總機開始做
- **總機轉告 merge 了**：照 [spec-layer.md](spec-layer.md)〈收尾〉第 5 步關這一組的 ticket、刪 worktree

## 壓縮之後或換 session 接手：owner 從進度檔接著做

先照 [main-session.md](main-session.md)〈壓縮之後或換 session：先認出自己是總機還是 owner〉認出角色，是 owner 就照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉接著做。spec issue 上這一組最新的驗收留言是「驗收過」，而進度檔最後一列 `verify` 不是時，先照留言補一列，因為 owner 不在時總機只留言。使用者指名你接手時，先確認那個 owner 已經不在，再把指示最後一行的名字換成你的並告訴總機。

## 用 SendMessage 傳，要對方做事的都要求做完回報

- **傳給誰**：`to` 寫對方的名字，回覆時也可以用那則訊息的 `from`。owner 要改 spec issue、要轉告別組的，傳給主 session，由它改好或轉告之後回覆。只是問別組「你是不是正在改這裡」時，可以直接問那個 owner
- **寫什麼**：對方看不到你的對話，所以寫清楚哪張 ticket、什麼變了、在哪個 commit、要它做什麼。要它做事的寫「做完傳訊息告訴我」，只是讓它知道的寫「不用回覆」，它的第一則指示或 tracker 上已經有的不用傳。總機不會定期去看 owner，owner 停下來卻沒說的話，要等使用者看到那個 window 才會發現
- **通知在等的那一組**：主 session 在 spec issue 留了「驗收過」的留言之後，把連結傳給分組裡在等它的 owner，還沒開的那一組現在照 [main-session.md](main-session.md) 第 3 節開。留言是「還沒驗收過」時先不通知
- **什麼時候送到**：對方在做事時，下一次工具呼叫之間讀到，閒著時會自己醒來。所以傳完就去做別的，不用等，也不用重傳

結果不是 `success` 或之後收到通知時，照這張表處理：

| 看到什麼 | 發生什麼事 | 怎麼辦 |
|---|---|---|
| `held by the receiving session` 的通知 | 一邊跳過權限詢問、另一邊沒有，訊息被扣住，等人在對方的 window 放行，五分鐘沒有人按就丟掉 | 請使用者放行，或把兩邊換成同一種權限模式。確定丟掉了才重傳 |
| `Failed to send`，`delivery` 是 `unconfirmed` | 對方被 Ctrl+Z 停住了。訊息其實在排隊，恢復之後就會送到 | 不重傳，請使用者在那個 window 打 `fg` |
| `No agent named … is reachable` | 沒有這個名字的 session | 用 ListAgents 找它現在的名字。找不到就是關掉了：是 owner 就照 [main-session.md](main-session.md)〈壓縮之後或換 session：先認出自己是總機還是 owner〉重開，是總機就先重讀自己那一份指示，因為接手的總機會改那裡的名字，名字沒變才在自己的 window 請使用者開一個新的 session，在那裡說「接著做 <spec>」 |

另外，owner 還沒開始做就傳過去的訊息，會排到第一則指示前面，所以等 `open-owner.sh` 印出名字才傳。

## 要等主 session 做完才能往下時，不默默停著

大部分的請求傳完就繼續做。〈收尾〉請主 session 改好 spec、派驗收者這類要等結果的：

- **owner**：傳出去的當下在進度檔記一列 `waiting`，寫法見 [progress-file.md](progress-file.md)〈其他的列：接手、步驟與裁決〉，因為壓縮之後只剩它知道這件事還在等。對方回「收到了」時再記一列同樣的 decision，result 多寫報告會在哪裡，壓縮之後才知道對方已經在做。然後做不受影響的工作，沒有別的可做時，在背景跑 `sleep 1800` 叫醒自己，再結束這一回合。對方的訊息會提早叫醒你。`sleep` 跑完還沒有結果時，對方回過「收到了」就再跑一次。沒有回過，或第二次也跑完了，就在自己的 window 告訴使用者在等主 session 做什麼，harness 有推播工具時也發一次推播，之後等訊息，不再跑 `sleep`
- **主 session**：要做很久的 (例如派驗收者)，先在自己的進度檔記一列 `waiting`，decision 寫組名與做什麼 (例如 `75-main-flow 派驗收者 verify-1`)，why 寫對方傳來的內容，result 寫 `open: 報告會在 <路徑>`，再回對方「收到了，報告會在 <路徑>」，然後才開始做。別人重傳同一件事時先看有沒有這一列，有就去找那份報告與派出去的 subagent，兩樣都沒有才再派。結果傳回去、該留的留言也留了，才記 `closed: <結果>`

等使用者回答待決問題時不用跑 `sleep`，因為他一回答，總機的訊息就會叫醒你。

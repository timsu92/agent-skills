# problem-router

## 什麼時候用

開始一個功能、一次調查或修一個 bug、接手或做完一張 ticket、想推翻已經決定的事、要它先暫停時，模型會自己叫它，你也可以直接叫。它是這個 plugin 的入口，其他四支 skill 多半由它指過去，見 [plugin 頁的用途](index.md#用途)。

session 關掉之後要接著做，開一個新的，告訴它接著做哪一份 spec 就好 (小變更就說哪一張 issue)。它看[進度檔](../../../GLOSSARY.md#進度) (記著做到哪裡的檔案) 接著做，做完的不重做。

它的觸發條件跟下面四種 skill 重疊，重疊時各自的分工是：

- **`mattpocock-skills:wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`**：這四支只有人能觸發，所以流程走到它們時，它給你可以直接貼上的完整一行，然後等你打。自己只打 `/mattpocock-skills:grill-with-docs` 也能用，只是少了這套流程的覆寫，例如能實測的事它可能會來問你
- **`superpowers` 裡寫計畫、照計畫派工、收尾分支的 skill**：它們在要開始實作或做完時也會自己觸發，但這套流程的 ticket 由 `ticket-layer.md` 的七步從開工帶到開 PR，不另外寫計畫檔
- **`superpowers:brainstorming`**：它也說開始做新東西之前要用，但這套流程的釐清走 `clarify.md` 的六步，提問用的是 `mattpocock-skills:grill-with-docs`
- **[`linting-a-manual`](linting-a-manual.md)**：manual 長大了一截或某頁看起來過期時，它把工作轉給那支

`problem-router:external-model` 是這個 plugin 的 agent，不經過這支 skill 也能派。要 Claude 以外的模型回答一個問題，或在一個 worktree 裡改檔案時，任何 agent 都可以給它一個問題檔，你也可以直接說「用 problem-router 的外部模型 agent 問 Codex」，或「開一個 worktree，讓 Codex 在裡面改」。可以派給 Codex 或 Gemini。怎麼派、每種狀態的意思寫在 skill 資料夾的 `external-models.md`。

## 會動到什麼

### tracker：開 issue 與留言，要你決定的事寫在那裡

- tracker 上開 issue 並貼種類標籤 `spec`、`ticket`，小變更的 issue 由它自己開，spec 與 ticket 由 `mattpocock-skills:to-spec`、`mattpocock-skills:to-tickets` 開。你打這兩支時貼它給的那一行，因為那一行同時交代了哪些事不用再問你
- spec 的全文就是 spec issue 的本文，repo 裡不會多一份檔案，理由見 [ADR 0004](../../adr/0004-spec-lives-only-on-the-tracker.md)。定完架構、切完 ticket 與實作中改到設計時，它會更新本文，每次都留一則留言寫改了什麼。改到的是介面時，每一張還開著的 ticket 上也各多一則留言
- 做到一半要改清單外的檔案時，更新 ticket 本文的〈會改的檔案〉
- review 找到長期主線上本來就有的問題時，另開一張 issue，貼 `needs-triage` 角色的標籤。會讓你遺失資料、或讓專案主打的功能失效 (包括算出錯的結果卻不報錯) 的例外，在當下那張 ticket 修，程式裡沒有類似的做法可照時先問你
- 另開的那些 issue，在它告訴你 PR 開好的同一則訊息裡逐張給建議：現在修、先留著或關掉，並寫明是實際遇到的還是用假資料看到的。你說要修時，由發現它的同一個 session 另開一個 PR。說先留著的不再問第二次
- 測試或 bug 偶爾才出現時，它不用重跑轉綠、調高等待上限或加 `sleep` 帶過，而是先想辦法讓它更常發生，找出是哪兩件事的先後出錯再修，所以花的時間與用量比重跑一次多。改動裡沒有依據就調高等待上限時，review 會提出來
- review 修完再審只剩小問題、修正也只有幾行時，不多跑一輪，由負責這一組的 session 看過改動、完整測試綠了就結束
- 要人決定的事寫成 tracker 上的一則 comment，並在 ticket 或 spec issue 本文的〈待決問題〉節加一行 checklist，session 照樣做別的 ticket。好幾組時，負責一組的 session ([owner](../../../GLOSSARY.md#角色)) 先問帶全局的那一個 ([總機](../../../GLOSSARY.md#角色))，總機也決定不了的才會問到你，理由見 [ADR 0003](../../adr/0003-pause-the-ticket-and-ask-the-main-session-first.md)
- 什麼時候停下、用量怎麼花、資料會不會不見，以及會改掉你說過的事，它先問你並說明代價，spec 沒寫到、好幾組時兩層 session 都同意也一樣。從你說過的話或 spec 與 ticket 推得出答案的，以及你感覺不到的 (例如內部怎麼寫)，它自己決定。做出來的跟 spec 對不起來，而對照你說過的話是 spec 寫偏了時，它改回 spec 並留言，不問你
- 上面那幾種與本來就只有你能決定的 (例如難以取捨又很難改回來的介面) 以外，你沒說過、用起來感覺得到的是小事，它照建議做，PR 本文不列。你照原本的習慣會找不到或會誤會的 (例如原本顯示在螢幕上的改成只寫進 log)，它決定時就告訴你，不等你回答，你不同意時再照你說的改。其他的都不說，例如看得懂的文字改動、只換位置，以及你自己回答過的。過夜工作最後的回報也照這個挑要列的決定
- spec 發出去之後、切 ticket 之前，把寫 spec 與定架構時替你補上而要先問的行為一次列給你，每一項寫用起來會怎樣與代價，你同意了才往下，同意的內容記成 spec issue 的留言。只有一張 ticket 的 spec 也一樣
- harness 有推播工具時，要問你的時候發一次推播通知
- 切完 ticket 之後問你一次三項授權 (merge 回 integration branch、關 ticket、開 PR)，記成 spec issue 的留言，之後每一組都不再問
- 每張做完的 ticket 上多一則交接留言，而同一份 spec 裡前提被它改掉的其他 ticket 上，也各多一則留言。review 找到的問題屬於另一張還開著的 ticket 時，留言在那一張上，這張不修

### window 與用量：同時做的有上限，你可以叫停或改決定

- 一份 spec 分成好幾組、而你在 tmux 裡用 Claude Code 時，在你的 tmux session 裡一組開一個 window，各跑一個獨立的 Claude Code session，用的是你的帳號額度，權限模式跟原本的 session 相同。window 是一個接一個開的，因為同時做的越多，額度用得越快：平時只有一個在做，它剩 1 張 ticket 才開下一個，同時在做的最多 2 個。剩下的 ticket 都在等你回答或等別組的不算在做，所以下一組會先開，而你回答時沒有空位的話，它等到有空位才接著做。你直接在它的 window 叫它現在做時它照做，在做的會暫時超過 2 個。window 在背景開，不會切走你的畫面，開不起來時會自己關掉，做完的則留著由你關。window 裡是 shell 加上它啟動的 `claude`，所以按 Ctrl+Z 回到 shell、`fg` 回去，而停住的期間別的 session 傳來的訊息會排隊
- 一個 tmux session 只有一個總機，因為裡面除了你自己開的 window 都歸它管。同一個 session 裡已經有另一個總機時 (例如另一個 repo 的)，後來的不開 owner，告訴你那一個的名字與一行指令，你執行後它的 window 搬到自己的 tmux session，裡面的 Claude Code 不中斷。它靠你的 tmux session 上的 user option `@open-owner-coordinator` 認出總機，總機結束後這個記號還留著但不擋人，想清掉時在那個 session 裡跑 `tmux set-option -u @open-owner-coordinator`
- 你請總機開一個由你自己顧的 Claude Code (例如另外查一個 bug) 時，它開在獨立的 tmux session，給你 `tmux a -t` 的指令。它不算進總機在帶的組，叫停也不傳給它
- 好幾組時，除了在等你回答的組，還有別組在做或等著開的話，總機用一般文字列出編號的選項問你，問完就停下來，不跳選單，因為選單開著時它收不到 owner 的訊息
- 帶一組的 session 派出或叫回 subagent 之後，沒有別的事就結束這一回合等通知，不用 `sleep` 乾等，所以你打的字馬上進得去
- 每個 session 最多同時做 3 張 ticket，只有一組時也一樣，暫停的不算
- spec 發出去之後想推翻它、ADR 或回答過的決定時 (告訴過你的小事除外，你不同意就直接改)，相關的組先只評估、只停會被改到的 ticket，你看過影響並確認之前，程式、文件、spec 與 ticket 都維持原樣。評估寫在 `.problem-router/reviews/`，要改的是共用的程式時另外派一個 subagent 查會弄壞什麼。要改的部分屬於已經關掉的 ticket 時開新的
- 你說「先暫停」時不再派新的工作，在跑的實作者做完手上那一小步並 commit 才停，所以不是立刻停下。沒指定哪一組就全部停，在某一組的 window 說只停那一組。停好之後告訴你做到哪裡，你說繼續才接著做。叫停的組你只叫它做一件事時，做完照樣停著
- 好幾組時，從叫停到全部恢復之前主 session 不自己開新的組，因為你叫停通常是有事要處理。只停某一組時，原本在做的組與主 session 自己的工作照做，之後停下來又有事可做也接著做，原本就停著的組不叫醒，你回答了它的問題才例外。這段期間它每次回覆你時最後問要不要恢復，沒有人在做事時主動問一次，被壓縮過之後可能多問一次
- 在主 session 說「繼續」是全部恢復，包括先前單獨叫停的，它只告訴你恢復了哪幾組，不再問。在某一組的 window 說「繼續」只算那一組。「繼續，但是 A 先不要」恢復其他做到一半的組，而 A 還停著，所以仍然不開新的組
- 實作者做到一半停下 (例如用量用完或被你叫停) 時，先叫原本那一個接著做，叫不回來才派新的，因為新的要重讀一次，多花用量

### repo：改動走分支與 PR，merge 進長期主線由你按

- 每一組 ticket 從長期主線開一條 integration branch，每張 ticket 再開自己的分支與 worktree，做完在本機 merge 回 integration branch。一組都做完、審過、由沒寫過它的 agent 實際操作過，才 push 並開一個 PR，裁決與完整的 review 與驗收報告放在 PR 的留言。merge 進長期主線由你按，之後還開著的 issue 與留著的 worktree 由在場的 agent 收拾，沒有 agent 在場時等下一份 spec 開工才收。worktree 裡有只存在那裡的東西 (例如沒 commit 的改動、submodule 裡沒 push 的 commit、`.env`)，或進度檔已經被你刪掉時，它會留著，要自己刪。submodule 是淺層的 (`shallow = true`)，或上游有不在任何 branch 上的 tag 時，也可能每次都留著，因為離線分不出那個 commit 是抓來的還是只有你這裡有
- 在主 checkout 的根目錄建 `.problem-router/`，放進度檔、review 與驗收的報告、每個 owner 的第一則指示，以及實測與 demo 用的 prototype，裡面有一個內容是 `*` 的 `.gitignore`，所以不會出現在 `git status`。prototype 的資料夾在 spec issue (沒有 spec 的小變更是它自己的 issue) 關掉之後刪掉，不另外問你，刪之前先把結論寫進 ticket、spec 或 ADR。同一個主題還有 spec 沒發出去或沒結束時留著，裡面有看不出是這條流程放的檔案時也留著並告訴你。merge 時沒有 agent 在場的，下一份 spec 開工才清。其他檔案不會自動刪，PR 都 merge 之後可以整個資料夾刪掉，還沒 merge 時刪掉的話，中斷的工作就接不回來
- 改到 manual 描述的行為時，在同一條分支改 manual
- 談需求時不改 repo 裡的檔案，談定的事先記在 `.problem-router/prototypes/<主題>/NOTES.md`，`GLOSSARY.md` 與 ADR 由實作的 ticket 在自己的分支改，所以你在 PR 裡看得到。某則 ADR 的決定被取代時，舊的檔案會刪掉，舊的做法與放棄的理由寫在新的那則，全文從 git 找
- 用 `mattpocock-skills:wayfinder` 時，每張 map 從長期主線開一條 `map/<編號>-<slug>` 分支與 worktree，manual、ADR 與 `GLOSSARY.md` 都 commit 在那裡，所有的票都解完就替它開一個 PR，由你 merge，之後的 spec 不會停下來等
- 談需求時會自己寫小腳本實測，不先問你。要花錢、會動到別人的系統或收不回來的實驗才會先問

### 驗收：實際啟動你的程式操作，再告訴你結果

- 驗收時實際啟動你的程式並操作。這一組改到的操作介面 (例如命令列、網頁) 還沒有 verify skill 時，在 `.claude/skills/verify-<名稱>/` 建一支，跟那一組的 PR 一起進來，之後的驗收都用它，小變更則不建。好幾組都改到同一個介面時只由其中一組建，寫在 spec issue 的分組裡
- 一份 spec 有好幾組時，每一組驗收完都在 spec issue 留一則留言，標題寫驗收過或還沒驗收過。主要功能沒辦法實際操作時 (例如要真的帳號或硬體) 是後者 (你開工前就知道那一項測不了而接受的除外，這時記驗收過，留言寫出是哪一題與你的原話)，PR 照樣開，其他組也照常做，只有要用到它程式碼的組會等你說可以、自己試過，或直接 merge 那個 PR。都驗收過之後另開一條名稱以 `-acceptance` 結尾的 branch 與 worktree，把各組併在一起再驗一次，它不會 push，全部 merge 並比對過之後刪掉。併起來找到問題時，那一組的 PR 還沒 merge 就退回它修，並馬上請你先不要按 merge。已經 merge 的另開一張小變更的 issue 與 PR 直接修，不等你說要做
- 一組驗收過、PR 開好時告訴你一次，harness 有推播工具時也發推播，單張 ticket 做完不說。PR 要等別的 PR 先 merge 時，會請你 merge 完說一聲，因為它看不到你在網頁上按了 merge，要你說了才會更新下一個 PR
- 前面那一組 merge 之後，已經驗收過的後面那一組併進最新的內容。程式一個字都沒變時沿用原本的驗收結論，不重跑檢查，也不請你先別按 merge。有變化才退回去重新檢查

### Codex 與 Gemini：花你在那兩家的用量，讀到的檔案會送出去

- 架構有爭議時，把同一個設計問題交給 Codex 與 Gemini 各做一版，花的是你在那兩家的用量
- 過夜的工作結束時，把進度檔、`git log`、交接留言與 findings 給 Codex 或 Gemini 檢查一次，花的是你在那兩家的用量。找到而且查證成立的寫進那一組的 PR，對話紀錄不會給它們
- 每個 review 點在背景跑一次 Codex，但是一組只有一張 ticket 時 (小變更也是) 的 final review 不跑它。修了它提的問題，或你在 PR 上要求的修改做完之後再跑一次 (再審只剩小問題、修正也只有幾行時不跑)，一次最久 50 分鐘，花的是你的 Codex 用量
- review 時，Codex 在 container 裡與 sandbox 起不來的 host 上不用 sandbox (Codex 限制自己能讀寫什麼的隔離機制)，以你的身分跑，沒有寫入限制，也不要求核准，理由見 [ADR 0002](../../adr/0002-bypass-codex-sandbox-that-cannot-start.md)
- 派 `problem-router:external-model` 時，外部模型的回答寫進派的人指定的路徑，那裡已經有檔案、資料夾或 symlink 時不會跑，什麼都不蓋掉也不刪掉。路徑是型號設定檔或登入檔的位置時，即使那個檔案還不存在也不會跑。一次最久 50 分鐘，花的是你的 Codex 或 Gemini 用量，加上一個 Haiku subagent 的少量 Claude 用量
- 問題檔的內容、模型讀過的檔案與它跑的指令的輸出會送到 OpenAI 或 Google
- 派 Codex 改檔案時，它改得到的只有派的人指定的那個 worktree，改不到主 checkout、別的 worktree、`/tmp`、家目錄，也改不到那個 worktree 的 `.git`。sandbox 起不來時不會跑。例外是在 container 裡可以不用 sandbox，那時它改得到 container 裡的任何檔案，回報裡會寫明這次沒有用 sandbox，理由見 [ADR 0005](../../adr/0005-sandbox-required-to-write.md)。Gemini 改檔案時沒有這個限制，見下面。兩邊都被要求不 commit，由派的人看過 diff 再 commit
- 改檔案之前，worktree 裡跟外面共用內容的檔案 (hard link) 會先換成自己的一份，因為改其中一個名稱，另一個名稱的內容也跟著變。uv 與 pnpm 裝的套件就是這樣連到家目錄的快取，所以那個 worktree 的 `.venv` 或 `node_modules` 會多佔磁碟空間，最多是那些套件的大小。裡面有讀不了的資料夾時不會跑，並告訴 agent 是哪一個，因為看不出裡面有沒有這種檔案，而模型仍可能打開它們
- 改完之後，腳本會檢查 worktree 裡有沒有多出或改到 git 會拿來執行程式的東西，例如子資料夾裡多了一個 `.git`。有的話回報 `unsafe git`，而 agent 會告訴你是哪些路徑，不會自己刪。你看過之前，不要在那個 worktree 跑任何 git 指令，編輯器的 git 面板也會跑，所以也先不要用編輯器打開它
- 你從啟動了 worktree 裡的 `.venv` 的終端機開 Claude Code 時，`PATH` 有 worktree 裡的資料夾，外部模型寫進去的程式會蓋掉系統的指令。所以跑的時候腳本不從那裡找任何程式 (`codex` 只裝在那裡就算沒裝)，跑完發現那裡多了或改了 `git` 或跟系統指令同名的程式時，一樣回報 `unsafe git`
- 外部模型改到被 git 忽略的檔案時，例如 `node_modules` 裡的套件，回報會列出是哪些，因為 `git status` 看不到，commit 裡也不會有
- 問 Codex 時，那個 agent 的「只回答」模式改不到任何檔案，也寫不到 GitHub 這類外部服務。做法是 Codex 一定在唯讀的 sandbox 裡跑，而且那一次不載入你的 `config.toml`、hook、放行規則、外掛與 ChatGPT 的連接器，所以你在 `config.toml` 設的型號與 MCP server 對它沒有作用。`/etc/codex/` 裡給整台機器的設定會照樣載入，所以能從指令列關掉的在那一次會被關掉，其餘的只要有一項不能確定無害就不跑。例外是 Codex 照常把自己的 session 紀錄寫進 `~/.codex`。改檔案時也一樣關掉這些，另外 Codex 會在 `/dev/shm` 留下一個 `codex-bwrap-` 開頭的小資料夾，那是它自己記錄 sandbox 用的
- 問 Gemini 時沒有 sandbox：`agy` 在派的人指定的資料夾裡啟動，用你的環境變數與 `~/.gemini`，不詢問任何權限，所以你與 repo 設定的 hook、MCP server 與外掛都會執行，模型能跑指令、上網，讀得到也改得到你改得到的任何檔案。「只回答」只是拒絕它編輯檔案的工具，並叫它不要改。對話紀錄照 `agy` 平常的做法存在 `~/.gemini` 底下

## 需要什麼

缺了前四項流程就走不下去，tmux 只有好幾組各開一個 window 時才需要，最後三項是選用的：

- **`pstack`、`doc-formats`、`superpowers` 與 `mattpocock-skills`**：plugin 的依賴。談需求時讀程式、翻歷史與做 prototype，以及驗收整個 PR 時，照的是 [`pstack`](../pstack/index.md) 的 skill，進度檔也用它的 `log.sh` 寫。看長文件時靠 [`doc-formats`](../doc-formats/index.md) 列出目錄。在 Codex 上要自己裝，見 [README 的安裝](../../../README.md#安裝)。點名了哪幾支 skill，見[依賴圖與升級矩陣](../dependencies.md)
- **repo 的設定**：`docs/agents/` 的 `workflow.md`、`issue-tracker.md` (含〈待決問題的操作〉一節，GitHub 與 GitLab 再加〈PR 的操作〉)、`triage-labels.md`、`domain.md`，有 manual 的 repo 再加 `manual.md`，以及 tracker 上的 triage、`wayfinder:*` 與種類標籤。缺了它會請你跑 [`setup-problem-router`](setup-problem-router.md)，而 `issue-tracker.md` 只少了〈待決問題的操作〉，或 `workflow.md` 記的版本比 plugin 舊時，請你跑的是 [`upgrade-problem-router`](upgrade-problem-router.md)，〈PR 的操作〉不見時也是跑它補回來
- **Python 3**：跑 `codex-review.py`、`external-model.py` 與 `open-owner.sh`，只用標準函式庫，在 Claude Code 上也用它讀出 `pstack` 的安裝路徑
- **git 2.36 以上**：審整個 PR 之前，用 `git log --remerge-diff` 列出解過的衝突，[2.36 才有這個參數](https://github.com/git/git/blob/master/Documentation/RelNotes/2.36.0.adoc)。Ubuntu 22.04 內建的是 2.34，跑到那一步會失敗
- **tmux，加上 zsh 或 bash**：好幾組各開一個 window 時才需要。tmux 的預設 shell 是別種、或你不在 tmux 裡時，改成一組做完再做下一組
- **`tools`**：選用，不在依賴裡。開 owner 失敗而需要你動手時 (例如信任資料夾、登入)，裝了就由 [`tools:tmux`](../tools/tmux.md) 在你的 tmux 裡替你開好那個 window，沒裝就告訴你在哪個資料夾自己開。開 owner 本身不需要它
- **`zyx`**：選用，不在依賴裡。裝了就在 review 之前跑 `zyx:alint`，檢查文件時跑 `zyx:human-voice`，沒裝就略過，也不通知你
- **Codex CLI (`codex`)**：每個 review 點的第二個 reviewer (一組只有一張 ticket 時的 final review 除外)，`problem-router:external-model` 問 Codex 與讓 Codex 改檔案時也用它。沒裝、沒登入、撞到用量上限、逾時或跑失敗時都略過那一次，只剩 subagent reviewer，流程不停，也不通知你。所以登入過期時沒有人會提醒，想確認它有沒有在用，就看 `.problem-router/reviews/` 底下每一組的資料夾裡，檔名有 `codex` 的那幾份，第一行是不是 `ok`。斷網時 Codex 不會自己結束，那一次要等滿 30 分鐘才略過，所以 review 那一步會特別久

只有派 `problem-router:external-model` 時才需要下面這幾項，缺了它只是略過或回報原因，流程照做：

- **Gemini 的命令列工具 (`agy`)**：只有要用 `problem-router:external-model` 問 Gemini 時才需要，缺了就略過，不停下來問。用你平常的登入，存在檔案或桌面的 keyring 都可以。不需要 `bwrap`，一般的 container 裡也能用
- **`problem-router:external-model` 要的 sandbox**：Codex 的 sandbox 起不來時它直接回報 `blocked no-sandbox`，不像 review 會改成不用 sandbox 跑，在 container 裡也一樣，因為它的保證就是改不到檔案。只有一個例外，在 container 裡派 Codex 改檔案時會不用 sandbox 照樣跑。toolbox 與 distrobox 跟本機共用家目錄，所以不算 container。派 Codex 改檔案還需要 Linux 的 `/dev/shm`，所以在 macOS 上會是 `blocked no-sandbox` (沒有實測)。讓 sandbox 起得來的做法見下面的〈讓 sandbox 在 Ubuntu 24.04 以後起得來〉
- **改檔案時要一個 worktree 與 `git`**：派 `problem-router:external-model` 的那個 session 照 `external-models.md` 自己用 `git worktree add` 建，你不用準備。Codex 在 sandbox 裡改檔案時沒有網路，所以它派之前要先在那個 worktree 裡裝好套件
- **`/etc/codex/` 裡只有確定無害的設定**：大多數機器沒有這個資料夾，有的話通常是公司管理的電腦，沒有的機器不受影響。常見的公司設定照樣能跑，例如指定型號、思考程度、sandbox 與核准的方式、遙測、登入方式、禁止讀的檔案。`config.toml` 的 MCP server、`notify`、信任的資料夾、交給另一個模型核准 (`auto_review`) 與打開的功能也不影響，因為那一次會先關掉。出現清單以外的項目時，`problem-router:external-model` 回報 `blocked machine-settings` 並指出是哪個檔案的哪一項，例如 `managed_config.toml` 或 `requirements.toml` 只准由另一個模型核准，或任何一個檔案關掉 `shell_tool`、設了自訂的模型供應商或權限設定檔 (`allowed_permission_profiles`)，而 `rules/` 裡只要有 `.rules` 檔就算，不看規則的內容。改檔案時多擋一種，也就是 `managed_config.toml` 或 `requirements.toml` 讓 sandbox 多寫別的資料夾、開網路、寫得到暫存資料夾，或只准唯讀。讀這些檔案要 Python 3.11 以上，讀不懂也一樣回報
- **`~/.config/problem-router/external-models.json` (選用)**：你想讓外部模型固定用哪個型號與思考程度時才需要，格式見 `external-models.md`。檔案寫錯時那一次不會跑，並回報哪裡錯，不會改用預設。型號寫錯或已經下架時，要等 Codex 或 Gemini 拒絕才知道，那一次回報 `skipped error`，session 會把它的訊息轉告你
- **執行 `python3` 的權限**：`problem-router:external-model` 在背景跑一條 `python3` 指令，在會逐項詢問的權限模式下，每派一次就在主 session 問你一次。被拒絕時它回報 `failed` 與拒絕的訊息，不會換別的方式跑

想知道自己的 host 屬於哪一種，就跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true`，結束碼不是 0 而且印出 `bwrap:` 開頭的行，就是 sandbox 起不來。bwrap 是 Codex 用來建 sandbox 的工具，Ubuntu 24.04 以後預設不讓它建 user namespace (Linux 讓程式在自己的隔離範圍裡當管理者的功能)，所以要讓 Codex 保持唯讀，就給 bwrap 一份 AppArmor profile (Linux 限制單一程式能做什麼的設定)，或在整台機器允許 unprivileged user namespaces。做法見下一節。host 上真的沒用 sandbox 時，一組 ticket 或一個小變更做完的報告會說一次「Codex 在這台機器上沒有 sandbox」，ticket 的交接留言裡也有這一句。container 裡不說，因為那裡本來就不期待 sandbox 能用。

### 讓 sandbox 在 Ubuntu 24.04 以後起得來

Ubuntu 24.04 的套件 `apparmor-profiles` 裡有一份現成的 profile，讓 `bwrap` 建得了 user namespace，但它預設不啟用，要自己複製過去再載入：

```bash
sudo apt install bubblewrap apparmor-profiles
sudo cp /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/
sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
```

這三行沒有在一台全新的機器上從頭跑過。確認過的是 Ubuntu 24.04 的那個套件裡有這個檔案，而且內容跟一台 sandbox 起得來的機器上正在用的完全相同。profile 放在 `/etc/apparmor.d/`，所以重開機後仍然有效。做完再跑一次上面檢查 `bwrap` 的那一行，沒有印錯誤就好了。

Ubuntu 26.04 已經內建這份 profile，只要裝 `bubblewrap`，不用跑後面兩行，而且照著跑 `cp` 會找不到檔案。這是看套件內容得知的，沒有在 26.04 上試過。

## 維護注意

**上游的覆寫**：依賴的升級 PR 裡出現下面任何一種變動，都要回頭看括號裡的檔案，因為那裡的覆寫可能失效或變成多餘：

- 被點名的 skill 改名或被移除，每週檢查的 PR 會標出「新版沒有這個 skill」。`superpowers` 與 `mattpocock-skills` 的新版不等升級 PR 合併就會到使用者的機器上，而 CI 的安裝測試裝的也是最新版，所以它可能在跟升級無關的 PR 上先紅。紅了先看它指的名稱是不是這個 PR 加上或改到的，不是的話才是上游移除了
- `pstack` 的 `log.sh` 改了位置、參數或欄位 (`progress-file.md`)，要看什麼見 [pstack 的維護注意](../pstack/index.md#維護注意)
- `mattpocock-skills:code-review` 改了範圍的給法、改了找 spec 的順序，或不再是 Standards 與 Spec 兩個 sub-agent (`acceptance.md`〈審整個 PR〉、`spec-layer.md`〈整份 spec 的驗收〉，以及 `findings.md`〈派 reviewer 時附上的回報欄位〉，因為欄位貼進它們的 prompt)。1.3.2 起它連還沒 commit 與沒加進 git 的檔案也看，所以 `acceptance.md` 要 worktree 先乾淨，reviewer 也不在裡面放檔案
- `mattpocock-skills:pr` 拿掉 Summary 那一節的圖與 diff 範例 (`acceptance.md`〈PR〉)
- `pstack:blast-radius` 第一步不再是讀改動，或不再分出已經證明與沒證明的前提 (`changing-decisions.md`〈要改共用的程式時，派 subagent 照 `pstack:blast-radius` 查〉)，因為那裡在沒有 diff 時用一份清單換掉第一步。它問好幾個模型的那一步改名或搬走時也看同一節，那裡寫了不做
- `pstack:blast-radius` 不再列出 Risks，或 `pstack:interrogate` 改了意圖從哪裡來、不再替每個 subagent 開 worktree (`acceptance.md`〈審整個 PR〉)
- `pstack:create-verification-skill` 改了 skill 放的位置、`features/` 的寫法或小節編號，或不再只挑一個主要的介面 (`acceptance.md`〈每個操作介面一支 verify skill，審 PR 之前先補好〉)
- `pstack:show-me-your-work` 改了〈Cross-model review of the trail〉要找的四種問題 (`acceptance.md`〈過夜的工作做到開好 PR 為止〉)，因為那四種是抄過來的
- 那四支 `mattpocock-skills` 改成模型也能觸發，或別支改成只有人能觸發 (`SKILL.md`〈Step 1：分岔〉)
- `mattpocock-skills:to-spec` 改了範本的節名、改了跟使用者確認測試位置的那一步，或不再禁止寫檔案路徑，以及 `mattpocock-skills:to-tickets` 改了問使用者切法的那一步、不再禁止寫檔案路徑，或不再禁止改 parent issue (`spec-layer.md` 裡給使用者貼上的兩行)，因為那兩行覆寫的就是這些
- `mattpocock-skills:codebase-design` 的 `DESIGN-IT-TWICE.md` 改名或搬走，或 `pstack:architect` 改了挑設計的三個標準 (`spec-layer.md` 的架構一節)。標準是抄過來的，因為原文只有一句，而叫 agent 去讀的話，它會照原文改走 `pstack` 的另一支 skill `arena`
- `mattpocock-skills:grilling` 改了事實由誰查、查的時候其他題目等不等 (`clarify.md` 第 4 步的覆寫)。1.3.1 的原文寫了不等，1.3.2 拿掉那一句，所以覆寫要在兩種寫法下都說得通
- `mattpocock-skills:domain-modeling` 不再當場改 `GLOSSARY.md` 與 ADR，或會改別的檔案 (`clarify.md` 第 4 步的覆寫，以及貼給使用者的那一行)
- `mattpocock-skills:domain-modeling` 的 `ADR-FORMAT.md` 改了決定被取代時怎麼做 (`clarify.md`〈ADR 被取代時，寫新的、刪掉舊的〉)。1.3.1 用 `status` 標記，從 1.3.2 起跟我們一樣刪掉舊的
- `mattpocock-skills:wayfinder` 改了票的類型，或 prototype 票不再叫 `mattpocock-skills:prototype` (`clarify.md` 的 wayfinder 那一節)
- `pstack:poteto-mode` 的 `playbooks/prototype.md` 搬走、改名或改了步驟 (`clarify.md` 的 prototype 那一節)。檔案還在不在由 `scripts/check_pstack.py` 檢查，步驟改了要自己看。覆寫的是原文的 control skill、scratch dir，以及做完接 Feature 或 architect
- `pstack:setup-pstack` 改了寫檔的位置 (`~/.claude/rules/pstack-models.md`)、`feature, refactoring` 與 `bug-fix` 這兩列的名稱，或值的格式 (`opus xhigh` 這種模型加思考程度，以及 `inherit-parent`、`auto`)，或 `docs/harness/claude-code.md` 的〈Models〉不再是把值換成 `model` 與 `effort` 的表 (`ticket-layer.md`〈實作者用哪個模型〉)。檔案在不在由 `scripts/check_pstack.py` 檢查，其他的沒有檢查會變紅，而列名對不上時 agent 會當成沒設定，不出聲地改用 sonnet
- `pstack:sharpen`、`how`、`why`、`teach`、`reframe` 改了用途 (`clarify.md` 的第 1 到第 4 步)，因為什麼情況用哪一支是照它們現在的用途寫的
- `zyx:alint` 改了 `--base` 參數或規則從哪裡讀 (`ticket-layer.md` 第 4 步)，或 `zyx:human-voice` 改名 (`acceptance.md`〈文件檢查〉)。`zyx` 不在依賴裡，每週檢查看不到它
- GitHub、GitLab 的 `Closes` 這類關鍵字不再接受跨 repo 的寫法 (`spec-layer.md`〈引用 issue〉)，依據是 [GitHub](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) 與 [GitLab](https://docs.gitlab.com/user/project/issues/managing_issues/) 的文件

**檔案之間的耦合**：下面每一組改一邊就要改另一邊：

- `progress-file.md` 的格式是跟 env_setup 的 smart compact 共同的約定，它從一個 session 最後寫的那一份讀出單位做到哪裡，看用量還夠做幾個單位，再決定什麼時候換帳號，所以總機不能寫別組的。資料夾的位置、編號的寫法、`todo`、`done`、`dropped` 三個字，以及指令裡要看得到 `log.sh` 與完整路徑，改其中一項就要兩個 repo 一起改
- `codex-review.md` 寫出 `codex-review.py review` 的 `--base`、`--spec`、`--findings` 三個參數，也靠它的介面判斷結果：結束碼不是 0 就是呼叫錯了，是 0 而第一行不是 `ok` 就是這一次不能用。等級對應 (P0、P1 是 Critical，P2 是 Important，P3 是 Minor) 要跟腳本寫給 Codex 的那一句相同
- 每一輪 review 留下的檔名寫在 `ticket-layer.md` 第 5 步，`codex-review.md` 的指令、`findings.md` 的格式與 `progress-file.md` 的接手步驟都照它找檔案
- re-review 要不要叫 Codex、從哪個 commit 看起，都從上一輪的 findings 檔讀出來，所以 `findings.md` 的格式不能少了每一條的來源與看的範圍
- re-review 只剩 Minor 而修正只有幾行時不再跑一輪，寫在 `ticket-layer.md` 第 5 步的開頭、第 4 小步與完成判準，`progress-file.md` 的接手步驟與 `acceptance.md`「上次審到的 commit」照它，因為接手的人與收尾的人不一定讀過第 5 步，改條件時一起改。哪些 Minor 要修只寫在 `findings.md` 的分類表
- `codex-review.py` 在 re-review 時給 Codex 的指示點名 findings 檔的〈要修〉那一節，要它只回報那一節的每一條修好了沒有，因為不修的也寫在同一份檔案。`findings.md` 的範本改這個節名時兩邊一起改
- 整份 spec 的驗收什麼時候開始，寫在 `main-session.md`〈一組做完之後，由總機告訴使用者，由 owner 收拾〉、`spec-layer.md`〈收尾〉第 5 步與〈整份 spec 的驗收〉的開頭、`progress-file.md` 的接手步驟，因為總機、自己帶組的主 session、做驗收的人與接手的人讀的是不同的地方，改條件時四處一起改
- `<組名> 另開小變更` 那一列的寫法在 `acceptance.md`〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉，`main-session.md` 的接手步驟、`progress-file.md` 的接手清單與 `spec-layer.md` 關 spec issue 的條件靠它認出還在做的小變更，改它的寫法時一起改
- `spec-layer.md`〈開工對帳〉靠進度檔的 `worktree` 列認出哪些 worktree 是這條流程開的，那一列的寫法在 `progress-file.md`
- 怎麼叫 Codex 與 Gemini 問問題、改檔案只寫在 `external-models.md`，`SKILL.md`〈三層〉、`spec-layer.md` 的架構一節與 `acceptance.md` 的過夜一節連到它。`acceptance.md` 與 `spec-layer.md`〈收尾〉指到 `owners.md`，怎麼傳訊息、怎麼等別的 session 只寫在那裡。什麼時候通知哪一組、開哪一組只寫在 `main-session.md` (`acceptance.md` 指到它的〈一組做完之後〉)，而「驗收過」與「還沒驗收過」是什麼意思只寫在 `acceptance.md`
- `spec-layer.md` 規定的架構一節是 `ticket-layer.md` 第 1 步檢查前提與測試切入點的依據，它也用小標題指到〈只有主 session 改 spec issue，每次修改留一則留言〉、〈分組寫回 spec issue 的架構一節〉與〈開 integration branch〉，節名改了要一起改
- 既有問題的 `waiting` 列靠 decision 開頭的 `既有問題` 分辨，寫法在 `acceptance.md`，`progress-file.md` 與 `main-session.md` 的接手步驟用它把這些列挑出來，也用它排除在「做到一半」之外，改這個詞時三處一起改
- `debugging.md`〈偶爾才紅的：修的是先後順序，重跑轉綠不算沒事〉指到 `mattpocock-skills:diagnosing-bugs` Phase 1 的小節名 `Non-deterministic bugs`，並改寫它完成判準裡的 `Deterministic`。上游改了這兩處要一起看。`ticket-layer.md` 有兩處用節名指到這一節
- `ticket-layer.md` 開頭靠的是 Claude Code 在 subagent 做完時通知派它的 session，用 `SendMessage` 叫回來的也通知，而 `SendMessage` 的結果不寫這件事。改版後不通知的話，owner 會停在那裡等不到結果
- `main-session.md` 寫出 `open-owner.sh` 的三個參數、`--own-session`、它印的 `name:`、`attach:`、`has begun` 與「已經有總機」那一則訊息，`tools:tmux` 也寫出 `--own-session`。`spec-layer.md` 的〈授權〉、`SKILL.md` 的分岔表與尺寸表、`resume-old-work.md` 指到 `main-session.md`，`spec-layer.md`〈只有主 session 改 spec issue，每次修改留一則留言〉與 `pausing.md` 指到 `owners.md`
- `main-session.md` 的第一則指示點名 `owners.md` 與它的接手那一節、`ticket-layer.md` 的七步，以及 `spec-layer.md` 的〈開 integration branch〉、〈ticket 迴圈〉與〈收尾〉，並把授權留言的內容抄給 owner，所以〈授權〉的項目增減時，看範本涵蓋得到嗎
- owner 停下來時記的 `<組名> 停著` 寫在 `owners.md`，只說它有沒有在做事，使用者讓不讓它做看總機的 `叫停期間` 列。`progress-file.md` 的〈其他的列〉與接手步驟、`pausing.md`〈回答〉靠 `停著` 分辨能不能直接接著做，改其中一處時其他要一起看。自己一組接一組帶的主 session 沒有 `叫停期間` 列，叫停也記在 `停著`，接手步驟挑進度檔的清單把它排在最前面，因為挑中之後只讀那一份，排在後面就看不到別組的叫停
- 開下一組的條件在 `main-session.md`〈平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個〉，它數的東西寫在別的地方：owner 什麼時候通知、怎麼記停著在 `owners.md`，暫停怎麼辨認在 `pausing.md`，驗收留言與收尾退回的 `step` 在 `acceptance.md`，分組在 `spec-layer.md`，叫停期間誰能動在 `main-session.md`〈使用者叫停：都停好了才回報，他說繼續之前不派新的工作〉，指令照 `progress-file.md` 的欄位。改其中一項時，看那一節還數得出來嗎
- 停下的步驟只寫在 `pausing.md`〈使用者叫停或要改決定時，在乾淨的地方停〉，`main-session.md`、`owners.md` 與 `changing-decisions.md` 指過去
- 叫停與改決定在進度檔記的列，靠 `main-session.md`〈平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個〉那行指令撈出來，它認 decision 的結尾 (`停著`、`等空位`、`等確認`) 與整個等於 `叫停期間` 的，而 `progress-file.md` 的接手步驟與 `main-session.md`〈壓縮之後或換 session：先認出自己是總機還是 owner〉靠同樣的字分辨。改這些字時，寫幾列假的進度檔跑那行指令確認撈得到。`叫停期間` 每次有變動就再記一列完整的、只看最後一列，所以別件事不能用這個 decision。`pausing.md` 寫進 `停著` 那一列 why 的叫停地點與原話不能拿掉，因為接手的總機靠它們補記沒有總機收到的叫停，新的 owner 靠叫停地點認出使用者叫停的組
- 哪些行為要先問使用者、哪些小事要直接告訴他、哪些不說，只完整寫在 `pausing.md`〈什麼會暫停〉。`main-session.md`〈誰決定什麼〉與〈owner 問上來時〉、`spec-layer.md`〈切 ticket 之前：替使用者補上而要先問的行為，他同意了才往下〉、`ticket-layer.md` 第 1、3 步與〈實作者的規則〉、`owners.md`〈owner 決定不了的事先問總機〉、`acceptance.md` 的過夜回報、`findings.md` 的分類表、`changing-decisions.md` 開頭不走的那一種與 `closing-a-ticket` 第 1 步指過去，改標準時看它們那幾句還對不對，而要告訴他的小事在裁決列上的「告訴使用者」字樣，`pausing.md` 與 `acceptance.md` 兩處一起改。spec 寫錯時不問寫在 `main-session.md`〈誰決定什麼〉
- 實作者停在半路時叫回同一個，寫在 `ticket-layer.md` 第 3 步，`changing-decisions.md` 與 `progress-file.md` 的接手步驟指過去
- `changing-decisions.md` 傳給 owner 的訊息寫出它自己的〈owner 收到之後〉，`SKILL.md`〈回答使用者：講用起來的差別，直接說同不同意〉被 `pausing.md` 與 `changing-decisions.md` 指到，節名改了要一起改
- 用量的兩個上限分在兩個檔案：同時在做事的 owner 數在 `main-session.md`，一個 session 同時做的 ticket 數在 `spec-layer.md`〈一次一張還是並行〉，因為只有一組時不讀 `main-session.md`。這一頁的〈會動到什麼〉也寫了這兩個數字，改上限時一起改
- `SKILL.md` 的分岔與 `progress-file.md` 的接手步驟都指到 `main-session.md`〈壓縮之後或換 session：先認出自己是總機還是 owner〉，靠指示檔裡總機的名字與最後一行 owner 的名字分辨角色，所以改範本的那兩處時要一起看。開過沒有則看 `start` 列，所以 `resume-old-work.md` 轉換時不記它
- `pausing.md` 規定的 `paused` 與 `progress-file.md` 規定的 `waiting` 寫在進度檔，phase 不能是編號的樣子，不然 `progress-file.md` 的指令會把它算成單位
- `ticket-layer.md` 第 7 步看 `worktree-leftovers.sh` 有沒有輸出決定能不能刪 worktree，也寫了被忽略的檔案標 `!!`
- 這幾份檔案用小標題互相指：`ticket-layer.md` 指到 `findings.md`〈派 reviewer 時附上的回報欄位〉與〈修了三輪還有要修的，先檢查方向再往下修〉，`acceptance.md`〈審整個 PR〉指到 `ticket-layer.md`〈實作者用哪個模型〉，`findings.md`、`codex-review.md` 與 [`closing-a-ticket`](closing-a-ticket.md#維護注意) 指回 `ticket-layer.md` 的步驟、`acceptance.md`〈審整個 PR：該跑的同時派出去，一次修完〉與 `pausing.md`〈什麼會暫停〉，`spec-layer.md`〈收尾〉的每一步與 `acceptance.md` 的小節互相指，`codex-review.md` 還指到 `progress-file.md`〈壓縮之後或換 session 接手：先讀進度檔，再動手〉的第 4 點。`validate.py` 只檢查檔案在不在，不檢查〈〉裡的小標題，所以改標題時要自己找
- `SKILL.md`〈小變更〉、`spec-layer.md`〈收尾〉、`acceptance.md` 與 `progress-file.md` 用第幾步指到 `ticket-layer.md`，`acceptance.md` 還指到它第 5 步的第幾小步，`progress-file.md` 也寫了〈收尾〉有五步，增減步驟時一起改
- 後面的組能不能開工，看的是 `acceptance.md` 規定主 session 留在 spec issue 的驗收留言，而 `spec-layer.md`〈用到前面那一組的程式碼時，併它的 branch，不等使用者 merge〉看標題是不是「驗收過」，再照留言裡的 commit 併，所以標題與欄位兩邊一致
- 主要功能測不了時寫在 spec issue 的待決問題，不擋那一組開 PR，這個例外寫在 `spec-layer.md`〈收尾〉的開頭，因為其他還沒打勾的都會擋
- PR 開好之後回頭重做，靠 `acceptance.md`〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉先記的那一列 `step`，不然 `progress-file.md` 的接手步驟會照舊的那一列以為只剩等 merge
- `spec-layer.md`〈收尾〉第 1 步那段指令改了，就在用完就丟的 repo 裡重試，前面那一組分別用 squash、rebase 與 merge commit 進主線，主線再刪掉它加的檔案，看檔案有沒有跑回來。〈整份 spec 的驗收〉第 1 步用的是同一行
- 還沒 merge 的那一組跟長期主線衝突時，解法在 `<PR base>` 裡，`acceptance.md` 靠進度檔 `pr-base` 那一列記的 commit 找到它，那一列的寫法在 `spec-layer.md`〈收尾〉第 1 步
- PR 的〈要決定的事〉從 findings 檔與交接留言裡找開頭寫著「要使用者決定」的，那幾個字由 `findings.md` 的分類表規定
- `acceptance.md`、`spec-layer.md`、`ticket-layer.md` 與 `closing-a-ticket` 裡要先看目錄的地方都寫出 `doc-formats:reading-obsidian-markdown` 的全名，因為它不一定會自己觸發，只寫「先看目錄」時 agent 可能直接用 grep 找。它改名時一起改
- 給使用者貼上的指令裡寫著 `clarify.md` 第幾步、`clarify.md` 的 wayfinder 那一節與 `ticket-layer.md`〈實作者的規則〉，改步驟的編號或標題時，連那幾行指令一起改
- `clarify.md` 第 6 步寫出 spec 的「依賴的外部行為」一節，名稱在 `spec-layer.md`
- `clarify.md` 做完的 map 不算一組 ticket，但是別組照樣能等它，靠 `spec-layer.md`〈用到前面那一組的程式碼時，併它的 branch，不等使用者 merge〉併它的分支，靠〈開工對帳〉收它的 worktree，改這兩處時要看 map 還適不適用
- `codex-review.py review` 讀 `findings.md` 的 `## 派 reviewer 時附上的回報欄位` 底下的 fenced block，標題改了或沒有 fenced block 時，Codex 能用的情況下以結束碼 1 停下，刻意不當成 `skipped error`，因為少了回報欄位的 review 不能默默照跑。兩個檔案也要留在同一個資料夾
- `codex-review.py` 與 `external-model.py` 都從同一個資料夾的 `external_cli.py` 拿共用的部分 (啟動與停掉外部程式、登入檢查、判斷 container 與 sandbox、時間上限、等用量重置)，所以三個檔案要留在一起，改 `external_cli.py` 就是同時改兩支。`external-model.py` 另外從 `worktree.py` 拿改檔案前後的檢查，它也要留在同一個資料夾。兩支腳本會自己把那個資料夾加進 Python 的搜尋路徑並關掉 bytecode，少了前者，Python 的 safe-path 模式下會找不到模組，少了後者，安裝好的 plugin 資料夾會多出 `__pycache__`
- `agents/external-model.md` 寫了 `external-model.py` 在 plugin 裡的路徑與它的參數，並靠輸出的第一行是不是 `ok`、`skipped`、`blocked`、`partial`、`unsafe` 開頭分類，第一行以下的內容一律照抄，被 git 忽略的改動就是這樣送到派的人手上。`external-models.md` 的表列出每一種狀態，範例裡的型號抄自 `external-model.py` 的 `DEFAULTS`，問題檔的長度上限抄自 `GEMINI_PROMPT_LIMIT`。改狀態、參數或預設的型號時三個檔案一起改。「回答檔在就是 `ok`」靠腳本只收還不存在的路徑、只用建立新檔的方式寫入，前提是那個路徑只給過一次派工，因為兩次同時在跑時路徑都還不存在，檔案分不出是哪一次寫的
- `closing-a-ticket` 與 `acceptance.md` 找的 `codex-review.py: codex ran without its sandbox` 那一行，是 `codex-review.py` 的 `SANDBOX_NOTE` 開頭

**Codex CLI 的行為**：Codex CLI 不在每週檢查裡，要自己留意它改版，而單元測試用假的 `codex` 跑，真的 CLI 變了也不會紅。所以另外有一支指令對真的 Codex 逐項檢查下面這些行為，它要手動執行，CI 不會跑到它：

```bash
python3 tests/problem-router/problem-router/real_codex.py --free   # 不花用量的項目，約 10 分鐘
python3 tests/problem-router/problem-router/real_codex.py          # 全部，最後兩項各問真的模型一次，會花 Codex 用量
```

- **什麼時候跑**：Codex CLI 改版時，以及改了 `external-model.py` 的預設型號時跑全部。改了 `codex-review.py`、`external-model.py` 或 `external_cli.py` 傳給 Codex 的參數，或改了怎麼讀 Codex 的輸出時，跑 `--free` 就夠
- **在哪裡跑**：在 Codex 的 sandbox 起得來而且登入了 ChatGPT 的機器上跑。`machine-approvals` 與 `machine-harmless` 兩項要把 `/etc/codex/` 換成測試用的內容再開 sandbox，Ubuntu 24.04 的 AppArmor 不讓它這樣開，所以在那裡會略過，並印出在 container 裡跑的指令。不花用量的項目由本機的一個假模型回答真的 Codex，用的是暫存的設定資料夾，只有查用量重置時間與連接器的兩項用到你的登入。沒有一項會登入、登出或改你的 `~/.codex/config.toml`
- **怎麼看結果**：它先印 Codex 的版本，再印每一項是 `ok`、`FAIL` 還是 `skip`。`FAIL` 附上看到了什麼，以及哪支腳本的哪個部分靠這個行為，結束碼是 1。`skip` 是這台機器現在跑不了那一項，例如沒有登入、登入過期、連不上 OpenAI 或用量用完，它會說原因與要做什麼，不算失敗
- **哪一項查什麼**：`--list` 列出每一項查的行為與靠它的腳本，最後列出刻意不查的行為與理由。腳本開始依賴 Codex 的新行為時，在同一個檔案加一項

`codex-review.py` 依賴的是下面這幾項，其中登入檢查、`project_doc_fallback_filenames`、`codex sandbox`、用量上限、`codex app-server` 與兩個環境變數 `external-model.py` 也靠它們：

- `codex exec review` 用 `--base`、`--commit` 選範圍。`--base` 不能同時帶 prompt，所以 spec 的路徑、re-review 的 findings 路徑與回報欄位都走 `-c developer_instructions=...`
- `-c project_doc_fallback_filenames=["CLAUDE.md"]` 讓 Codex 讀 `CLAUDE.md`
- 預設帶 `-c sandbox_mode="read-only"`，在 container 與 sandbox 起不來的 host 改帶 `--dangerously-bypass-approvals-and-sandbox`。sandbox 在跑的時候才起不來時，`codex exec` 仍以結束碼 0 結束，只在 stderr 留一行 `bwrap:` 開頭的訊息，所以腳本靠這一行判成 `skipped error`
- `review` 在 container 外開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox，它不跑模型也不需要登入。腳本只在它以非 0 結束、而且 stderr 有 `bwrap:` 開頭的行時才不用 sandbox，所以這個子指令、它的結束碼或那一行一變，腳本就判不出 sandbox 起不來，退回開跑之後的 `skipped error`。這一項只在 Docker 裡測過，Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 印的是不是同一行還沒驗證
- 判斷在不在 container 時，除了 `/.dockerenv` 與 `/run/.containerenv`，也讀 `/run/systemd/container`，因為 LXC 沒有前兩個檔案，依據是 systemd 的 Container Interface 文件寫到 systemd 會把 container manager 的名字複製進這個檔案。WSL 2 上它的內容是 `wsl` (在 WSL 2 的 Ubuntu 實際看過，WSL 1 沒驗證)，而 WSL 2 是一整台 VM，所以腳本把 `wsl` 當成 host。文件沒說其他 host 上沒有這個檔案，那是腳本的假設，某個 host 上有而且內容不是 `wsl` 時，腳本會把它當成 container，那一次 Codex 不用 sandbox 跑，stderr 也沒有說明
- `-o` (`--output-last-message`) 把最後一則訊息寫進檔案，腳本把這個檔案當原文。stdout 也是同一則訊息，腳本不讀它而接到 DEVNULL，背景執行才不會因為 pipe 塞滿而卡住。進度與錯誤都在 stderr，所以用量上限的比對讀的是 stderr
- `codex login status` 的結束碼，0 是已登入，非 0 是沒登入
- `codex exec review` 或 `codex exec` 非 0 結束，而且 stderr 或 `-o` 的文字含 `usage limit`，就當撞到用量上限。用假的 API 回 HTTP 429 `usage_limit_reached` 時，Codex 0.179.0 以結束碼 1 結束，stderr 有一行 `ERROR: You’ve hit your usage limit` 開頭的訊息。真的帳號撞到上限還沒看過，而且 Codex 有好幾種措辭，所以比對放得很寬，措辭變了就比對不到，會回 `skipped error` 而不等重置
- `codex app-server` 以標準輸入輸出講 JSON-RPC，腳本依序送 `initialize`、`initialized` 通知與 `account/rateLimits/read`，從回應 `rateLimits` 的 `primary` 與 `secondary` 取 `resetsAt` (epoch 秒) 與 `usedPercent`。參數或回應的形狀變了，腳本讀不到 `resetsAt`，就不等重置而回 `skipped rate-limited`。回應裡有帳號 ID，腳本不印它
- 環境變數 `CODEX_THREAD_ID`、`CODEX_SESSION_ID` 有值就代表跑在 Codex 裡
- 連不上 OpenAI 時，Codex 0.179.0 不會結束，而是一直等網路，實際等了 15 分鐘還在等。所以斷網時腳本要等到自己的 30 分鐘上限才回 `skipped timeout`，不是馬上回 `skipped error`

`external-model.py` 另外依賴下面這幾項，在 Codex 0.179.0 上實測過，「只回答」那一項在 0.180.0 也測過：

- `codex exec ... -` 從 stdin 讀問題，原樣交給模型，包括引號、反引號、開頭的 `-`、CRLF 與結尾的換行，只會拿掉檔頭的 BOM。空白或不是 UTF-8 的內容 Codex 會拒絕，所以腳本先擋下來
- `--json` 讓 stdout 變成一行一個事件。腳本用 `error` 與 `turn.failed` 認用量上限與失敗的原因，用 `command_execution` 裡失敗的指令認 sandbox 起不來，也就是印出的每一行都以 `bwrap:` 開頭，而且那個指令不是自己去執行 `bwrap`，只在參數裡提到的不算。不讀一般模式的 stderr，因為那裡會重印問題與回答，問題裡引用一行 `bwrap:` 就會被誤認
- 「只回答」改不到檔案靠的是 `ANSWER_ONLY` 那一串參數，因為 sandbox 只管模型執行的指令，管不到 Codex 自己啟動的東西。只給 `--sandbox read-only` 時，`config.toml` 的 MCP server 與 `notify`、`hooks.json` 的 hook、`.rules` 放行的指令都在 sandbox 外面跑，寫得到檔案。登入 ChatGPT 的帳號還會自動帶進 GitHub、Linear 這類連接器與一個外掛的 MCP server，加了 `--ignore-user-config` 也還在，要 `--disable apps` 與 `--disable plugins` 才會消失。Codex 新增一種在 sandbox 外面跑的東西時，這裡要跟著補
- 上面那些旗標只擋掉使用者自己的檔案，`/etc/codex/` 照樣載入，`rules/` 也不受 `--ignore-rules` 影響。`SAFE_SETTINGS` 列出那裡可以出現的設定與值，其他的一律不跑，因為 `managed_config.toml` 與 `requirements.toml` 的優先權比指令列高，而且連看起來跟寫檔無關的設定都會打開一條路：`otel.headers_helper` 的指令在 sandbox 外面跑，`allowed_permission_profiles` 允許 `:workspace` 時 `--sandbox read-only` 就失效
- `/etc/codex/config.toml` 的優先權比指令列低，所以腳本用指令列蓋掉 `notify`、核准方式與 sandbox，再照檔案裡出現的名稱逐一關掉 MCP server、信任的資料夾與打開的功能。MCP server 一定要照名稱關，因為 `mcp_servers={}` 沒有作用，而關一個沒設定過的名稱會讓 Codex 直接失敗。功能也照檔案裡的名稱用 `--disable` 關，因為只關現在的名稱時，舊名稱 (例如 `codex_hooks`、`connectors`) 仍然有效，而 `-c` 不接受其中一些名稱。那裡有 Codex 不認得的功能名稱時，每次都會是 `skipped error`，診斷寫著 `Unknown feature flag`
- `requirements.toml` 的 `allowed_approval_policies` 沒有 `never` 時，Codex 改用清單裡的第一個。那是 `untrusted` 的話，模型的每個指令都被拒絕，它讀不到檔案也照樣回答，狀態因此是 `ok`，所以腳本這時改傳 `on-request`。`codex exec` 沒有人可以核准，要求離開 sandbox 時仍然會被拒絕
- macOS 的裝置管理與公司帳號從雲端下發的 Codex 設定，腳本讀不到，也沒有測過
- `--disable` 後面的功能名稱 Codex 不認得時會直接失敗，所以它拿掉其中一個功能的那一版，每次都會是 `skipped error`，診斷寫著 `Unknown feature flag`
- `--ignore-user-config` 仍然用原本的登入，但會忘記登入存在哪裡，所以腳本從 `config.toml` 讀 `cli_auth_credentials_store` 再傳回去，否則存在系統 keyring 的登入會找不到。用 `model_provider` 接別家 API 的設定則不會帶過去
- 思考程度用 `-c model_reasoning_effort=...` 傳。0.180.0 會警告這個寫法已經過時，要改用 `--effort`，而 0.179.0 還沒有那個旗標，所以等不用再支援 0.179.0 時才換
- 預設的型號寫在 `DEFAULTS`，是寫的當時最新的 GPT Astra。Codex 出新型號時用 `codex debug models` 查名稱再改

改檔案時另外依賴這幾項，在 Codex 0.179.0 與 0.180.0 上實測過：

- `--sandbox workspace-write` 預設連 `/tmp` 與 `$TMPDIR` 都可寫，所以腳本用 `ONLY_THE_FOLDER` 那幾個參數關掉，也明寫沒有其他可寫的資料夾與沒有網路。`.git`、`.codex/`、`.agents/` 與 `.aws/` 在可寫的資料夾裡仍然是唯讀的，Codex 為此在 worktree 裡建出暫時的空資料夾，跑完或被強制停掉時會自己拿走。只收到 SIGTERM 時不會拿走，所以腳本一律用 SIGKILL 停它，腳本自己被強制停掉時則靠 `end_with_parent()` 讓 Codex 一起被 SIGKILL
- 很多測試需要暫存資料夾，所以腳本把 `$TMPDIR` 設成 `/dev/shm`，因為 sandbox 給每個指令一份全新的 `/dev`，寫在那裡的東西出不去，指令結束就消失。代價是下一個指令看不到上一個留下的暫存檔，而且內容放在記憶體裡，上限是記憶體的一半。Codex 用使用者的 shell 跑指令，而 zsh 的 heredoc 不看 `$TMPDIR`，只看 `$TMPPREFIX`，所以兩個都要設
- 給模型的規則分成有 sandbox 與沒有 sandbox 兩份 (`IN_SANDBOX`、`WITHOUT_SANDBOX`)，因為「其他資料夾唯讀」「沒有網路」只在有 sandbox 時成立。改 sandbox 擋什麼的時候，兩份都要看
- 開跑前在同一組參數的 sandbox 裡跑一小段 Python (`WRITE_PROBE`)，檢查 worktree 與 `$TMPDIR` 可寫、其他地方不可寫、`/dev/shm` 不是本機那一份。跑 `true` 看不出這些
- 在 worktree 裡，Codex 從 worktree 自己的 `.codex/` 讀 MCP server，hook 卻是從主 checkout 的 `.codex/` 讀，而且 worktree 也要有 `.codex/` 才會讀。兩種都關掉了，但 `real_codex.py` 的陷阱要兩邊都放，對照組才會響
- 給模型的規則 (直接開始、不要 commit、不用改時最後一行寫什麼) 用 `-c developer_instructions=...` 傳，問題檔照樣一字不差。`managed_config.toml` 也設了它的話會蓋過這一份，模型就看不到規則，後果是它可能先回問，不影響改得到哪裡
- 沒有 sandbox 時 Codex 不會停掉指令留在背景的程式，所以腳本在檢查 worktree 之前先停掉所有還在跑的 (`nothing_left_running()`)，否則檢查完它還能再寫

「只回答」改不改得到檔案由 `answer-only` 查，改檔案時由 `write-` 開頭的五項查，連接器的工具有沒有關掉由 `connectors` 查，`/etc/codex/` 由 `machine-` 開頭的四項查。Codex 新增一種在 sandbox 外面跑的東西時，也在 `real_codex.py` 的 `set_traps()` 加一個會觸發它的設定，因為這幾項只看得到自己放的陷阱。

在 `SAFE_SETTINGS` 加一個設定時，先想它在改檔案時是不是也無害，不是就在 `SAFE_WRITE_SETTINGS` 另外寫，例如 `sandbox_workspace_write` 在唯讀時沒有作用，改檔案時卻會放寬範圍。接著在 `real_codex.py` 的 `HARMLESS_EXAMPLES` 加上它，值用允許的裡面最寬鬆的，再跑 `machine-harmless`，它兩種模式都試。功能不用加，因為它自己會列出每一個。這一項是 `FAIL` 就表示模型寫得出檔案，或讀不到檔案，那個設定不能放進清單。

**Gemini 的命令列工具 `agy` 的行為**：`agy` 平常會在背景更新自己，不在每週檢查裡，而單元測試用假的 `agy` 跑，所以它改版後要自己重測。`external-model.py` 依賴下面這幾項，沒有特別註明的是在 `agy` 1.6.4 上實測過，跟 sandbox 無關的行為在拿掉 sandbox 時沒有重測。權限規則、hook 與 MCP server 的載入、長指令、結束後不留程式在 1.6.6 上重看過，長度上限、空白回答、額度與 503 沒有：

- `--dangerously-skip-permissions` 讓指令、寫檔與抓網址都不詢問就執行。少了它，需要詢問的工具在非互動時讓整個回合取消，回答是空的而結束碼是 0，所以腳本仍把結果裡有 `denied_actions` 當成失敗
- 「只回答」另外用 `--settings` 拒絕 `write_file(*)`。`--settings` 裡的 `permissions` 會整組取代 `~/.gemini/antigravity-cli/settings.json` 的那一組，不是合併，所以腳本讀那個檔案，把你的整組規則連同這一條一起傳。`~/.gemini/config/config.json` 與 `config/projects/` 裡的規則不受影響，照樣生效。`agy` 把 `settings.json` 當成嚴格的 JSON 讀 (可以有 BOM)，有註解、多餘的逗號或型別不對時整個檔案被忽略而且不說，裡面的規則兩種模式都沒有作用，所以「只回答」遇到這種檔案回報 `skipped error`。使用者只拒絕特定指令 (例如 `command(rm)`) 時，同時有 `write_file(*)` 這條拒絕規則會讓「把輸出寫進檔案的指令」繞過它，這是 `agy` 自己的行為，`command(*)` 不受影響。改 `agy` 版本時，這幾項都要重測。`write_file` 與 `edit_file` 都用這個權限，被拒絕時模型收到錯誤後繼續答完。其他改檔的工具 (`notebook_edit`、`sed_file` 等) 預設的 agent 沒有，呼叫了只回 `unknown tool`。`agy` 多給模型一種用別的權限改檔的工具時，這裡要跟著補
- 啟動的資料夾到 repo 根目錄之間，以及 `~/.gemini/config` 的 hook、MCP server 會載入。同一段路徑上的 `AGENTS.md` 與 `GEMINI.md` 會自動載入，`CLAUDE.md` 不會，所以腳本在問題前面請它讀「資料夾」裡的那一份
- 超過 10 秒的指令會轉到背景，`agy` 等它跑完、叫模型再回一次才結束，所以測試跑得完，而模型開了伺服器或 watch 程式沒停時拿不到回答，腳本因此在問題前面請它先停掉。`--print-timeout` 不給時不限時，由腳本的時間上限停它
- 模型用 `setsid` 之類的方式脫離的背景程式，`agy` 結束後仍在跑，所以兩種模式都包在 `nothing_left_running()` 裡。這個腳本自己被強制停掉 (SIGKILL) 時，`agy` 跟著被停，那些脫離的程式沒有人停
- 從 stdin 給的內容只會拿掉檔頭的 BOM 與 NUL 字元。超過 191900 位元組左右時，`agy` 丟掉後面的部分而不說，所以腳本把整份內容 (規則、清單與問題) 的上限設成 `GEMINI_PROMPT_LIMIT`
- `--output-format stream-json` 每行印一個事件。回答是最後一則 `agent_response` 去掉一個換行，因為 `result` 的 `response` 是每一則訊息接在一起，包括「我先讀某個檔」。兩邊對不起來時腳本當成失敗
- `agy login --status` 不花用量，沒登入、過期或被撤銷時 stderr 有 `not signed in`，連不上網路時則是另一句話。它在 stdout 印出帳號的 email，所以腳本不印它的 stdout
- 額度用完時，`agy` 以結束碼 3 結束，錯誤裡有 `quota`，stderr 的 `AGY_ERROR` 那一行有 `RESOURCE_EXHAUSTED`。這是用假的 API 回 HTTP 429 測的，真的帳號用完時印什麼還沒看過。重置時間讀自 `agy usage --json` 的 `reset_time`，它不花用量，只看 `remaining_fraction` 是 0 或沒寫的那幾項
- Google 那邊一直回 HTTP 503 或斷線時，`agy` 重試約 10 次、過了 150 到 160 秒就自己以結束碼 3 結束，腳本回報 `skipped error`。這也是用假的 API 測的
- 模型一直回空的內容，或只有思考而沒有文字時，`agy` 會不停重問，而且每次都把整段對話重送一次，很快就會用掉每週的額度。所以腳本每秒看一次 `stream-json`，連續 5 次 (`EMPTY_MESSAGES`) 就停掉。一次空的回答是一個沒有文字、`state` 是 `DONE` 的 `agent_response`，後面接一個 `error_message`，中間有文字或工具就重新數。被截斷或被內容過濾擋下的回答 `state` 是 `ERROR`，`agy` 自己試 5 次就停，不算在內。`agy` 改了這些事件，腳本就認不出來，會退回等到 30 分鐘上限
- API 正常結束卻沒有說明結束的原因時，`agy` 的輸出跟完整的回答一樣，所以只傳到一半的回答會被當成 `ok`，腳本分不出來
- 型號與思考程度分開給，型號名稱裡已經有程度而又給了不同的程度時，`agy` 會拒絕
- 預設的型號寫在 `DEFAULTS`，是寫的當時最新的 Hydrogen。出新型號時用 `agy models` 查名稱再改

`agy` 改版時這樣重測，全程不花用量：在斷網的 container 裡，HOME 是空資料夾，`~/.gemini/antigravity-cli/settings.json` 寫 `{"modelProvider":"gemini"}`，環境變數 `GOOGLE_GEMINI_BASE_URL` 指到一個自己寫的假 API、`GEMINI_API_KEY` 隨便給，然後用 `external-model.py` 派兩種模式。由假 API 扮演模型，依序要求寫檔、改檔、跑指令、跑一個 30 秒以上的指令，以及用 `setsid` 留一個背景程式。「只回答」時寫檔與改檔要被拒絕而指令能跑，兩種模式都要拿到最後一則回答，結束後背景程式要不在。假 API 收到的第一則內容要是完整的問題，而 `init` 事件的工具清單與 API 收到的工具宣告裡有沒有新的改檔工具也看一次。額度的格式用 `agy usage --json` 看 `groups`、`buckets`、`remaining_fraction` 與 `reset_time` 還在不在。

**改檔案前後的檢查 (`worktree.py`)**：派的人在外部模型改完之後會跑 git，而 git 會執行 repo 的資料與設定裡指定的程式，所以 `unsafe git` 是保證的一部分。改它時留意這幾項：

- 主 checkout 的 git 資料只在 Codex 不用 sandbox 改檔案時檢查。Gemini 雖然也改得到，但是本機的其他 session 會同時在同一個 repo `push`、`rebase`、建 worktree，檢查了會誤報 `unsafe git`
- 模型自己 commit 時 worktree 可能沒有任何未 commit 的改動，所以另外比跑之前與之後的 `HEAD`，換了就算動工
- 檢查只比對檔案系統，不跑 git，因為 git 自己就會執行到要找的東西。確定沒有問題之後才用 `git check-ignore` 分出哪些改動是 git 忽略的。它遇到 submodule 裡的檔案會整個停下來，所以每個 repo 各問一次。沒有抓下來的 submodule 沒有自己的 repo 可以問，而 `git status` 也不顯示裡面的檔案，所以那裡的改動直接列出
- 腳本一開始就把 `PATH` 換成 `Watch.safe_path`，之後才啟動第一個程式，因為 `git`、`codex` 與 Codex 自己再啟動的程式都照 `PATH` 找。拿掉的是相對路徑、在 worktree 裡的，以及裡面有連結指進 worktree 的資料夾。模型的指令也拿到這一份，少了哪些資料夾寫在給它的規則裡，因為不確定 Codex 在 sandbox 外面會不會照那份 `PATH` 找自己的工具
- 被忽略的改動全部列出，不排除 `__pycache__` 這類快取，因為排除清單漏掉或寫得太寬時，會執行的檔案就跟著不見。最多列 `LIST_LINES` 行，原本就有的排前面。`unsafe git` 的清單用同一個上限，但每一種至少留一行，worktree 裡面與外面分開算，因為派的人依種類決定接下來怎麼做。上限不要調高，因為清單由 Haiku 照抄給派的人，實測 41 行時它漏抄了中間兩行，而派的人看不出來
- git 會把兩種東西當成 repo：有 `.git` (檔案、資料夾或 symlink) 的資料夾，以及直接放著 `HEAD`、`objects/`、`refs/` 的資料夾，也就是 bare repo。原本就有的 repo 與 submodule 不會被當成問題，除非裡面的東西被改了
- 比對 git 資料時，`HARMLESS_DATA` 列的是 git 平常就會改、而且不會從那裡執行程式的項目，其他的一律算改動，所以 git 之後多出新的檔案時會多報，不會漏報。`rebase-merge/` 不在裡面，因為 `git rebase --continue` 會執行它裡面的 `exec` 行，代價是在沒有 sandbox 的 container 裡，別人在主 checkout rebase 到一半時也會回報 `unsafe git`
- 你的 git 設定可能指到 worktree 裡的檔案，例如 husky 的 `core.hooksPath`，或 `filter` 用的腳本。開跑前讀 `git config --list` 與 `GIT_` 開頭的環境變數，被改的檔案只要完整的檔名出現在設定的值裡就算，因為值可以是一段 shell，例如 `"$(git rev-parse --show-toplevel)"/tools/clean.sh` 或 `cd tools && ./clean.sh`，從文字算不出它指到哪裡。代價是剛好同名時會多報，例如裝了 Git LFS (設定裡有 `git-lfs clean`) 而外部模型改了一個叫 `clean` 的檔案。不要為了少報幾個而去分析值的寫法 (去掉絕對路徑、略過第一個字)，因為會漏報。只有 `core.hooksPath`、`init.templateDir` 與 `include.path` 比對路徑，因為 git 自己去那裡找檔案，值裡沒有檔名。`NO_PROGRAM` 列的是不會被執行的設定，不在裡面的都當成指令。它看不出來的是那支程式自己再去讀的其他檔案，例如 `filter` 執行 `tools/clean.py`，而外部模型改的是 `tools/clean.py` 載入的另一個模組，因為要知道一支程式會讀什麼就得執行它
- 比對檔名時有幾個刻意的邊界。worktree 裡另一個 repo 的設定也拿整個 worktree 的檔案來比，因為它可以指到外層的腳本。檔名直接黏在長選項後面 (例如 `-fileclean.rules`) 不算，因為不看前後的字元時，叫 `a` 或 `x` 的檔案幾乎每次都會多報。檔案所在的資料夾從 repo 的根目錄算起有兩層以上，而且這個路徑出現在值裡時也算，因為 `python3 tools/strip` 執行的是 `tools/strip/__main__.py`，代價是設定寫 `tools/git/clean.sh` 時，改 `tools/git/` 裡的其他檔案也會多報。只有一層的資料夾不算，因為 `/usr/bin/less` 會讓 `bin/` 裡的檔案全部多報。整個值是數字，或是 `true`、`on` 這類開關時不當成指令，因為每個 repo 都有 `core.repositoryformatversion = 0`
- 判斷外部模型有沒有動工時，改到被 git 忽略的檔案也算，只有 `worktree.py` 的 `TEST_CACHES` 列的測試快取不算，因為模型光是跑測試就會留下它們。`git` 分不出哪些被忽略時，任何改動都算。寧可多算成動工，因為少叫一次只是派的人要再派，多叫一次會把同一件事做兩遍。失敗時的狀態是另一套：只要有任何改動，包括快取，就是 `partial`。例外是第一次已經有回答、叫它直接開始的那一次才失敗，而除了快取沒有改到任何檔案，這時狀態是 `ok`，回答檔是第一次的回答
- 叫它直接開始放在腳本裡而不是 Haiku，因為腳本比得出 worktree 有沒有變，Haiku 只看得到文字，還要多跑一輪才能再派一次。不用改的時候模型會在最後一行寫 `NO CHANGES NEEDED`，腳本看到就不再叫它。叫了之後兩次的回答都寫進回答檔，因為第一次常是「找到 X，要我修嗎」，第二次可能只答 `NO CHANGES NEEDED`，只留第二次的話派的人就看不到 X

**`external-model` agent 靠的 Claude Code 行為**：`agents/external-model.md` 依賴下面這幾項，在 Claude Code 2.1.358 上實測過。Claude Code 改版後，或改了那個檔案之後，照[測試 skill 的行為](../testing-skills.md)開一個 session 實際派一次：

- agent 檔內文的 `${CLAUDE_PLUGIN_ROOT}` 會換成 plugin 的安裝路徑。Bash 的環境裡沒有這個變數，所以只能寫在內文
- 背景的 subagent 結束回合之後，它開的背景指令繼續跑，結束時叫醒它。前景的 subagent 一結束，背景指令就跟著被停掉，所以 frontmatter 有 `background: true`，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/tools-reference#when-a-background-command-stops)
- 無人看管的 session (`claude -p`、CI) 裡，背景指令預設 30 分鐘就被停掉，`claude -p` 的 prompt 以文字傳入時是 10 分鐘，所以 Bash 呼叫要帶比 50 分鐘長的 `timeout`，依據是[同一頁](https://code.claude.com/docs/en/tools-reference#time-limit-for-background-commands)，沒有實測
- `claude -p` 在主對話最後一個回合結束後最多再等背景的 subagent 10 分鐘，到時就停掉它並丟棄結果，stderr 會有一行 `Background tasks still running`。`timeout` 管不到這個上限，所以在 `claude -p` 裡派它問較久的問題時，要把環境變數 `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS` 設成比 50 分鐘長 (例如 `3300000`)。互動的 session 沒有這個上限，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/headless#background-tasks-at-exit)，沒有實測
- auto mode 會給 subagent 一個 `SubagentHandback` 工具，它只送得出一份報告，寫在 `disallowedTools` 也拿不掉，依據是 [Claude Code 的文件](https://code.claude.com/docs/en/tools-reference)。系統同時提醒 subagent 純文字送不到呼叫者手上，所以 Haiku 很容易在等待時就用掉它，真正的狀態因此送不到
- 第一回合那個 `echo` 看起來多餘，但它讓 Haiku 決定下一步之前最後讀到的是「還沒有結果，不能回報」。只在內文說明、不跑 `echo` 時，平行派十個仍有一個以上會提早回報。改寫這一段之後要在 auto mode 裡重測，一次平行派十個，因為只派兩三個常常看不出來。另外也要試三種情況：腳本馬上結束 (例如沒有登入)、跑腳本的 Bash 被拒絕、只有 `echo` 被拒絕
- Claude Code 會在背景指令的輸出檔最後加一行 `[exited with code 0]`，內文要說明它不是腳本的輸出，否則 Haiku 會抄進回報或多寫一段解釋
- `omitClaudeMd: true` 讓它不讀你的 `CLAUDE.md`，因為它只照抄狀態與路徑，不需要那些規則

**開 owner 靠的 Claude Code 行為**：`open-owner.sh`、`main-session.md` 與 `owners.md` 依賴下面這幾項，都在 2.1.358 上看過。Claude Code 改版後跑 `bash tests/problem-router/problem-router/open-owner-real/run.sh`，它在 Docker 裡用真的 tmux、zsh 與最新的 Claude Code 接假的 API 跑過前八項，第一次會下載 Claude Code：

- `--session-id` 可以跟 `--name` 一起用，腳本自己指定 id，再用它認出 owner
- 送出第一則訊息時，transcript 就有一列 `type` 是 `user`，更前面有一列 `agent-name` 寫著定案的名字。回答是 `assistant` 列，而沒登入這類失敗的回答也是，只是多帶著 `isApiErrorMessage`。這幾樣官方文件都沒寫，所以改版時最先看它們，以及下面兩項
- 清單比 transcript 早變。使用者的 `UserPromptSubmit` 或 `SessionStart` hook 還在跑時清單就是 `busy`，transcript 檔要等 hook 跑完才建立，第一則訊息再晚約 0.1 秒寫進去，而回答比清單變回 `idle` 晚約 0.1 秒。hook 擋下第一則訊息時，清單變回 `idle`，檔在而裡面一直沒有那則訊息。所以開始了沒有以 transcript 為準，還沒寫到的就再看一次，而清單讀不出來時當成不知道，不當成正在做事
- 使用者可以關掉 transcript (`CLAUDE_CODE_SKIP_PROMPT_HISTORY`)，這時才只看清單，而且第一次看到 `busy` 之後要再讀到一次清單才回報成功，因為第一次的名字還不算。分辨的方法是看總機自己有沒有 transcript，因為它跟 owner 用同一個設定目錄，而它呼叫腳本時自己的檔一定已經在了，`/clear`、`--resume` 與 `--fork-session` 之後也是。只有 owner 那一邊關掉時 (例如它的資料夾另外設定)，每開一個都要等到上限才回報成功
- `claude agents --json` 列出別的 window 裡的互動 session，開始做事時 `status` 是 `busy`，欄位見[官方文件](https://code.claude.com/docs/en/agent-view#list-sessions-as-json)。程序已經不在的背景 session 也會列出來，而且沒有 `pid` 與 `status`。同一頁開頭說互動 session 不會出現，講的是 agent view 的畫面，不是這個指令
- 同名的 session 已經存在時，後開的自己換一個名字。通常在送出第一則訊息之前就換好，而機器忙時會晚到之後，所以另一個活著的 session 還持有那個名字時，腳本等它換好才印名字，等到上限仍沒換就印原名。它只換一次，所以清單或 transcript 出現過別的名字，就是換好的。例外是清單剛列出它的那一瞬間，名字是 Claude Code 暫時取的。它幾乎都在清單變成 `busy` 之前換成要求的名字，偶爾會晚一點 (量到的不到一毫秒)，所以清單上的名字從腳本看到 owner 開始的下一次查看才算，只有讀清單之前第一則訊息已經在 transcript 裡時，當次就算
- `claude -- "<文字>"` 原樣送出第一則訊息，`/` 開頭的當成指令執行
- session 裡跑的指令讀得到 `CLAUDE_CODE_SESSION_ID`，而它就是 `claude agents --json` 裡那一筆的 `sessionId`，`--resume` 之後也不變。這個指令只列同一個 `CLAUDE_CONFIG_DIR` 的 session。腳本靠這幾項認出 tmux session 記著的總機是不是自己、還在不在
- 兩個 session 的權限模式一個跳過詢問、另一個沒有時，訊息被扣住，其他組合直接送達，規則見[官方文件](https://code.claude.com/docs/en/cross-session-messaging)。目前的權限模式只有 transcript 裡最後一則 `permissionMode` 看得到，讀不到時腳本會在 stderr 說明，並照你預設的模式開
- `owners.md` 那張表引用了訊息送不到時看到的三種原文 (`held by the receiving session`、`Failed to send`、`No agent named … is reachable`)，這三句測試不會檢查，改版後要自己看

**shell 的行為**：`open-owner.sh` 要等 shell 讀得到指令才打字，不然打進去的字會被啟動檔裡正在等回答的東西吃掉。它先看終端機的設定，zsh 的行編輯器會打開 `inlcr`，bash 的會關掉 `icrnl`，而啟動檔裡用 `read` 問問題時兩者都不會變。啟動檔跑的程式卻可能把終端機設成一樣的樣子，例如切成 raw 模式或用 `read -e` 的腳本，所以在 Linux 上再從 `/proc` 看拿著終端機的是誰。互動的 shell 忽略 Ctrl+Z 的訊號而腳本不會，但是 bash 跑啟動檔時跟它叫的程式在同一個 process group，所以另外要求它不是停在等子程序或 pipe (kernel 的 `wchan`)。啟動檔用 `trap` 接住 Ctrl+Z 的訊號時，shell 改成接住而不是忽略，所以 pane 自己的 shell 兩種都算，而別的程序只算忽略，因為全螢幕的程式也會接住它。拿著終端機的 process group，第一個程序已經結束時 (例如開了 `set -m` 又用 pipe 執行會問問題的程式)，前面還有別的程序，當作沒就緒。其他 kernel 不說的項目 (macOS 沒有 `/proc`) 當作就緒。分不出來的是 shell 自己在問問題，也就是啟動檔直接用 bash 的 `read -e` 或 zsh 的 `vared`，這時指令打進那個問題裡，owner 不會開始做，腳本回報失敗並印出畫面。要支援別種 shell，就要找出它的行編輯器改了哪一項。

**50 分鐘的總上限**：一次 `review` 或外部模型的呼叫最久 50 分鐘，是為了讓等待不碰到 prompt cache 的一小時並留 10 分鐘的餘裕，session 也不會閒置到 auto compact，所以調整 `external_cli.py` 與兩支腳本的各段上限時，總和不要超過它。`agents/external-model.md` 給 Bash 的 `timeout` 也要比它長。

**驗證**：改了 `codex-review.py`、`external-model.py`、`external_cli.py`、`worktree.py`、`worktree-leftovers.sh` 或 `open-owner.sh` 之後跑 `python3 -m unittest discover -s tests`。`test_open_owner*.py` 用假的 `claude` 配上真的 tmux，跟 shell 有關的幾支 bash 與 zsh 各跑一次 (zsh 那一半在檔名以 `_zsh.py` 結尾的檔案，因為 CI 讓測試檔平行跑，兩個 shell 放同一個檔案就超過兩分鐘)，本機沒有 zsh 時只跑 bash 那一半，CI 兩種都有。改了 `open-owner.sh` 另外跑上面那支 `run.sh`。其他檔案是給 agent 讀的 markdown，沒有單元測試，改了之後怎麼驗證、跑到哪裡看[測試 skill 的行為](../testing-skills.md)。

# 變更紀錄

已經設定過的 repo 在 problem-router 更新之後要配合做的事，不論原本照哪一版設定，都見 [upgrade-problem-router 的遷移項目](plugins/problem-router/skills/upgrade-problem-router/migrations.md)。

## 2026-12-27

**problem-router 0.5.0** 把流程換成以 [pstack](https://github.com/cursor/plugins/tree/main/pstack) 與 mattpocock-skills 為主，不再寫 superpowers 的 plan。這一版改動很大，有不少以前的行為消失，見〈不再這樣做的〉。大多數人要做的是這三步：

1. **更新 plugin**：沒開自動更新的機器依序執行下面幾行。第二行會補裝新的依賴 `pstack`，而已經裝過的 `doc-formats` 不會跟著更新，所以第三行要自己跑。`tools` 不是依賴，也不會跟著更新，裝過它的才要跑第四行

   ```bash
   claude plugin marketplace update timsu92
   claude plugin update problem-router@timsu92
   claude plugin update doc-formats@timsu92
   claude plugin update tools@timsu92
   ```

   Codex 不會自動帶上依賴，先執行 `codex plugin marketplace upgrade timsu92`，再對 `problem-router`、`pstack`、`doc-formats` 各執行一次 `codex plugin add <名稱>@timsu92`，裝過 `tools` 的也對它執行一次
2. **確認工具**：`git` 要 2.36 以上，Ubuntu 22.04 內建的 2.34 不夠。想讓好幾組 ticket 各由一個獨立的 session 做，主 session 要跑在 tmux 裡，shell 是 zsh 或 bash，其他情況照樣能用，一組做完再做下一組
3. **升級每個用到的 repo**：跑一次 `/problem-router:upgrade-problem-router`。`docs/agents/workflow.md` 會覆寫 skill，不升級的 repo 會照舊的流程做。有做到一半的工作時，也先升級再叫 agent 接著做

### 新增的

- **problem-router 0.5.0**：能查到或跑得出答案的事由 agent 自己找，只有決策問你。談定的做法依賴別人的工具或平台怎麼反應時，在寫程式之前就先實測，結果寫進 spec。你一直在問名詞或前後矛盾時，它會停下來建議先把概念弄懂 (#78)
- **problem-router 0.5.0**：spec 多三節，依賴的外部行為與實測結果、怎麼證明做完、架構。切 ticket 前先定好模組、介面與每個狀態由誰負責，每一組的第一張先做出接上真的呼叫者的骨架，每張 ticket 列出會改的檔案，兩組會不會撞在一起開工前就看得出來。架構比完還有爭議、而且選錯要重做好幾張 ticket 時，agent 會自己把設計問題交給 Codex 與 Gemini 各做一版，花的是你在那兩家的用量，問題檔與模型讀過的檔案會送到 OpenAI 與 Google (#79)
- **problem-router 0.5.0**：session 被壓縮或換一個接手時，從進度檔接著做，不重做做完的部分。實作者做到一半停下 (例如用量用完或被叫停) 時先叫原本那一個接著做，叫不回來才派新的。刪 worktree 之前先檢查有沒有只存在那裡的東西 (沒 commit 的改動、submodule 裡沒 push 的 commit、`.env`)，有就留著並告訴你 (#77)
- **problem-router 0.5.0**：每張 ticket 由一位獨立 reviewer 加 Codex 看一次、一次修完，再只看修正的範圍。再審只剩小問題、修正也只有幾行時，由負責那一組的 session 看過就結束，不多跑一輪。修了三輪還有不算小的問題時先檢查是不是前提、測試或指示錯了 (#81)
- **problem-router 0.5.0**：review 找到以前就有的問題，而它會讓你遺失資料或讓專案主打的功能失效時，在當下那張 ticket 修，不再只是另開 issue (#81、#82)
- **problem-router 0.5.0**：ticket 收尾時檢查同一份 spec 底下每一張還開著的 ticket，前提被改掉的就在那一張留言，不再只看被它擋住的 (#82)
- **problem-router 0.5.0**：一組做完之後，由沒寫過它的 agent 照使用者的方式實際操作，過了才開 PR 並通知你，說完接著做別的，不停下來等 merge。因為缺帳號或硬體而操作不了時，PR 照樣開並寫明哪裡沒測到。一份 spec 有好幾組時，每一組都驗收過之後，再把它們合在一起驗收一次，找到的問題退回那一組修。repo 還沒有教 agent 怎麼操作那個介面的 verify skill 時會建一支，跟著 PR 進來。裝了 `zyx` 的機器另外跑它的 `alint` 與 `human-voice`。過夜的工作結束時，agent 會自己把進度檔、`git log`、交接留言與 findings 交給 Codex 或 Gemini 檢查一次，花的是你在那一家的用量，這些內容會送到 OpenAI 或 Google (#83)
- **problem-router 0.5.0**：一份 spec 有好幾組 ticket、主 session 又跑在 tmux 裡時，每一組由獨立的 session 在自己的 window 做，你看得到也能直接打字進去。原本的 session 一個接一個開：平常一組在做，它剩 1 張 ticket 才開下一組，同時在做事的最多 2 組。剩下的 ticket 都在等你回答的組不佔名額，空出來的給別組。它們決定不了的事先問原本的 session，那裡也決定不了才問你 (#80、#92)
- **problem-router 0.5.0**：一個 tmux session 只有一個總機。同一個 session 裡已經有總機時，後來的不開 owner，告訴你那一個的名字與一行指令，你執行後它的 window 搬到自己的 tmux session 接著做。請它開一個由你自己顧的 Claude Code (例如另外查一個 bug) 時，它開在獨立的 tmux session，給你 `tmux a -t` 的指令 (#75)
- **problem-router 0.5.0**：好幾組時，除了在等你回答的組，還有別組在做或等著開的話，原本的 session 用一般文字列出編號的選項問你，不跳選單，因為選單開著時它收不到 owner 的訊息。帶一組的 session 等 subagent 時結束這一回合等通知，不用 `sleep` 乾等，所以你打的字馬上進得去 (#75)
- **problem-router 0.5.0**：做的途中發現以前就有的問題而另開 issue 時，issue 裡寫明是實際遇到的還是用假資料看到的。PR 開好時逐張告訴你建議現在修、先留著還是關掉，你說要修才另開 PR 修，說先留著的不再問 (#75)
- **problem-router 0.5.0**：偶爾才紅的測試與 bug 當成先後順序的問題來修，重跑轉綠、調高等待上限或加 `sleep` 不算修好。review 看到沒有依據就調高上限或加 `sleep` 的改動會提出來 (#75)
- **problem-router 0.5.0**：一組 merge 之後，已經驗收過的其他組併進最新的內容而沒有任何變化時，沿用驗收結論，不重跑檢查，也不請你先別 merge (#75)
- **problem-router 0.5.0**：你開工前就知道某一項測不了而接受時，那一組可以記驗收過，驗收留言寫出是哪一題與你的原話，通知時仍會說那一項沒有實測過 (#75)
- **problem-router 0.5.0**：做到一半想推翻已經決定的事時，先告訴你影響、風險與要重做什麼，你確認了才改 spec、ticket 與程式。只有會被改到的 ticket 停下，其他照做。沒有 spec 的小變更說完影響就改 (#93)
- **problem-router 0.5.0**：說「先暫停」時不再派新的工作，在跑的做完手上那一小步就停，停好告訴你每一組做到哪裡，你說繼續才接著做。在某一組的 window 說只停那一組。好幾組時，只停某一組的話原本在做的照做，但是全部恢復之前不自己開新的組，也不叫醒原本就停著的，你回答了它的問題才例外，這段期間主 session 回覆你時會問要不要恢復。在主 session 說「繼續」是全部恢復，包括先前單獨叫停的，只想恢復一組就說「A 繼續」(#93)
- **problem-router 0.5.0**：什麼時候停下、用量怎麼花、資料會不會不見，以及會改掉你說過的事，agent 先問你並說明代價，spec 沒寫到也一樣。其他你用起來感覺得到的小事，它照建議做，不列在 PR 本文。其中你照原本的習慣會找不到或會誤會的，它決定時就告訴你，不停下來等，你不同意時直接照你說的改。切 ticket 之前，它把寫 spec 時替你補上而要先問的行為列給你看，你同意了才往下。做出來的跟 spec 對不起來而是 spec 寫偏了時，它自己改回來並留言，不問你 (#75)
- **problem-router 0.5.0**：回答、影響說明與待決問題從你用起來有什麼不同講起，你提看法時直接說同不同意 (#93)
- **problem-router 0.5.0**：第三方的 `pstack` (來自 cursor/plugins，MIT，作者 Lauren Tan) 與 `doc-formats` 成為依賴。`pstack` 釘在測過的 commit，上游更新要等每週檢查開的 PR 合併才會送到機器上 (#76、#83)
- **problem-router 0.5.0**：`setup-problem-router` 直接設定成新的樣子，多問 worktree 放在哪裡，並替 GitHub 與 GitLab 的 `issue-tracker.md` 補上開 PR 的指令。要檢查的 skill 從 skill 的文字讀出來，不另外抄一份清單。這個 repo 的版本記錄更新到 0.5.0 (#84)
- **開發**：每週檢查與 `validate.py` 認得只裝上游 repo 某個資料夾的第三方項目，只有那個資料夾有變動時才開 PR，並列出我們用到的 skill 哪些改了 (#76)
- **tools 0.2.0**：要你看得到、要你自己打字的事 (例如登入)，agent 在你現在的 tmux session 開一個新的 window。它不換掉你正在看的畫面，告訴你 window 叫什麼、在哪裡，預設留著，你叫它關時只關它自己開的。agent 不在 tmux 裡時照實說，不會自己開一個你看不到的。`problem-router` 開 owner 失敗而需要你動手時，裝了 `tools` 就替你開好那個 window。請它開一個你自己顧的 Claude Code 時，開在獨立的 tmux session，不開在你現在的 window 旁邊 (#94)
- **problem-router 0.5.0**：新的 agent `problem-router:external-model`，把一個問題檔原樣交給 Codex 或 Gemini，回答一字不差存成檔案，只回報狀態與路徑。任何 agent 都能派，超過 10 分鐘的問題也等得到。`answer` 模式只回答，`write` 模式改派的人先建好的那個 worktree，由派的人看過 diff 再 commit。沒裝、沒登入、用量用完、逾時或跑失敗都只是略過。問題檔、模型讀過的檔案與它跑的指令的輸出會送到 OpenAI 或 Google (#85、#86、#87、#98)
- **problem-router 0.5.0**：兩家的隔離不同，理由見 [ADR 0005](docs/adr/0005-sandbox-required-to-write.md)。Codex 在 sandbox 裡跑，`answer` 改不到任何檔案，`write` 只改得到那個 worktree，sandbox 起不來就回報 `blocked no-sandbox`。例外是在 container 裡派 Codex 改檔案，這時不用 sandbox 照樣跑，它改得到 container 裡的任何檔案，也連得到網路，回報裡會寫明。Gemini 沒有 sandbox，用你的環境與 `~/.gemini` 跑，你與 repo 的 hook 和 MCP server 也會載入，所以它改得到你改得到的任何檔案，也連得到網路，而 `answer` 只是不給它編輯檔案的工具並叫它不要改，不是保證 (#98)。worktree 裡多了或改了 git 會拿來執行程式的東西時回報 `unsafe git`，看過之前不要在那裡跑 git。改到被 git 忽略的檔案 (例如 `node_modules` 裡的套件) 會逐項列出，因為 `git status` 看不到，commit 裡也不會有 (#87)
- **problem-router 0.5.0**：問 Gemini 需要 `agy`。型號與思考程度預設是 GPT Astra 與 `high`、Gemini Hydrogen 與 `high`，可以在 `~/.config/problem-router/external-models.json` 改。`/etc/codex/` 給整台機器的設定裡有不能確定無害的項目時回報 `blocked machine-settings`。怎麼派、每種狀態的意思見 [external-models.md](plugins/problem-router/skills/problem-router/external-models.md) (#85、#86)
- **doc-formats 0.2.0**：新增 `reading-obsidian-markdown`，讓 agent 讀 markdown 時先看有哪些章節，再只讀需要的那幾節，以及它們上層各節自己開頭的那幾行。讀、照著做或修改任何 markdown 之前都會自動觸發，不分長短，50 行以內的檔案印完目錄就整份讀，而請求沒有提到檔名時不一定觸發。`writing-obsidian-markdown` 的 description 也改了，寫明只改一個字也要用、以及 `.obsidian/` 用一般的 `ls` 看不到，因為原本在 vault 裡只改一句話時常常沒有觸發。`reading-obsidian-markdown` 附的 `md-outline.py` 每行印一節，格式是「開始-結束: 標題」，結束是下一個同級或更高級標題的前一行，行號跟 Claude Code 的 Read 工具一致，所以可以直接拿去讀那一段。哪些行算標題照真的 Obsidian 1.16.2 量到的結果，程式碼區塊 (包含寫在清單項目與引用裡的)、frontmatter、HTML 區塊、`%%` 註解、`$$` 數學區塊、引用與清單項目裡的 `#` 都不算，底線式標題 (一行文字下面接 `===` 或 `---`) 算。刻意不同的有兩個：清單後面接著 `1.4.0 / 2026-01-31` 這種底線式標題，Obsidian 把它算進清單，腳本仍然列出來，因為很多 CHANGELOG 這樣寫版本標題，而單獨的 `\r` 在 Obsidian 算換行，腳本跟 Read 工具一樣不算。量到的 344 頁存成 `tests/doc-formats/reading-obsidian-markdown/obsidian_headings.json`，重測用同一個資料夾的 `measure_headings.mjs`。同一套標題規則在 `problem-router` 的 `check-links.py` 也有一份，測試用同一批頁面比對兩份。兩個 plugin 的測試共用的 `obsidian_harness.mjs`、`obsidian_anchors.json` 與 `obsidian_inline_code.json` 移到 `tests/`，三支量測腳本也不再清空傳入的資料夾，原本資料夾裡有別的檔案時會被刪掉。已經設定過的 repo 不用改什麼 (#89)

### 不再這樣做的

- **problem-router 0.5.0**：可以並行的 ticket 不再全部同時開工，也就是一個 session 最多同時做 3 張，同時在做事的組最多 2 個，因為一次全開時額度用得太快。要別的數字就寫在 repo 的 `docs/agents/workflow.md` (#92)
- **problem-router 0.5.0**：不再寫 plan 檔，也不再用 `superpowers:writing-plans` 與 `superpowers:subagent-driven-development`。ticket 直接照驗收條件拆成單位做，進度記在主 checkout 的 `.problem-router/`。做到一半的舊 plan 不會消失，先升級 repo，再叫 agent 接著做，它會先把 spec 的全文搬進 issue、把 plan 與 ledger 轉成進度檔，做完的 task 不重做。還沒升級就叫它接著做的話，它會先請你升級 (#77、#84)
- **problem-router 0.5.0**：`problem-router:closing-a-plan` 改名成 `problem-router:closing-a-ticket`，舊名稱叫不到了。`docs/agents/` 裡的由升級改掉，你自己寫在別處的 (例如 `~/.claude/CLAUDE.md`) 要自己改 (#82)
- **problem-router 0.5.0**：spec 不再另外寫成檔案，全文就是 tracker 上那張 issue 的本文，之後改設計也改在那裡，每次留一則留言。以前的 spec 檔留著不動。需要檔案的 repo 把理由寫進 `workflow.md`，agent 就會照做 (#79)
- **problem-router 0.5.0**：實測不再寫成 `docs/spikes/` 的文件，紀錄寫在受影響的 ticket、spec 或 ADR，以前的檔案留著不動。談需求時也不再借 `superpowers:brainstorming` 的瀏覽器畫面，要挑樣子的題目改成做幾個 demo 給你選 (#78)
- **problem-router 0.5.0**：ADR 被取代時不再留著舊的標 `superseded`，改成寫新的、刪掉舊的，舊的做法與放棄的理由寫在新的那一則，全文從 git 找。談需求時也不再當場改 `GLOSSARY.md` 與 ADR，由實作的 ticket 在自己的 branch 改，所以在 PR 裡看得到。`mattpocock-skills:wayfinder` 談定的寫在那張 map 自己的 branch，票都解完之後會多開一個 PR 要你 merge (#78)
- **problem-router 0.5.0**：一份 spec 不再固定是一條 integration branch、一個 PR，改成一組 ticket 一條、一個，會改到同一批函式的 ticket 分在同一組。branch 的命名要看得出是哪一組，升級時會問 (#77、#79)
- **problem-router 0.5.0**：PR 本文不再有〈偏離〉與 `## 沒有修的 findings`，改成 40 行以內的四節：行為的前後對照、要決定的事、證據、影響範圍。裁決與完整的 review 報告在 PR 的留言 (#83)
- **problem-router 0.5.0**：Codex 沒裝、沒登入或用量用完時直接略過，不再停下來問，也不再在 issue 留言記錄。登入過期時沒有人會提醒，想確認就看 `.problem-router/reviews/` 裡檔名有 `codex` 的檔案，第一行是不是 `ok`。原本請 Codex 比較兩種做法的步驟也拿掉，由 agent 對照 spec 自己決定 (#81)
- **problem-router 0.5.0**：自己直接呼叫 `codex-review.py` 的地方要跟著改，因為 `compare` 指令與 `--plan`、`--brief` 兩個參數拿掉了，沒裝與沒登入的狀態從 `unavailable <原因>` 改成 `skipped <原因>`，而 `--spec` 指的檔案不存在時改成呼叫錯誤 (#90)
- **problem-router 0.5.0**：實作者不再一律用 sonnet、修到第 4 輪才換更強的模型。現在先看你指定的，再看 `/pstack:setup-pstack` 寫的 `~/.claude/rules/pstack-models.md`，都沒有才先用 sonnet，而第一次修完還有大問題時就換成跟 owner (帶那一組的 session) 同一個模型。跑過 `setup-pstack` 的人會照那份設定，它的預設是 opus，用量會比 sonnet 多。想固定用某個模型時，在 repo 的 `docs/agents/workflow.md` 寫一句，例如「實作者用 sonnet」，它比那份設定優先 (#84)
- **problem-router 0.5.0**：不再請你確認測試要從哪裡切入，也不再問 ticket 怎麼切，兩件都照 spec 的架構一節。不同意時改 spec issue 的那一節，或直接告訴 agent (#79)
- **problem-router 0.5.0**：沒有 spec 的小改動不再請你貼 `/mattpocock-skills:implement`，你說要做之後 agent 就派 subagent 寫、一路做到開 PR，跟有 spec 的 ticket 一樣。很小的改動也要多一個 subagent 從頭讀起 (#75)

### 修正的

- **problem-router 0.5.0**：重跑 `setup-matt-pocock-skills` 蓋掉設定好的內容之後，跑一次 `upgrade-problem-router` 就補得回來，不論 repo 記的版本是舊的還是已經最新。它會看 `issue-tracker.md` 的〈待決問題的操作〉與〈PR 的操作〉、`triage-labels.md` 的 `spec` 與 `ticket`、`CLAUDE.md` 或 `AGENTS.md` 的 `### Workflow` 一節，tracker 是本地 markdown 時再看整份檔案與 `## Agent skills` 區塊是不是還照 problem-router 的寫法。以前只看版本，所以〈待決問題的操作〉不見的 repo 補不回來，暫停 ticket 就卡住 (#90)
- **problem-router 0.5.0**：Codex 的 sandbox 起不來時，印出的修法寫明 Ubuntu 24.04 以後要裝哪兩個套件、載入哪一份 AppArmor profile (#85)
- **tools 0.2.0**：`tools:tmux` 送 `-` 開頭的文字不再失敗。工作目錄名稱裡有 `#` 時，照新的寫法程式才會從那個資料夾開始，以前會默默從別的地方開始。等畫面上出現某段字時照字面比對，像 `[y/N]` 這種提示以前永遠等不到 (#94)
- **problem-router 0.5.0**：開工前一定讀 ticket 本文與每一則留言，並檢查前提還成不成立。以前寫 plan 前不讀，別張 ticket 留下的提醒就漏掉了。只是做法不對就照實際情況做，會改變要解決的問題才停下來問 (#72、#77)
- **problem-router 0.5.0**：沒有 manual 的 repo 不再每個 session 都被提醒缺 `docs/agents/manual.md` 而要跑 setup (#84)
- **開發**：`check_third_party.py --track` 也能用在還沒寫 `ref` 或 `sha` 的新項目 (#76)

## 2026-12-12

- **doc-formats 0.1.5**：`writing-obsidian-markdown` 補上數學式的寫法。Obsidian 用 MathJax 渲染，行內寫 `$...$`，區塊寫獨立成行的 `$$...$$`，不寫在 inline code 裡，因為讀者會看到原始碼而不是公式。數學的東西 (公式、變數、上下標、希臘字母、集合、不等式) 用 LaTeX，指令、檔名、識別字、暫存器名稱與程式裡的運算式 (`rd = rs1 | rs2`) 仍用 inline code。表格儲存格裡的公式不能寫裸的 `|` (會切開儲存格)，也不能寫 `\|` (儲存格不壞，但在數學裡是雙線 ‖)，要用 `\vert`、`\lvert x \rvert` 或 `\mid`，原本「公式裡的 `|` 也寫 `\|`」的那句因此改掉。不是數學的 `$` 一律寫 `\$`，因為單獨的金額 `$5` 是安全的，但同一段有公式時它會跟公式的 `$` 錯位配對，把中間整段吞成數學式。這些行為是在真的 Obsidian 的閱讀模式裡量到的。已經設定過的 repo 不用改什麼 (#70)

## 2026-11-25

- **problem-router 0.4.7**：`check-links.py` 略過行內 code 的方式改成跟 Obsidian 1.15.1 一致，落單的反引號不再把後面的連結當成行內 code 而漏報。原本行內 code 的比對可以跨行，所以一個沒有配對的反引號會跟後面很遠的反引號配成一對，把中間整段包含真正的連結清掉，壞連結不被報告。現在反引號只與同一個區塊裡的配對，區塊的邊界是空行、標題、清單項目、引用裡只有 `>` 的行、分隔線 (`***`、`___`、`- - -`) 與表格格子，HTML 區塊裡 Markdown 不被讀 (七種開頭與結束條件照 CommonMark，所以區塊裡的連結不算，單獨一行的註解之後回到 Markdown。引用與清單項目裡也成立，單獨一行的標籤不能打斷同一個容器裡的段落，新的清單項目結束上一個項目裡的區塊)，同一段內跨單一換行的成對反引號仍然是 code，引用與清單項目不加 `>` 或縮排的下一行 (lazy continuation) 算同一段，反斜線跳脫的反引號不算，反引號長度不一致時照 Obsidian 的收尾規則 (有等長的取第一個，沒有就取比較短的裡面最長的，更長的不會收尾)。這些行為是在真的 Obsidian 裡量到的，每一頁都讀 `metadataCache`、讀閱讀模式的連結並實際點一次，三者一致才算，107 個案例加 6 個已知缺口存成 `tests/problem-router/linting-a-manual/obsidian_inline_code.json`，測試逐項對照，重測用同一個資料夾的 `measure_inline_code.mjs`。fence 也照 Obsidian 量到的結果改 (與 CommonMark 一致)，行首三個以上的反引號後面同一行還有反引號時，那一行是行內 code，不是 fence，而以前腳本把它當成 fence 開頭，所以後面整頁的連結都不被檢查，也收不到標題與 block id。fence 的結尾要是同一種字元、至少與開頭一樣長、後面沒有文字，而以前只要行首有三個就算結尾，所以後面有文字或比開頭短的結尾行會提早結束 fence，把 fence 裡的連結當成真的連結。fence 在引用與清單項目裡、以及縮排 4 格以上或用 tab 縮排的寫法，腳本仍然與 Obsidian 不同，因為判斷 fence 的函式不認容器，也記在 `gaps`。HTML 區塊裡看起來像標題或 block id 的文字也不再被當成錨點，以前指向它們的連結不報錯，是漏報，現在照 Obsidian 報錯，而 `<div>` 或 `<pre>` 的下一行是 `---` 時 Obsidian 仍收成標題，腳本照做。同一次量測也發現行尾的 `^id` 後面還有同一個段落、引用或清單項目的下一行 (含不加 `>` 或縮排的 lazy 續行) 時，Obsidian 不收那個 id，腳本以前收，現在照 Obsidian，下一行是分隔線、`$$` 數學區塊、fence、引用或新的清單項目時照收。錨點的量測存成 `obsidian_anchors.json` 的 153 個案例，重測用同一個資料夾的 `measure_anchors.mjs`，它先把原有的案例再量一次，結果不同會印出來，Obsidian 的啟動寫在與 `measure_inline_code.mjs` 共用的 `obsidian_harness.mjs`。已經設定過的 repo 不用改什麼 (#61、#64、#67)
- **problem-router 0.4.6**：`check-links.py` 比對錨點的方式改成跟 Obsidian 1.15.1 實際點連結的結果一致，這些行為是在真的 Obsidian 裡量到的，不是照文件推的，量到的 91 個案例存成 `tests/problem-router/linting-a-manual/obsidian_anchors.json`，測試逐項對照。獨立成行的 `^id` 屬於它前面的區塊，所以標在 code block、表格、引用、清單後面的 block id 不再被報 `block id ^… not found`，而檔案第一個區塊的 `^id` 前面沒有區塊可以標，仍然不算 (#56)。fenced code block (反引號與波浪線兩種) 裡的 `# …` 與 `^id` 不再被當成錨點，判斷哪些行在 fence 裡的規則與略過 code 找連結的規則共用同一處 (#57)。block id 不分大小寫 (#58)。標題兩邊都先把標點換成空白、合併空白再不分大小寫比，所以 `#hello world` 找得到 `## Hello World`，`#Q%20What` 找得到 `## Q: What?` (#59)。一個區塊 (段落、標題、引用、表格、code block、整份清單) 只留最後寫的那個 block id，清單項目另算，id 後面有任何空白就不算 id，表格單元格結尾的 `^id` 也認 (表格省略開頭的 `|`、表格在清單項目或引用裡也一樣)，`#^word` 找不到 block id 時退回找標題 `word` (#62)。標題只照原文比，去掉 `**`、反引號與 `__` 的「渲染後文字」版本拿掉，因為連到那種文字在 Obsidian 是死的，所以原本被放行的這類連結現在會被報出來。另外認得標題層級路徑 (`#上層#下層`，規則照 Obsidian，下一段只要比前一個符合的標題深，不必真的在它底下)、setext 標題 (一行文字加 `=====` 或 `-----`)，略過 frontmatter 與檔首的 BOM，frontmatter 裡落單的 ` ``` ` 行不會再讓整頁的標題被吃掉，縮排 1 到 3 格的 `## 標題` 也認 (#63)。`linting-a-manual` 的 SKILL.md 那張形態表同步改了，只差大小寫或標點的標題連結不算失效。已經設定過的 repo 不用改什麼
- **doc-formats 0.1.4**：`writing-obsidian-markdown` 補上 code block、表格、引用、callout 與整份清單的 block id 要寫在區塊後面獨立的一行，前後各留一個空行，也說明 id 不分大小寫，以及 Obsidian 對標題大小寫與標點的寬鬆，教的寫法仍是照標題原文複製，也補上 id 後面不能有任何空白、一個區塊只留最後一個 id、清單項目與整份清單各算一個區塊 (#56、#59、#62)

## 2026-11-21

- **tools 0.1.0**：新的 plugin，第一支 skill 是 `tmux`，教 agent 開一個用 `-L` 命名、不讀使用者設定的 tmux server 來操作互動式的程式，每個指令指定 `<session>:<window>.<pane>`，文字用 `-l` 照字面送而按鍵另外送，結尾的 `;` 寫成 `\;`，用條件迴圈等訊號，最後 `kill-server` 並刪掉留下的 socket 檔。這些行為由 `tests/tools/tmux/` 用真的 tmux 檢查，CI 也裝了 tmux。manual 新增〈測試 skill 的行為〉，寫怎麼用 tmux 開一個 Claude Code session 載入分支上的 skill 來驗收 (#53)
- **problem-router 0.4.5**：`upgrade-problem-router` 的偵測表只列命中的遷移項目與拿不準算不算命中的，確定沒命中的不列，表寫在提問之前的回覆文字裡給使用者看，Step 2 附上一張範例表。確認的問題本身要寫出會改哪幾項、各改成什麼，不用「上表」代替。除了版本記錄沒有別的要改時不必列表，問題寫明只改版本記錄就好。提問用 AskUserQuestion 或結束回合等回覆都可以。實測時 agent 會在沒列表的情況下直接問「上表只有一列要改」。SKILL.md 開頭原本把遷移項目的偵測與改法叫成兩個「部分」，而其他地方的「部分」指 `###` 小節，現在 SKILL.md 與 migrations.md 一律把 `###` 小節叫遷移項目。已經設定過的 repo 不用改什麼。這個 repo 的版本記錄更新到 0.4.5 (#47)
- **problem-router 0.4.4**：tracker 是本地 markdown 時，setup 也檢查 `setup-matt-pocock-skills` 寫進 repo 的其他地方，也就是 `CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊，以及 `docs/agents/` 底下除了 `issue-tracker.md` 以外的檔案，把照 mattpocock 本地版描述 tracker 的句子 (issue 放在 `.scratch/`、一個 feature 一個資料夾、`Status:` 行) 改成 problem-router 本地版的說法。`mattpocock-skills:implement`、`triage`、`code-review` 靠那個區塊找到 tracker 檔，原本 agent 最先讀到的是錯的 `.scratch/`。判斷看意思而不比對固定的字串，所以 matt 的 setup 改版後多寫的句子也找得到。重跑 `setup-matt-pocock-skills` 會把摘要改回去，所以重跑之後要再跑一次 setup。`local-tracker.md` 開頭的覆寫句也涵蓋 skill 到 `.scratch/` 找 issue、ticket 或 spec 的情況 (例如 `mattpocock-skills:code-review` 找 spec)，並寫出 issue、PR 與 spec 檔在哪。已經設定過、tracker 是本地 markdown 的 repo 跑 `/problem-router:upgrade-problem-router`，0.4.4 的兩個遷移項目會改掉那些句子，並換掉舊的覆寫句。這個 repo 的版本記錄更新到 0.4.4 (#45)
- **problem-router 0.4.4**：PR 開了之後才修掉 `## 沒有修的 findings` 裡的某一條時，先在 PR 上留一則說明怎麼修的 comment，再把 body 裡那一條加上刪除線並連到那則 comment，不刪掉也不改寫。開 PR 之後追加的其他內容寫在 `## 額外的項目`，不混進 Summary。已經設定過的 repo 不用改什麼 (#45)
- **problem-router 0.4.4**：`test_the_leftover_files_are_not_kept` 改成比對測試自己的暫存資料夾，平行跑時不再看到別的行程的檔案。README 的開發規則改成一個版本可以有好幾個遷移項目 (#36)
- **problem-router 0.4.3**：本地 markdown 的 tracker 改成跟 GitHub 同形。新增 `local-tracker.md`，setup 用它蓋掉 `setup-matt-pocock-skills` 寫的本地版 `issue-tracker.md`。issue 放 `docs/issues/`、PR 放 `docs/PR/`，不用 `.scratch/`，也不再一個 feature 一個資料夾。檔名是 `<四位數編號>-<標題>.md`，issue 與 PR 共用一套編號，標題只在檔名。狀態都是欄位：Labels、State (issue 是 open/closed，PR 是 open/merged/closed)、Assignee、Blocked by、Parent，PR 另有 Branch、Base 與非必填的 Reviewer。欄位預設寫在檔頭的幾行字，Obsidian 改用 frontmatter 與 wikilink，setup 時問用哪一種。tracker 檔一律直接 commit 在長期主線上，開新號前後各 pull 一次確認沒撞號，撞號時依加入檔案的 commit 的 author date 自動改號，先建的保留。本地 tracker 的 PR 不開在 GitHub 或 GitLab 上，finishing 選「Keep the branch as-is」再建 PR 檔。commit 訊息寫檔案路徑，不寫 `#N`。`pending-questions.md` 的本地版改成新的位置，並多一種 Obsidian 的錨點寫法。setup Step 3 在本地 tracker 不建標籤，並補上 GitLab 改標籤名稱的 `glab label edit`。spec 層 PR 的 Summary 在 GitLab 寫成 `#N+` 才會展開標題。已經設定過、tracker 是本地 markdown 的 repo 跑 `/problem-router:upgrade-problem-router`，0.4.3 的遷移項目會換掉 `issue-tracker.md`，並問要不要把 `.scratch/` 的 issue 搬過去。這個 repo 的版本記錄更新到 0.4.3 (#43)
- **problem-router 0.4.2**：`pending-questions.md` 的 GitLab 版跟 GitHub 版一樣明確指定 project，`glab issue` 帶 `-R <project 網址>`，`glab api` 帶 `--hostname <host>` 並用 `--placeholder project=<path>` 取代從所在目錄推的 `:id`，因為 tracker 分在好幾個 project 或在 submodule 外面執行時會寫到別的 project，而 `glab api` 在 git 目錄外面會預設打 `gitlab.com`。主機用路徑查 project 回 404 時改用數字 id。`spec-layer.md` 新增〈引用 issue〉：issue 跟 commit、PR 不在同一個 repo 時改用 tracker 的跨 repo 短寫法 (GitHub `<owner>/<repo>#N`，GitLab `<project>#N` 或 `<namespace>/<project>#N`)，跨平台或跨主機才寫完整網址，`docs/agents/workflow.md` 有自己的寫法時照它。已經設定過、tracker 是 GitLab 的 repo 跑 `/problem-router:upgrade-problem-router`，0.4.2 的遷移項目會替〈待決問題的操作〉的指令補上這些旗標。這個 repo 的版本記錄更新到 0.4.2 (#41)

## 2026-11-20

- **problem-router 0.4.1**：實際在兩個 repo 跑過 `upgrade-problem-router` 之後修正的寫法。偵測表先用一般訊息輸出，連同 tracker 上的寫入，再請使用者確認整張表，而沒列在表上的改動不做。`manual.md` 的重複改成逐句對照 `page-rules.md` 與 `readability.md`，只有說得一樣的才刪，也就是比通用規則更嚴、更具體或刻意放寬的都算 repo 的規則，留著。一句裡有 repo 的值又有通用子句時，只刪子句。tracker 分在好幾個 repo 時逐一偵測與建標籤，repo 以 `issue-tracker.md` 為準而不從 git remote 推，連 triage 標籤都沒有的 repo 則跳過。`spec`、`ticket` 的 description 用 Additional labels 表格的 Meaning。`manual.md` 的 lint 只寫旗標的值，由 `linting-a-manual` 自己組指令，而值由指令算出來時寫那條指令。`pending-questions.md` 的 GitHub 版每個指令都帶 `-R <owner>/<repo>`。改完照 repo 自己的格式規則排。已經設定過的 repo 跑 `/problem-router:upgrade-problem-router`，0.4.1 的遷移項目會把 lint 指令換成旗標值、在列出標籤集合的地方補上 `spec` 與 `ticket`、把〈Workflow〉換成現在的範本、把 problem-router 的 skill 短名改成全名、在 `workflow.md` 把長期主線叫成整合分支時問要不要改名並補上分支的命名，並替〈待決問題的操作〉的 GitHub 指令補上 `-R`。已經升到 0.4.0 的 repo 還會用新的做法重查 `manual.md` 與種類標籤。這個 repo 的版本記錄更新到 0.4.1 (#39)

## 2026-11-19

- **problem-router 0.4.0**：小變更的 `mattpocock-skills:code-review` (`/mattpocock-skills:implement` 最後跑的那一次) 也讓 Codex 與 Standards、Spec 一起跑，findings 照 spec 層的做法處理，也就是分類之後一次 fix dispatch、一次 scoped re-review (那一輪修了 Codex 提的 finding 時 Codex 也加入)，需要時比較做法。Codex 讀不到 tracker，所以小變更一進 code-review (不論用不用 Codex，比較做法的 subagent 也讀它)，controller 就把 issue 的本文與 comment 原樣存成 `.superpowers/codex/issue-<n>-body.md`，每次用到之前重寫一次，讓暫停的回答也到得了 Codex，當作 `--spec` 交給 Codex。review 跑之前先把做完的改動 commit，因為 Standards、Spec 與 Codex 看的都是已 commit 的改動。沒修的東西 (裁決、誤報、沒修的其他 Minor) 留在小變更的 issue 上標題為 `## 小變更 review 的紀錄` 的 comment，PR body 在 Summary 之後多一節 `## 沒有修的 findings` 指向它，Codex 沒有 sandbox 的那一句也記在這則紀錄裡。`codex-review.py` 沒有改。已經設定過的 repo 不用改什麼 (#35)
- **problem-router 0.4.0**：`codex-review.py` 剛啟動 Codex 的那一刻收到 SIGTERM 或 SIGHUP 時也會停掉那個 Codex。原本訊號落在 Codex 已經啟動、腳本卻還沒拿到它的那一瞬間時，腳本自己結束了而 Codex 繼續跑。現在那段時間收到的訊號先記下來，等腳本拿到 Codex 之後才結束並停掉它，查重置時間的 `codex app-server` 也一樣。停掉 Codex 的途中再收到一次訊號也一樣先記下來，所以不會中斷停掉 Codex 的步驟。Codex 自己的訊號設定不受影響。已經設定過的 repo 不用改什麼 (#37)
- **problem-router 0.4.0**：`codex-review.py` 在 Codex 的用量重置離現在超過約 40 分鐘時馬上回 `skipped rate-limited`，而且一次 `review` 或 `compare` 不會超過 50 分鐘，原本最久約 115 分鐘。50 分鐘從呼叫開始算，登入檢查、sandbox 試跑、第一次跑、查重置時間、等重置與重跑都在裡面。第一次跑仍最多 30 分鐘，重跑拿到剩下的全部時間而不是 30 分鐘。撞到用量上限時，等到重置後整個 50 分鐘要還剩至少 10 分鐘才等並重跑。這是刻意收窄 #23 的做法，因為 #23 要的是 session 不為了 Codex 空等到 cache 冷掉。已經設定過的 repo 不用改什麼 (#34)
- **problem-router 0.4.0**：spec 層最後的 `mattpocock-skills:code-review` 沒修的東西 (裁決、誤報、沒修的其他 Minor) 不再只留在聊天裡，多張 ticket 時在 spec issue 留一則標題為 `## spec 層 review 的紀錄` 的 comment，PR body 在〈偏離〉之後多一節 `## 沒有修的 findings` 指向它。`codex-review.md` 的背景指令改成 `> <檔案> 2>&1`，所以腳本寫在 stderr 的診斷與不用 sandbox 的說明會落在輸出檔裡，controller 結束一份 spec 或小變更的報告時說一次「Codex 在這台機器上沒有 sandbox」，每張 ticket 的 resolution comment 與那則紀錄則留著那一句當作紀錄。紀錄貼出之前先寫在本機的草稿 `.superpowers/codex/spec-<n>-record.md`，壓縮之後靠它找回進度。腳本也改成診斷一律另起一行，不會接在 Codex 的原文後面。已經設定過的 repo 不用改什麼 (#33)
- **problem-router 0.4.0**：`codex-review.py` 在 Codex 的 sandbox 起不來時不用 sandbox 跑，不再讓那一次 review 白跑成 `skipped error`。判斷是不是 container 時也認 `/run/systemd/container`，所以 LXC 算 container，而 WSL 2 在那裡寫的 `wsl` 不算，WSL 2 照 host 的做法先試 sandbox。container 外的 `review` 與 `compare` 開跑前先用 `codex sandbox` 試一次 (最多 60 秒，`check` 不試)，結束碼不是 0 而且 stderr 有 `bwrap:` 開頭的行時，改用 `--dangerously-bypass-approvals-and-sandbox` 並在 stderr 說明原因與讓 sandbox 起得來的做法，其他結果仍是唯讀。理由見 ADR 0002 (`docs/adr/0002-bypass-codex-sandbox-that-cannot-start.md`)。一次 `review` 或 `compare` 最久仍在 115 分鐘內 (約 113.5 分鐘，#34 改成一次最久 50 分鐘)。已經設定過的 repo 不用改什麼 (#32)

## 2026-11-18

- **problem-router 0.4.0**：finding 提的是另一種做法而不是缺陷，而 spec、ADR 與 manual 判斷不了誰對時，`codex-review.py compare <說明檔>` 請 Codex 比較實作者的做法與 reviewer 的替代做法。說明檔有 `## spec`、`## 實作者的做法`、`## reviewer 的替代做法` 三節，只寫路徑與理由，答案照新增的 `compare-schema.json` 回 JSON，第一行同樣是狀態。Codex 不能跑 (`unavailable`、任何 `skipped`，或這個 session 不用 Codex) 時改派 subagent，答案寫進同一個檔案。結果只當 controller 分類時的參考，並在 ledger 記一行。已經設定過的 repo 不用改什麼 (#31)
- **problem-router 0.4.0**：Codex 也在 ticket 層的最終 review、spec 層的 `mattpocock-skills:code-review` 與修正之後的 re-review 跟 subagent reviewer 一起跑。re-review 只在那一輪修了 Codex 提的 finding 時才讓 Codex 加入，controller 先把修正者拿到的清單寫成檔，`codex-review.py review` 新增 `--findings` 與 `--brief` 把它交給 Codex。只有一張 ticket 時最終 review 與 code-review 合成一次，也就是合成的 review，四路平行，一次 fix dispatch、一次 re-review。已經設定過的 repo 不用改什麼 (#30)
- **problem-router 0.4.0**：`codex-review.py` 處理 Codex 的用量上限與逾時。review 失敗而且輸出含 `usage limit` 時向 `codex app-server` 讀重置時間，50 分鐘內就等到重置後再跑一次 (#34 改成等到重置後整個 50 分鐘還剩至少 10 分鐘才等)，重置更晚、查不到或重跑還是撞到上限就回新狀態 `skipped rate-limited`。一次 review 超過 30 分鐘、`codex login status` 超過 60 秒回新狀態 `skipped timeout`。兩種都和 `skipped error` 一樣靜默略過，一次 `review` 最久約 115 分鐘 (#34 改成一次最久 50 分鐘)，controller 在背景等它。已經設定過的 repo 不用改什麼 (#29)
- **problem-router 0.4.0**：task review 加入 Codex。新增 `codex-review.py` 檢查 Codex 有沒有裝、有沒有登入，並用 `codex exec review` 對 task 的範圍跑 review，輸出第一行是狀態。新增 `codex-review.md` 寫 controller 的規則：每個 session 開工前檢查一次，沒裝或沒登入時停下整個 session 問使用者，選了不用 Codex 就寫進 spec issue 的 comment 與 ledger 的 `Override:` 行，這個 session 不再問，下一個 session 重新檢查，只要不是跑在 Codex 裡，就補一則「Codex 恢復使用」的 comment，其他錯誤靜默略過。task review 與 task reviewer 同時開始，兩邊都回來才進 fix round 1，Codex 的 P0、P1 當 Critical，P2 當 Important，P3 當 Minor。已經設定過的 repo 不用改什麼 (#28)
- **problem-router 0.4.0**：需要人決定的事改成暫停那張 ticket，session 照樣做其他不受影響的 ticket，沒有工作可做時才停下來，一次列出所有沒回答的待決問題。新增 `pausing.md` 寫完整流程：什麼會暫停、implementer、controller、coordinator 各做什麼 (暫停與 spec 層的問題在 harness 有推播工具時發推播)、ticket 本文的〈待決問題〉節與每個問題各一則的 comment、怎麼回答，並覆寫 `superpowers:subagent-driven-development` 三處「只有四種情況會停」的原文。不暫停的裁決改記成「做法、考慮過的其他做法與不選的理由、後續要注意的事」三段，`closing-a-plan` 寫進結案 comment (#25)
- **problem-router 0.4.0**：`setup-problem-router` 在 stock 三份之後，把 GitHub、GitLab 或本地 markdown 版的〈待決問題的操作〉附進 `docs/agents/issue-tracker.md`，寫明開問題 comment 並取得連結、在 comment 後面寫答案、在本文加〈待決問題〉一行、把那一行打勾各自的指令與連結格式。已經設定過的 repo 由 `upgrade-problem-router` 的 0.4.0 遷移項目補上這一節，已經有這一節的不動 (#26)
- **problem-router 0.4.0**：review 回來的 findings 改成 controller 先確認、再歸進九類之一 (重複、誤報、確認不了、既有問題、直接修、外觀 Minor、其他 Minor、很難發生又很難修、要人決定)，一類一種固定處理，寫在新增的 `findings.md`。派 task reviewer、ticket 層最終 reviewer 與 code-review 的 Standards、Spec 時，加一段要求每條 Critical 與 Important finding 附上觸發條件、可能性與修正成本。`closing-a-plan` 的 resolution comment 多列誤報與不修建議。已經設定過的 repo 不用改什麼 (#27)

## 2026-11-17 (第十次)

- **problem-router 0.3.4**：`check-links.py` 裡缺 PyMuPDF 時改用 uv 重跑的那段程式，上方的註解補上 `doc-formats` 新增的第三份副本 `check-drawio-overlap.py`，三份註解都列出另外兩份。只改了註解，行為不變。已經設定過的 repo 不用改什麼。這個 repo 的版本記錄更新到 0.3.4 (#6)
- **doc-formats 0.1.3**：`checking-drawio-diagrams` 的 `check-drawio-overlap.py` 缺字型或 Pillow 時不再不出聲地改用每個字固定寬度的估計，因為那種估計會少算英文字串的寬度而漏報重疊。找不到 DejaVu Sans 或 Droid Sans Fallback，或字型檔讀不出來時停下來 (結束碼 3)，依發行版印出要以 root 執行的 `apt` 或 `apk` 安裝指令，字型的位置也認得 Alpine 的。缺 Pillow 或 Pillow 沒有 FreeType 時跟 `pdf-rect.py` 一樣自己用 `uv run --no-project --with 'pillow>=8.0'` 重新執行 (#6)

## 2026-11-17 (第九次)

- **problem-router 0.3.3**：`check-links.py` 用 uv 重新執行時要求 `pymupdf>=1.24.3`。原本只寫 `pymupdf`，執行它的 Python 已經裝了只有 `fitz` 這個名字的舊版時，uv 把舊版當成符合需求而不下載新版，結果還是 import 不到。已經設定過的 repo 不用改什麼。這個 repo 的版本記錄更新到 0.3.3 (#18)
- **doc-formats 0.1.2**：`writing-obsidian-markdown` 的 `pdf-rect.py` 改用 `import pymupdf`，不再用已經 deprecated 的舊名 `fitz`。這個 Python import 不到 `pymupdf` (沒裝，或只有 `fitz` 的舊版) 時，跟 `check-links.py` 一樣自己用 `uv run --no-project --with 'pymupdf>=1.24.3'` 重新執行，找不到 uv 或 uv 拿不到 PyMuPDF 時才停下來 (結束碼 3) (#18)

## 2026-11-17 (第八次)

- **problem-router 0.3.2**：`upgrade-problem-router` 拿掉 0.3.1 刪除 `#page=` 遷移部分之後留下的例子，偵測時可讀的範圍寫成 repo 裡的任何檔案，要使用者決定的例子改成「還開著的 issue 要不要補貼種類標籤」。已經設定過的 repo 不用改什麼。這個 repo 的版本記錄更新到 0.3.2

## 2026-11-17 (第七次)

- **problem-router 0.3.1**：`linting-a-manual` 的 `check-links.py` 沒裝 PyMuPDF，或裝的版本舊到只能用 `fitz` 這個名字 import 時，自己改用 `uv run --no-project --with pymupdf` 重新執行，不再停下來問使用者，PyMuPDF 只進 uv 的快取。拿掉 `--no-pdf-pages`，不再有不檢查頁碼的情況。已經設定過的 repo 不用改什麼，原本的指令會自動帶上 PyMuPDF (#15)

## 2026-11-17 (第六次)

- **problem-router 0.3.0**：issue 貼種類標籤，`to-spec` 開的貼 `spec`，`to-tickets` 與小變更開的貼 `ticket`，spec 只有一張 ticket 時兩個都貼，wayfinder 的 issue 都不貼，在 tracker 上分辨得出 spec 與 ticket。`setup-problem-router` 會建這兩個標籤，已經設定過的 repo 由 `upgrade-problem-router` 補上。這個 repo 的 `plan` 標籤改名為 `ticket` (#11)

## 2026-11-17 (第五次)

- **problem-router 0.2.0**：寫 manual 時就照 `linting-a-manual` 的單頁規則寫。寫一頁時就守得住的檢查抽成 `linting-a-manual/page-rules.md`，ticket 層與釐清層寫 manual 時照它與 `readability.md` 寫，寫完跑 `check-links.py`，lint 時也用同一份當判準 (#10)
- **problem-router 0.2.0**：新增 `upgrade-problem-router`，在 problem-router 更新之後，把照舊版設定的 `docs/agents/` 更新到新版。`setup-problem-router` 在 `docs/agents/workflow.md` 記下設定時的版本，`problem-router` 發現版本比現在舊時提醒升級 (#10)

## 2026-11-17 (第四次)

- **problem-router 0.1.3**：`linting-a-manual` 的 `check-links.py` 沒裝 PyMuPDF 時不再不出聲地跳過 `#page=` 的範圍檢查，而是停下來 (結束碼 3) 並說明要先問使用者要不要安裝。PDF 打不開時列成一筆 finding (#9)

## 2026-11-17 (第三次)

- **problem-router 0.1.2**：`setup-problem-router` 寫 `docs/agents/manual.md` 時，提醒寫進專案文件的 lint 指令不要包含 skill 的安裝路徑

## 2026-11-17 (第二次)

- **problem-router、doc-formats 0.1.1**：拿掉 plugin 根目錄的 `plugin.json`，Claude Code 和 Codex 都讀 `.claude-plugin/plugin.json`。skill 內容沒有變
- **Codex 的 marketplace**：拿掉 `.agents/plugins/marketplace.json`，Codex 改讀 `.claude-plugin/marketplace.json`。Codex 的 plugin 清單裡不再有分類和顯示名稱
- **anatomy**：從預設分支的 commit `1482e84` 退回 v1.1.0，之後只追正式 release

## 2026-11-17

- **problem-router 0.1.0、doc-formats 0.1.0**：第一次發佈，7 個 skill 從 `~/.claude/skills/` 搬進來
- **anatomy**：第三方項目，釘在 commit `1482e84`

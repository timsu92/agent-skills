# problem-router

## 什麼時候用

開始一個功能、一次調查或修一個 bug 時，模型會自己叫它，你也可以直接叫。它是這個 plugin 的入口，其他四支 skill 多半由它指過去，見 [plugin 頁的用途](index.md#用途)。

它的觸發條件跟下面四種 skill 重疊，重疊時各自的分工是：

- **`mattpocock-skills:wayfinder`、`grill-with-docs`、`to-spec`、`to-tickets`、`implement`**：這五支只有人能觸發，所以流程走到它們時，它給你可以直接貼上的完整一行，然後等你打。自己只打 `/mattpocock-skills:grill-with-docs` 也能用，只是少了這套流程的覆寫，例如能實測的事它可能會來問你
- **`superpowers` 裡寫計畫、照計畫派工、收尾分支的 skill**：它們在要開始實作或做完時也會自己觸發，但這套流程的 ticket 由 `ticket-layer.md` 的七步從開工帶到開 PR，不另外寫計畫檔
- **`superpowers:brainstorming`**：它也說開始做新東西之前要用，但這套流程的釐清走 `clarify.md` 的六步，提問用的是 `mattpocock-skills:grill-with-docs`
- **[`linting-a-manual`](linting-a-manual.md)**：manual 長大了一截或某頁看起來過期時，它把工作轉給那支

## 會動到什麼

- tracker 上開 issue 並貼種類標籤 `spec`、`ticket`，小變更的 issue 由它自己開，spec 與 ticket 由 `mattpocock-skills:to-spec`、`mattpocock-skills:to-tickets` 開。你打這兩支時貼它給的那一行，因為那一行同時交代了哪些事不用再問你
- spec 的全文就是 spec issue 的本文，repo 裡不會多一份檔案，理由見 [ADR 0004](../../adr/0004-spec-lives-only-on-the-tracker.md)。定完架構、切完 ticket 與實作中改到設計時，它會更新本文，每次都留一則留言寫改了什麼。改到的是介面時，每一張還開著的 ticket 上也各多一則留言
- 架構有爭議時，把同一個設計問題交給 Codex 與 Gemini 各做一版，花的是你在那兩家的用量
- 做到一半要改清單外的檔案時，更新 ticket 本文的〈會改的檔案〉
- review 找到這次改動以前就有的問題時，另開一張 issue，貼 `needs-triage` 角色的標籤。會讓你遺失資料、或讓專案主打的功能失效 (包括算出錯的結果卻不報錯) 的例外，在當下那張 ticket 修，程式裡沒有類似的做法可照時先問你
- 要人決定的事寫成 tracker 上的一則 comment，並在 ticket 或 spec issue 本文的〈待決問題〉節加一行 checklist，session 照樣做別的 ticket。好幾組時 owner 先問總機，總機也決定不了的才會問到你，理由見 [ADR 0003](../../adr/0003-pause-the-ticket-and-ask-the-main-session-first.md)
- harness 有推播工具時，要問你的時候發一次推播通知
- 一份 spec 分成好幾組、而你在 tmux 裡用 Claude Code 時，在你的 tmux session 裡一組開一個 window，各跑一個獨立的 Claude Code session，用的是你的帳號額度，權限模式跟原本的 session 相同。window 是一個接一個開的，因為同時做的越多，額度用得越快：平時只有一個在做，它剩 1 張 ticket 才開下一個，同時在做的最多 2 個。剩下的 ticket 都在等你回答或等別組的不算在做，所以下一組會先開，而你回答時沒有空位的話，它等到有空位才接著做。你直接在它的 window 叫它現在做時它照做，在做的會暫時超過 2 個。window 在背景開，不會切走你的畫面，開不起來時會自己關掉，做完的則留著由你關。window 裡是 shell 加上它啟動的 `claude`，所以按 Ctrl+Z 回到 shell、`fg` 回去，而停住的期間別的 session 傳來的訊息會排隊
- 每個 session 最多同時做 3 張 ticket，只有一組時也一樣，暫停的不算
- spec 發出去之後想推翻它、ADR 或回答過的決定時，相關的組先只評估、只停會被改到的 ticket，你看過影響並確認之前，程式、文件、spec 與 ticket 都維持原樣。評估寫在 `.problem-router/reviews/`，要改的是共用的程式時另外派一個 subagent 查會弄壞什麼。要改的部分屬於已經關掉的 ticket 時開新的
- 你說「先暫停」時不再派新的工作，在跑的實作者做完手上那一小步並 commit 才停，所以不是立刻停下。沒指定哪一組就全部停，在某一組的 window 說只停那一組，空出來的名額照樣開下一組。停好之後告訴你做到哪裡，你說繼續才接著做
- 切完 ticket 之後問你一次三項授權 (merge 回 integration branch、關 ticket、開 PR)，記成 spec issue 的留言，之後每一組都不再問
- 每張做完的 ticket 上多一則交接留言，而同一份 spec 裡前提被它改掉的其他 ticket 上，也各多一則留言。review 找到的問題屬於另一張還開著的 ticket 時，留言在那一張上，這張不修
- 每一組 ticket 從長期主線開一條 integration branch，每張 ticket 再開自己的分支與 worktree，做完在本機 merge 回 integration branch。一組都做完、審過、由沒寫過它的 agent 實際操作過，才 push 並開一個 PR，裁決與完整的 review 與驗收報告放在 PR 的留言。merge 進長期主線由你按，之後還開著的 issue 與留著的 worktree 由在場的 agent 收拾，沒有 agent 在場時等下一份 spec 開工才收。worktree 裡有只存在那裡的東西 (例如沒 commit 的改動、submodule 裡沒 push 的 commit、`.env`)，或進度檔已經被你刪掉時，它會留著，要自己刪。submodule 是淺層的 (`shallow = true`)，或上游有不在任何 branch 上的 tag 時，也可能每次都留著，因為離線分不出那個 commit 是抓來的還是只有你這裡有
- 驗收時實際啟動你的程式並操作。這一組改到的操作介面 (例如命令列、網頁) 還沒有 verify skill 時，在 `.claude/skills/verify-<名稱>/` 建一支，跟那一組的 PR 一起進來，之後的驗收都用它，小變更則不建。好幾組都改到同一個介面時只由其中一組建，寫在 spec issue 的分組裡
- 一份 spec 有好幾組時，每一組驗收完都在 spec issue 留一則留言，標題寫驗收過或還沒驗收過。主要功能沒辦法實際操作時 (例如要真的帳號或硬體) 是後者，PR 照樣開，其他組也照常做，只有要用到它程式碼的組會等你說可以、自己試過，或直接 merge 那個 PR。都驗收過之後另開一條名稱以 `-acceptance` 結尾的 branch 與 worktree，把各組併在一起再驗一次，它不會 push，全部 merge 並比對過之後刪掉。那一組的 PR 已經 merge 才找到要修的，會另開一張小變更的 issue 與 PR 直接修，不等你打指令
- 一組驗收過、PR 開好時告訴你一次，harness 有推播工具時也發推播，單張 ticket 做完不說。PR 要等別的 PR 先 merge 時，會請你 merge 完說一聲，因為它看不到你在網頁上按了 merge，要你說了才會更新下一個 PR
- 過夜的工作結束時，把進度檔、`git log`、交接留言與 findings 給 Codex 或 Gemini 檢查一次，花的是你在那兩家的用量。找到而且查證成立的寫進那一組的 PR，對話紀錄不會給它們
- 在主 checkout 的根目錄建 `.problem-router/`，放進度檔、review 與驗收的報告、每個 owner 的第一則指示，以及實測與 demo 用的 prototype，裡面有一個內容是 `*` 的 `.gitignore`，所以不會出現在 `git status`。這些檔案不會自動刪，PR 都 merge 之後可以整個資料夾刪掉，還沒 merge 時刪掉的話，中斷的工作就接不回來
- 改到 manual 描述的行為時，在同一條分支改 manual
- 談需求時不改 repo 裡的檔案，談定的事先記在 `.problem-router/prototypes/<主題>/NOTES.md`，`GLOSSARY.md` 與 ADR 由實作的 ticket 在自己的分支改，所以你在 PR 裡看得到。某則 ADR 的決定被取代時，舊的檔案會刪掉，舊的做法與放棄的理由寫在新的那則，全文從 git 找
- 用 `mattpocock-skills:wayfinder` 時，每張 map 從長期主線開一條 `map/<編號>-<slug>` 分支與 worktree，manual、ADR 與 `GLOSSARY.md` 都 commit 在那裡，所有的票都解完就替它開一個 PR，由你 merge，之後的 spec 不會停下來等
- 談需求時會自己寫小腳本實測，不先問你。要花錢、會動到別人的系統或收不回來的實驗才會先問
- 每個 review 點在背景跑一次 Codex，修了它提的問題，或你在 PR 上要求的修改做完之後再跑一次，一次最久 50 分鐘，花的是你的 Codex 用量
- Codex 在 container 裡與 sandbox 起不來的 host 上不用 sandbox (Codex 限制自己能讀寫什麼的隔離機制)，以你的身分跑，沒有寫入限制，也不要求核准，理由見 [ADR 0002](../../adr/0002-bypass-codex-sandbox-that-cannot-start.md)

## 需要什麼

缺了前四項流程就走不下去，tmux 只有好幾組各開一個 window 時才需要，最後三項是選用的：

- **`pstack`、`doc-formats`、`superpowers` 與 `mattpocock-skills`**：plugin 的依賴。談需求時讀程式、翻歷史與做 prototype，以及驗收整個 PR 時，照的是 [`pstack`](../pstack/index.md) 的 skill，進度檔也用它的 `log.sh` 寫。看長文件時靠 [`doc-formats`](../doc-formats/index.md) 列出目錄。在 Codex 上要自己裝，見 [README 的安裝](../../../README.md#安裝)。點名了哪幾支 skill，見[依賴圖與升級矩陣](../dependencies.md)
- **repo 的設定**：`docs/agents/` 的 `workflow.md`、`issue-tracker.md` (含〈待決問題的操作〉一節)、`triage-labels.md`、`domain.md`，有 manual 的 repo 再加 `manual.md`，以及 tracker 上的 triage、`wayfinder:*` 與種類標籤。缺了它會請你跑 [`setup-problem-router`](setup-problem-router.md)，`workflow.md` 記的版本比 plugin 舊時會提醒你跑 [`upgrade-problem-router`](upgrade-problem-router.md)
- **Python 3**：跑 `codex-review.py` 與 `open-owner.sh`，只用標準函式庫，在 Claude Code 上也用它讀出 `pstack` 的安裝路徑
- **git 2.36 以上**：審整個 PR 之前，用 `git log --remerge-diff` 列出解過的衝突，[2.36 才有這個參數](https://github.com/git/git/blob/master/Documentation/RelNotes/2.36.0.adoc)。Ubuntu 22.04 內建的是 2.34，跑到那一步會失敗
- **tmux，加上 zsh 或 bash**：好幾組各開一個 window 時才需要。tmux 的預設 shell 是別種、或你不在 tmux 裡時，改成一組做完再做下一組
- **`tools`**：選用，不在依賴裡。開 owner 失敗而需要你動手時 (例如信任資料夾、登入)，裝了就由 [`tools:tmux`](../tools/tmux.md) 在你的 tmux 裡替你開好那個 window，沒裝就告訴你在哪個資料夾自己開。開 owner 本身不需要它
- **`zyx`**：選用，不在依賴裡。裝了就在 review 之前跑 `zyx:alint`，檢查文件時跑 `zyx:human-voice`，沒裝就略過，也不通知你
- **Codex CLI (`codex`)**：每個 review 點的第二個 reviewer。沒裝、沒登入、撞到用量上限、逾時或跑失敗時都略過那一次，只剩 subagent reviewer，流程不停，也不通知你。所以登入過期時沒有人會提醒，想確認它有沒有在用，就看 `.problem-router/reviews/` 底下每一組的資料夾裡，檔名有 `codex` 的那幾份，第一行是不是 `ok`。斷網時 Codex 不會自己結束，那一次要等滿 30 分鐘才略過，所以 review 那一步會特別久

想知道自己的 host 屬於哪一種，就跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true`，結束碼不是 0 而且印出 `bwrap:` 開頭的行，就是 sandbox 起不來。bwrap 是 Codex 用來建 sandbox 的工具，Ubuntu 24.04 以後預設不讓它建 user namespace (Linux 讓程式在自己的隔離範圍裡當管理者的功能)，所以要讓 Codex 保持唯讀，就給 bwrap 一份 AppArmor profile (Linux 限制單一程式能做什麼的設定)，或在整台機器允許 unprivileged user namespaces。host 上真的沒用 sandbox 時，一組 ticket 或一個小變更做完的報告會說一次「Codex 在這台機器上沒有 sandbox」，ticket 的交接留言裡也有這一句。container 裡不說，因為那裡本來就不期待 sandbox 能用。

## 維護注意

**上游的覆寫**：依賴的升級 PR 裡出現下面任何一種變動，都要回頭看括號裡的檔案，因為那裡的覆寫可能失效或變成多餘：

- 被點名的 skill 改名或被移除，每週檢查的 PR 會標出「新版沒有這個 skill」
- `pstack` 的 `log.sh` 改了位置、參數或欄位 (`progress-file.md`)，要看什麼見 [pstack 的維護注意](../pstack/index.md#維護注意)
- `mattpocock-skills:code-review` 改了範圍的給法、改了找 spec 的順序，或不再是 Standards 與 Spec 兩個 sub-agent (`acceptance.md`〈審整個 PR〉、`spec-layer.md`〈整份 spec 的驗收〉，以及 `findings.md`〈派 reviewer 時附上的回報欄位〉，因為欄位貼進它們的 prompt)。1.3.2 起它連還沒 commit 與沒加進 git 的檔案也看，所以 `acceptance.md` 要 worktree 先乾淨，reviewer 也不在裡面放檔案
- `mattpocock-skills:pr` 拿掉 Summary 那一節的圖與 diff 範例 (`acceptance.md`〈PR〉)
- `pstack:blast-radius` 第一步不再是讀改動，或不再分出已經證明與沒證明的前提 (`changing-decisions.md`〈要改共用的程式時，派 subagent 照 `pstack:blast-radius` 查〉)，因為那裡在沒有 diff 時用一份清單換掉第一步。它問好幾個模型的那一步改名或搬走時也看同一節，那裡寫了不做
- `pstack:blast-radius` 不再列出 Risks，或 `pstack:interrogate` 改了意圖從哪裡來、不再替每個 subagent 開 worktree (`acceptance.md`〈審整個 PR〉)
- `pstack:create-verification-skill` 改了 skill 放的位置、`features/` 的寫法或小節編號，或不再只挑一個主要的介面 (`acceptance.md`〈每個操作介面一支 verify skill，審 PR 之前先補好〉)
- `pstack:show-me-your-work` 改了〈Cross-model review of the trail〉要找的四種問題 (`acceptance.md`〈過夜的工作做到開好 PR 為止〉)，因為那四種是抄過來的
- 那五支 `mattpocock-skills` 改成模型也能觸發，或別支改成只有人能觸發 (`SKILL.md`〈Step 1：分岔〉)
- `mattpocock-skills:to-spec` 改了範本的節名、改了跟使用者確認測試位置的那一步，或不再禁止寫檔案路徑，以及 `mattpocock-skills:to-tickets` 改了問使用者切法的那一步、不再禁止寫檔案路徑，或不再禁止改 parent issue (`spec-layer.md` 裡給使用者貼上的兩行)，因為那兩行覆寫的就是這些
- `mattpocock-skills:codebase-design` 的 `DESIGN-IT-TWICE.md` 改名或搬走，或 `pstack:architect` 改了挑設計的三個標準 (`spec-layer.md` 的架構一節)。標準是抄過來的，因為原文只有一句，而叫 agent 去讀的話，它會照原文改走 `pstack` 的另一支 skill `arena`
- `mattpocock-skills:implement` 改了 commit 的時機，或最後不再跑 `mattpocock-skills:code-review` (`SKILL.md`〈小變更〉第 3 步)，因為給使用者貼上的那一行覆寫了這兩件事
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

- `progress-file.md` 的格式是跟 env_setup 的 smart compact 共同的約定，它從一個 session 最後寫的那一份算出做完幾個單位、還剩幾個，再決定什麼時候換帳號，所以總機不能寫別組的。資料夾的位置、編號的寫法、`todo`、`done`、`dropped` 三個字，以及指令裡要看得到 `log.sh` 與完整路徑，改其中一項就要兩個 repo 一起改
- `codex-review.md` 寫出 `codex-review.py review` 的 `--base`、`--spec`、`--findings` 三個參數，也靠它的介面判斷結果：結束碼不是 0 就是呼叫錯了，是 0 而第一行不是 `ok` 就是這一次不能用。等級對應 (P0、P1 是 Critical，P2 是 Important，P3 是 Minor) 要跟腳本寫給 Codex 的那一句相同
- 每一輪 review 留下的檔名寫在 `ticket-layer.md` 第 5 步，`codex-review.md` 的指令、`findings.md` 的格式與 `progress-file.md` 的接手步驟都照它找檔案
- re-review 要不要叫 Codex、從哪個 commit 看起，都從上一輪的 findings 檔讀出來，所以 `findings.md` 的格式不能少了每一條的來源與看的範圍
- `codex-review.py` 在 re-review 時要 Codex 對 findings 檔的每一條回報修好了沒有，而不修的也寫在同一份檔案，所以靠那一節標題的「re-review 不用回報」讓 Codex 跳過
- `spec-layer.md`〈開工對帳〉靠進度檔的 `worktree` 列認出哪些 worktree 是這條流程開的，那一列的寫法在 `progress-file.md`
- `spec-layer.md` 的架構一節與 `acceptance.md` 的過夜一節用檔名指到 `external-models.md`，怎麼叫 Codex 與 Gemini 只寫在那裡。`acceptance.md` 與 `spec-layer.md`〈收尾〉指到 `owners.md`，怎麼傳訊息、怎麼等別的 session 只寫在那裡。什麼時候通知哪一組、開哪一組只寫在 `main-session.md` (`acceptance.md` 指到它的〈一組做完之後〉)，而「驗收過」與「還沒驗收過」是什麼意思只寫在 `acceptance.md`
- `spec-layer.md` 規定的架構一節是 `ticket-layer.md` 第 1 步檢查前提與測試切入點的依據，它也用小標題指到〈只有主 session 改 spec issue，每次修改留一則留言〉、〈分組寫回 spec issue 的架構一節〉與〈開 integration branch〉，節名改了要一起改
- `main-session.md` 寫出 `open-owner.sh` 的三個參數、它印的 `name:` 與 `has begun`。`spec-layer.md` 的〈授權〉、`SKILL.md` 的分岔表與尺寸表、`resume-old-work.md` 指到 `main-session.md`，`spec-layer.md`〈只有主 session 改 spec issue，每次修改留一則留言〉與 `pausing.md` 指到 `owners.md`
- `main-session.md` 的第一則指示點名 `owners.md` 與它的接手那一節、`ticket-layer.md` 的七步，以及 `spec-layer.md` 的〈開 integration branch〉、〈ticket 迴圈〉與〈收尾〉，並把授權留言的內容抄給 owner，所以〈授權〉的項目增減時，看範本涵蓋得到嗎
- owner 停下來時記的 `<組名> 停著` 寫在 `owners.md`，`progress-file.md` 的〈其他的列〉與接手步驟、`pausing.md`〈回答〉靠它分辨能不能直接接著做，改其中一處時其他要一起看
- 開下一組的條件在 `main-session.md`〈平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個〉，它數的東西寫在別的地方：owner 什麼時候通知、怎麼記停著在 `owners.md`，暫停怎麼辨認在 `pausing.md`，驗收留言與收尾退回的 `step` 在 `acceptance.md`，分組在 `spec-layer.md`，指令照 `progress-file.md` 的欄位。改其中一項時，看那一節還數得出來嗎
- 停下的步驟只寫在 `pausing.md`〈使用者叫停或要改決定時，在乾淨的地方停〉，`main-session.md`、`owners.md` 與 `changing-decisions.md` 指過去
- 叫停與改決定在進度檔記的列，靠 `main-session.md`〈平時只讓一個 owner 做事，它剩 1 張 ticket 才開下一個〉那行指令撈出來，它認 decision 的結尾 (`停著`、`等空位`、`等確認`)，而 `progress-file.md` 的接手步驟靠同樣的字分辨。改這些字時，寫幾列假的進度檔跑那行指令確認撈得到。`pausing.md` 寫進 why 的叫停地點，`main-session.md` 靠它看出能不能叫它
- `changing-decisions.md` 傳給 owner 的訊息寫出它自己的〈owner 收到之後〉，`SKILL.md`〈回答使用者：講用起來的差別，直接說同不同意〉被 `pausing.md` 與 `changing-decisions.md` 指到，節名改了要一起改
- 用量的兩個上限分在兩個檔案：同時在做事的 owner 數在 `main-session.md`，一個 session 同時做的 ticket 數在 `spec-layer.md`〈一次一張還是並行〉，因為只有一組時不讀 `main-session.md`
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
- `compare-schema.json` 不允許多餘的欄位，`implementer`、`reviewer`、`recommendation`、`reason` 都必填，`recommendation` 只能是三個值之一，而腳本只檢查答案是 JSON 物件而且有這四個欄位，不檢查型別與值
- `closing-a-ticket` 與 `acceptance.md` 找的 `codex-review.py: codex ran without its sandbox` 那一行，是 `codex-review.py` 的 `SANDBOX_NOTE` 開頭

**Codex CLI 的行為**：Codex CLI 不在每週檢查裡，要自己留意它改版，而且 `tests/problem-router/problem-router/test_codex_review.py` 用假的 `codex` 跑，真的 CLI 變了測試也不會紅，所以要照 [`docs/agents/workflow.md`〈Codex CLI 改版時的重測〉](../../agents/workflow.md#Codex%20CLI%20改版時的重測) 在 Docker 裡重測。`codex-review.py` 依賴的是下面這幾項：

- `codex exec review` 用 `--base`、`--commit` 選範圍。`--base` 不能同時帶 prompt，所以 spec 與 plan 的路徑、回報欄位，以及 re-review 的 findings 與 brief 路徑都走 `-c developer_instructions=...`
- `-c project_doc_fallback_filenames=["CLAUDE.md"]` 讓 Codex 讀 `CLAUDE.md`
- 預設帶 `-c sandbox_mode="read-only"`，在 container 與 sandbox 起不來的 host 改帶 `--dangerously-bypass-approvals-and-sandbox`。sandbox 在跑的時候才起不來時，`codex exec` 仍以結束碼 0 結束，只在 stderr 留一行 `bwrap:` 開頭的訊息，所以腳本靠這一行判成 `skipped error`，`compare` 也一樣
- `review` 與 `compare` 在 container 外開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox，它不跑模型也不需要登入。腳本只在它以非 0 結束、而且 stderr 有 `bwrap:` 開頭的行時才不用 sandbox，所以這個子指令、它的結束碼或那一行一變，腳本就判不出 sandbox 起不來，退回開跑之後的 `skipped error`。這一項只在 Docker 裡測過，Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 印的是不是同一行還沒驗證
- 判斷在不在 container 時，除了 `/.dockerenv` 與 `/run/.containerenv`，也讀 `/run/systemd/container`，因為 LXC 沒有前兩個檔案，依據是 systemd 的 Container Interface 文件寫到 systemd 會把 container manager 的名字複製進這個檔案。WSL 2 上它的內容是 `wsl` (在 WSL 2 的 Ubuntu 實際看過，WSL 1 沒驗證)，而 WSL 2 是一整台 VM，所以腳本把 `wsl` 當成 host。文件沒說其他 host 上沒有這個檔案，那是腳本的假設，某個 host 上有而且內容不是 `wsl` 時，腳本會把它當成 container，那一次 Codex 不用 sandbox 跑，stderr 也沒有說明
- `-o` (`--output-last-message`) 把最後一則訊息寫進檔案，腳本把這個檔案當原文。stdout 也是同一則訊息，腳本不讀它而接到 DEVNULL，背景執行才不會因為 pipe 塞滿而卡住。進度與錯誤都在 stderr，所以用量上限的比對讀的是 stderr
- `compare` 用 `codex exec` (不是 `codex exec review`)，比較請求以位置參數給，只放說明檔的路徑不放內容，`--output-schema` 指向 `compare-schema.json` 限定答案的形狀，`-o` 同上。CLI 對 schema 的限制或 `-o` 的內容形狀一變，腳本不一定看得出來，因為它只檢查四個欄位在不在
- 在 Docker 裡重測 `compare` 時，要像腳本一樣關掉 sandbox 才測得出有內容的答案，因為 container 裡 read-only 的 sandbox 起不來時，Codex 讀不到說明檔，會以結束碼 0 回一份空的 `undecided`
- `codex login status` 的結束碼，0 是已登入，非 0 是沒登入
- `codex exec review` 或 `codex exec` 非 0 結束，而且 stderr 或 `-o` 的文字含 `usage limit`，就當撞到用量上限。真的撞到上限時的結束碼與輸出還沒驗證過，所以比對放得很寬，措辭變了就比對不到，會回 `skipped error` 而不等重置
- `codex app-server` 以標準輸入輸出講 JSON-RPC，腳本依序送 `initialize`、`initialized` 通知與 `account/rateLimits/read`，從回應 `rateLimits` 的 `primary` 與 `secondary` 取 `resetsAt` (epoch 秒) 與 `usedPercent`。參數或回應的形狀變了，腳本讀不到 `resetsAt`，就不等重置而回 `skipped rate-limited`。回應裡有帳號 ID，腳本不印它
- 環境變數 `CODEX_THREAD_ID`、`CODEX_SESSION_ID` 有值就代表跑在 Codex 裡

**Claude Code 的行為**：`open-owner.sh`、`main-session.md` 與 `owners.md` 依賴下面這幾項，都在 2.1.358 上看過。Claude Code 改版後跑 `bash tests/problem-router/problem-router/open-owner-real/run.sh`，它在 Docker 裡用真的 tmux、zsh 與最新的 Claude Code 接假的 API 跑過前五項，第一次會下載 Claude Code：

- `--session-id` 可以跟 `--name` 一起用，腳本自己指定 id，再用它認出 owner
- 送出第一則訊息時，transcript 就有一列 `type` 是 `user`，更前面有一列 `agent-name` 寫著定案的名字，而沒登入這類失敗的回答帶著 `isApiErrorMessage`。這三樣官方文件都沒寫，所以改版時最先看它們
- `claude agents --json` 列出別的 window 裡的互動 session，開始做事時 `status` 是 `busy`，欄位見[官方文件](https://code.claude.com/docs/en/agent-view#list-sessions-as-json)。程序已經不在的背景 session 也會列出來，而且沒有 `pid` 與 `status`。同一頁開頭說互動 session 不會出現，講的是 agent view 的畫面，不是這個指令。腳本把它當成第二個來源，因為使用者可以關掉 transcript
- 同名的 session 已經存在時，後開的在送出第一則訊息之前就換好名字
- `claude -- "<文字>"` 原樣送出第一則訊息，`/` 開頭的當成指令執行
- 兩個 session 的權限模式一個跳過詢問、另一個沒有時，訊息被扣住，其他組合直接送達，規則見[官方文件](https://code.claude.com/docs/en/cross-session-messaging)。目前的權限模式只有 transcript 裡最後一則 `permissionMode` 看得到，讀不到時腳本會在 stderr 說明，並照你預設的模式開
- `owners.md` 那張表引用了訊息送不到時看到的三種原文 (`held by the receiving session`、`Failed to send`、`No agent named … is reachable`)，這三句測試不會檢查，改版後要自己看

**shell 的行為**：`open-owner.sh` 從終端機的設定判斷 shell 可以輸入了沒有，zsh 的行編輯器會打開 `inlcr`，bash 的會關掉 `icrnl`，而啟動檔裡用 `read` 問問題時兩者都不會變。要支援別種 shell，就要找出它的行編輯器改了哪一項。

**50 分鐘的總上限**：一次 `review` 或 `compare` 最久 50 分鐘，是為了讓等待不碰到 prompt cache 的一小時並留 10 分鐘的餘裕，session 也不會閒置到 auto compact，所以調整 `codex-review.py` 的各段上限時，總和不要超過它。

**驗證**：改了 `codex-review.py`、`worktree-leftovers.sh` 或 `open-owner.sh` 之後跑 `python3 -m unittest discover -s tests`。`test_open_owner.py` 用假的 `claude` 配上真的 tmux，bash 與 zsh 各跑一次，本機沒有 zsh 時只跑 bash 那一半，CI 兩種都有。改了 `open-owner.sh` 另外跑上面那支 `run.sh`。其他檔案是給 agent 讀的 markdown，沒有單元測試，改了步驟就照[測試 skill 的行為](../testing-skills.md)開真的 session，把一張小 ticket 從開工跑到開 PR。

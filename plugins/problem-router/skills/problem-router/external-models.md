# 外部模型

需要 Claude 以外的模型回答一個問題，或在一個 worktree 裡改檔案時，派 `problem-router:external-model` 這個 agent。外部模型只知道問題檔寫的事，所以照下面的〈問題檔〉寫完整再派。agent 把問題檔的內容原樣交給外部模型 (給 `gemini` 時前面另外加幾條規則)、等到結束、把回答一字不差存成檔案，再回報狀態與路徑。同一時間可以派好幾個。這個 agent 只有 Claude Code 有，所以你自己跑在 Codex 裡時，當作沒有外部意見，略過。

## 派工

先照下面的〈問題檔〉把問題寫成檔案，跟回答檔一起放在不會被 commit 的地方，例如 scratchpad。回答檔每派一次就用一個還不存在的新路徑，因為腳本不蓋掉也不刪掉已經在那裡的東西，指到既有的路徑會回報 `failed`。

派 `problem-router:external-model` 時在指示裡給這幾項，路徑都寫絕對路徑：

```text
工具：<codex 或 gemini>
模式：<answer 或 write>
資料夾：<外部模型在哪個資料夾裡工作，通常是 repo 或 worktree 的根目錄>
問題檔：<路徑>
回答檔：<路徑>
```

要換型號或思考程度時再加 `型號：<名稱>`、`思考程度：<程度>`，只對這一次有效。

- **工具**：`codex` 或 `gemini`，差別在下面的〈兩個工具〉
- **模式**：`answer` 只回答，`write` 讓它改「資料夾」裡的檔案。派 `write` 之前先看下面的〈派 `write`〉。派 `answer` 時，不管發生什麼都不會變成 `write`

## 問題檔：外部模型只知道這個檔案寫的事

外部模型看不到這個對話，讀不到你的指示，通常也不知道 tracker 上寫了什麼，所以它要做的判斷需要什麼，都寫進問題檔。issue 與失敗的輸出先存成檔案，再寫出絕對路徑。照這個範本寫：

```text
要做什麼：<一件事，寫清楚背景與你已經確認過的結論>
在哪裡做：<資料夾的絕對路徑，以及要讀或要改的檔案>
怎樣算做完：<它自己檢查得出來的條件>
不要動：<不能改的檔案與行為。派 write 時至少寫：資料夾以外的任何檔案、不 push、不在 GitHub 這類外部服務寫入>
測試：<要跑的指令與在哪裡跑，或「不用跑」>
不要 commit。
回答：<語言與格式，例如用繁體中文，列出改了哪些檔案、跑了哪些測試與結果>
```

只問問題時留「要做什麼」「在哪裡做」與「回答」，其他可以省略。例外是問 `gemini` 而有不該跑的指令時 (例如測試會連到真的服務、清理腳本會刪資料)，照樣寫「不要動」。

## 兩個工具

| | `codex` | `gemini` |
|---|---|---|
| 沙箱 | 有 | 沒有，兩種模式都用你的身分執行，你讀得到、改得到的它都行 |
| 網路 | 它跑的指令沒有 | 有 |
| 能做什麼 | 讀、搜尋、跑指令 | 讀、搜尋、跑指令、上網查、用你與 repo 的 hook 和 MCP server |
| `answer` | 改不到任何檔案 | 不給它編輯檔案的工具，也叫它不要改，但是它能跑指令，所以這不是保證 |
| `write` | 只改得到「資料夾」，例外是在 container 裡而沙箱起不來時 | 改得到任何檔案，只靠問題檔告訴它哪些不能動 |
| 自己跑測試 | 能，需要網路的除外 | 能 |
| 自己會讀的專案說明 | `AGENTS.md`，沒有時讀 `CLAUDE.md` | `AGENTS.md` 與 `GEMINI.md`，另外腳本請它讀「資料夾」裡的 `CLAUDE.md`。「資料夾」是子資料夾時，根目錄的 `CLAUDE.md` 要在問題裡寫出路徑 |

`gemini` 的問題檔大約最多 177000 位元組，因為腳本會在前面加幾條規則，而 `agy` 收到超過約 190000 位元組時會默默丟掉結尾。超過時腳本不送出，回報 `failed` 並寫出這次最多幾位元組，這時把一部分內容存成檔案，在問題裡寫出路徑。

## 派 `write`：先建 worktree，回來先看 diff，commit 由你做

1. **先建一個 worktree 給它**，用 `git worktree add <新的路徑> -b <branch>`，派工的「資料夾」就是它的根目錄。主 checkout、worktree 的子資料夾、submodule，以及裡面還包著別的 checkout 或家目錄的 worktree 都不收，會回報 `failed`。裡面有還沒 commit 的改動就先 commit，之後看 diff 才分得出哪些是它改的。記下現在的 commit (`git rev-parse HEAD`)
2. **先裝好要用的套件**，因為 `codex` 沒有網路，而 `gemini` 自己裝的話可能挑你不要的裝法。repo 有 submodule 時先跑 `git submodule update --init --recursive`，因為新的 worktree 裡它們是空的
3. **問題檔照上面的〈問題檔〉寫**。回答檔放在 worktree 外面，放在裡面會回報 `failed`。它的內容是外部模型最後說它做了什麼
4. **派 `gemini`，或在 container 裡派 `codex` 時，先存下主 checkout 現在的改動**：把它的 `git status -u --ignored` 與 `git diff HEAD` 存到 worktree 與主 checkout 以外的地方，例如 scratchpad。這時外部模型改得到主 checkout，而那裡常有使用者還沒 commit 的改動，沒有這一份，事後就分不出哪些是它改的。`gemini` 的回答或 diff 讓你懷疑它動過主 checkout 時，跑 git 以前先照〈Codex 沒用沙箱時〉的步驟看 (拿這一份比)，並看主 checkout 的 `.git/hooks`
5. **跑的時候不要動那個 worktree**，也不要同時派第二個進去，因為腳本把這段時間裡的改動都算成它做的
6. **回來先看狀態，再決定能不能跑 git**：`unsafe git` 時照下面的〈`unsafe git`〉做。回報寫著 `codex ran without its sandbox` 時，不論狀態是什麼，跑任何 git 以前先照下面的〈Codex 沒用沙箱時〉做
7. **狀態是 `ok` 就先看它改了什麼，看過才跑測試**，因為跑測試就是執行它寫的程式。要看的有三份：
   - **它自己的 commit**：`git log --oneline <原本的 commit>..HEAD` 有東西就是它 commit 了 (雖然叫它不要)，這時用 `git diff <原本的 commit>` 看全部的改動
   - **git 看得到的**：`git status -u` 加 `git diff`，因為新檔案不會出現在 `git diff` 裡。裡面有 submodule 或別的 repo 時，在它們的資料夾裡也各看一次
   - **被 git 忽略的**：回報在回答檔路徑下面列出它改了 (`changed`)、刪了 (`gone`)、新增 (`new`) 的這種檔案，沒有就不列。`__pycache__` 這類快取不用理，其他的先打開看，因為 git 不會顯示它們，而跑測試時會執行到。數量太多、最後寫著還有幾個沒列，或回報裡有 `can't tell all changed files` (git 分不出哪些被忽略，所以清單不完整) 時，不用逐一看：看過 diff 就先 commit，另建一個 worktree 裝好套件，在那裡跑測試，因為被忽略的檔案不會跟著 commit 過去
8. **測試由你再跑一次**，它說過了也一樣，因為它可能只跑了一部分，或改過測試。它直接改了 `node_modules` 或 `.venv` 裡的套件來修 bug 時，那個修正不會進 commit，所以先重裝套件再跑測試
9. **沒過就再派一次**，資料夾用同一個 worktree，把失敗的輸出寫進新的問題檔，回答檔也換新的路徑。過了就由你 commit

狀態是 `ok`、沒有新的 commit、`git status` 沒有改動，回報也沒有列出被忽略的改動時讀回答檔，裡面是它認為不用改的理由，或它想先問的事。它想問的事要由你寫進問題檔再派。它第一次回答時沒有改到任何檔案，也沒說不用改的話，腳本已經自己叫它直接開始過一次。改到被 git 忽略的檔案算有改，只留下 `__pycache__`、`.pytest_cache` 這類跑測試的快取不算。叫過的那一次，回答檔裡依序是第一次與第二次的回答，中間用一行 `===== external-model.py:` 開頭的說明隔開，兩段都要讀，因為第一次的發現第二次可能沒有重講。第二次失敗而沒有改到檔案時，回答檔裡只有第一次的回答，失敗的原因附在回報裡。

`codex` 改不到 worktree 裡的 `.codex/`、`.agents/` 與 `.aws/`，要改這些就自己改或派 `gemini`。

### Codex 沒用沙箱時：跑 git 以前先看設定，主 checkout 也要看

只有在 container 裡派 `codex` 寫檔而沙箱起不來時，回報裡才有 `codex ran without its sandbox`。這時 Codex 改得到 container 裡的任何檔案，也連得到網路，而腳本只檢查了「資料夾」與 repo 的 git 資料。狀態是 `unsafe git` 時先照〈`unsafe git`〉做，那裡不准跑 git 的地方，下面的步驟也不跑。依序這樣看：

1. 在 worktree 或主 checkout 跑 git 以前，先用 `git config --list` 看有沒有指到程式的設定 (例如 `core.fsmonitor`、`core.hooksPath`、`filter`)，跑它不會執行那些程式。有的話用 Read 看過那些檔案，因為家目錄的 git 設定與主 checkout 裡的檔案，Codex 也改得到
2. 在主 checkout 跑 `git status -u --ignored` 與 `git diff HEAD`，跟派之前存的那一份比。沒被 git 追蹤的檔案只比得出多了或少了，看不出內容改過沒有。從外面掛進 container 的資料夾也看有沒有被改
3. 跟存的那一份不一樣的地方告訴使用者，不自己還原，因為同一個檔案裡可能有使用者還沒 commit 的內容

## 等第二則通知

這個 agent 自己也在等背景的指令，所以你會先收到一則說它在等待的通知，那不是結果。繼續做別的事，等帶著狀態的第二則，也就是第一行是下面其中一種狀態的那一則。一次最久 50 分鐘。

## 狀態

狀態是回報的第一行：

| 狀態 | 意思 | 你做什麼 |
|---|---|---|
| `ok` | 回答在回答檔裡，`write` 時檔案也改好了 | 讀回答檔。它是另一個模型的意見，照平常查證過才採用。`write` 從上面的第 7 步接著做 |
| `partial rate-limited`、`partial timeout`、`partial error`、`partial no-sandbox` | 只有 `write` 會有。外部模型沒做完就停了，或做完了而回答檔存不下來，而 worktree 裡已經有它改的檔案或它的 commit。停下的原因跟下面同名的 `skipped`、`blocked` 一樣 | 先照上面的第 7 步看它改了什麼，再選一種：自己接著改完、留著改動再派一次 (模型會先看已經有的改動再接著做)，或還原它改的檔案與 commit。之後還能不能派這個工具，照下面同名的那一列 |
| `unsafe git` | 只有 `write` 會有。worktree 裡多了或改了 git 會拿來執行程式的東西，例如子資料夾裡多出一個 `.git`，或 `PATH` 找得到的一支 `git`。在那裡跑任何 git 指令，都可能執行到外部模型寫的程式，`git status` 與 `git diff` 也算 | 照下面的〈`unsafe git`〉做 |
| `skipped not-installed`、`skipped not-logged-in` | 這台機器沒有裝你派的那個工具，或沒有登入 | 略過，這個 session 不再派這個工具 |
| `skipped inside-codex` | 你用的 Claude Code 是從 Codex 裡開的，而指定的工具是 `codex` | 略過，這個 session 不再派這個工具 |
| `blocked no-sandbox` | 只有 `codex` 會有。它的沙箱在這台機器起不來，而沒有沙箱就擋不住它改到不該改的檔案，所以沒有跑。例外是在 container 裡派 `write` 時不用沙箱照樣跑，因為 container 本身就是隔離 | 略過，這個 session 不再用同一種模式派 `codex`，因為兩種模式要的沙箱不一樣，一種起不來不代表另一種起不來 |
| `blocked machine-settings` | 這台機器給所有使用者的 Codex 設定 (`/etc/codex/`) 裡有不能確定無害的項目，可能讓它改到不該改的檔案或讀不到檔案，或那裡的設定檔讀不懂，所以沒有跑。附上的訊息指出是哪個檔案的哪一項 | 略過，這個 session 不再用同一種模式派 `codex`，因為 `write` 能接受的設定比 `answer` 少 |
| `skipped rate-limited` | 你派的那個工具額度用完，而且重置的時間不明或太晚。Gemini 的額度常以週計，一等就是好幾天 | 略過，附上的訊息寫的重置時間到之前不再派這個工具，沒寫就下次需要時照常派 |
| `skipped timeout` | 這一次太久沒回 | 略過，下次需要時照常派 |
| `skipped error` | 這一次跑失敗，原因在附上的訊息裡 | 略過，下次需要時照常派。訊息說型號或思考程度不能用時，把訊息轉告使用者，換成能用的之前不再派，因為每一次都會這樣失敗。訊息說 `settings.json` 讀不懂時也轉告使用者，修好之前不再用 `answer` 派 `gemini` |
| `failed` | 指示裡少給了一項 (例如把問題直接寫在指示裡而沒有問題檔)、參數或型號設定檔寫錯，例如回答檔的路徑已經有東西、問題檔太長，或派 `write` 時「資料夾」不是 worktree，或 agent 的 Bash 指令被拒絕、沒有跑完，所以沒有回答 | 參數錯就照附上的訊息改正再派一次。設定檔錯或指令被拒絕就把訊息轉告使用者，由使用者改設定或放行，這一次略過 |

**略過**是當作沒有外部意見，繼續做自己的事，不停下來問使用者。想要的話可以改派另一個工具，不是必須。`blocked` 跟 `skipped` 一樣，要轉告使用者的訊息也是寫在回覆裡就往下做，不等回答。使用者指名要問外部模型時，在回覆裡說一聲這次沒有問到與原因。派 `write` 而狀態是 `skipped` 或 `blocked` 時，「資料夾」沒有改到，所以原本要它改的就由你自己改。`gemini` 沒有沙箱，腳本也只檢查「資料夾」，它在別處做過什麼看不出來。回報裡寫著 `codex ran without its sandbox` 時一樣只確定「資料夾」沒有改到，其他地方照〈Codex 沒用沙箱時〉看過。

額度用完而且很快就重置時，腳本會自己等到重置再問一次，所以 `rate-limited` 是已經等過或不值得等的結果。

回答檔的路徑只有在 `ok` 時才會出現檔案 (執行期間有別人在那裡放東西時除外，那時狀態不是 `ok`)。所以忘了結果 (例如對話被壓縮)，或通知說它的報告沒有送到時，這個路徑只給過這一次派工的話，檔案在就是 `ok`，不在就是還在跑或沒有回答，用 SendMessage 問那個 agent。同一個路徑給過兩次時，檔案可能是另一次寫的，所以先向 agent 確認狀態。派 `write` 時，知道狀態以前不要在那個 worktree 跑 git。

### `unsafe git`：不跑 git、不刪東西，換一個 worktree 繼續

附上的訊息逐行列出路徑，前面的字說明發生了什麼。最多列 20 行，每一種至少列一行 (「資料夾」裡面的與外面的分開算)，超過時最後一行寫還有幾個沒列：

- `new`：多出一個 `.git`，或一個內容像 git 資料的資料夾
- `changed`：原本就有的 git 資料 (例如裡面的另一個 repo 或 submodule 的) 被改了
- `gone`：原本就有的 git 資料不見了
- `named in git's settings, and changed`：你的 git 設定會執行或載入這個檔案 (例如 `core.hooksPath` 指到的資料夾、`filter` 用的腳本)，而它被改了。設定裡只要出現同樣的檔名，或它所在的兩層以上的資料夾 (例如 `tools/strip`) 就算，所以有時只是剛好同名
- `on the PATH, and changed`：你的 `PATH` 有 worktree 裡的資料夾 (例如啟動了那裡的 `.venv`)，而那裡多了或改了一支 `git` 或跟系統指令同名的程式。不管在哪個資料夾，打那個名稱都會執行到它
- `can't be read any more`：這個資料夾變成打不開，所以不知道裡面有什麼

接下來這樣做：

1. 用 Read 看列出的路徑，不要在那個 worktree 跑 git，也不要刪或搬任何東西，因為裡面可能有使用者自己的檔案。列出的路徑在主 checkout 的 `.git` 裡時 (只有 container 裡派 `codex` 會發生)，主 checkout 也先不要跑 git。有 `on the PATH` 時，在任何地方都不要打列出的那幾個名稱，要用就寫系統那一支的完整路徑 (例如 `/usr/bin/git`)，而清單沒列完時不知道還有哪些名稱，所以所有指令都寫系統那一支的完整路徑。有 `on the PATH` 時也不要再派這個 agent，因為它用 `PATH` 找到的 `python3` 跑腳本
2. 在回覆裡告訴使用者是哪個 worktree、哪些路徑、裡面寫了什麼，由使用者決定要不要刪。不停下來等
3. 要繼續這件工作，就從原本的 commit 另建一個 worktree 重派或自己做。清單裡有主 checkout 的 `.git` 時不行，因為建 worktree 也是在那裡跑 git，所以這件工作留到使用者看過之後，先做別的事。其他情況下，回報寫著 `codex ran without its sandbox` 的話，建之前同樣先照〈Codex 沒用沙箱時〉看過設定。有 `named in git's settings` 時自己做，因為 git 設定是所有 worktree 共用的，重派會得到一樣的結果。想沿用它改好的檔案，就用 Read 看過再自己寫進新的 worktree

有一種情況狀態是 `ok` 而腳本看不出來：git 設定裡的程式又去載入 worktree 裡的其他檔案，例如 `filter` 是 `.venv/bin/python -m <套件>` 而外部模型改的是那個套件，或 `filter` 是 `make -C tools` 而它改的是 `tools/` 裡的檔案。另外，派 `gemini` 時腳本不看主 checkout 的 git 資料，因為本機的其他 session 會同時用它，所以它改了那裡的 hook 或設定時狀態仍是 `ok`。什麼時候要看、怎麼看，見〈派 `write`〉的第 4 步。

repo 設了 `filter`、`textconv` 或 `core.fsmonitor` 時 (`git config --list` 看得到，跑它不會執行那些程式)，先用 Read 看過它們會載入的檔案，再跑 `git status` 與 `git diff`。

## 型號設定

使用者把常用的型號與思考程度寫在 `~/.config/problem-router/external-models.json` (有設 `XDG_CONFIG_HOME` 時在那底下)，你只在使用者要求時才改它。每一項都可以省略，省略的用腳本的預設，也就是下面這一份：

```json
{
  "codex": {"model": "gpt-6.3-astra", "effort": "high"},
  "gemini": {"model": "gemini-4-hydrogen", "effort": "high"}
}
```

派工時指定的優先於這個檔案。有哪些型號、各支援哪些思考程度，Codex 用 `codex debug models` 查，Gemini 用 `agy models` 查。`agy models` 列出的名稱結尾帶著思考程度，例如 `gemini-4-hydrogen-low`，要拆成型號 `gemini-4-hydrogen` 與程度 `low` 分開寫，因為型號裡的程度跟另外給的不一樣時 `agy` 不會跑。

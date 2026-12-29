# 測試 skill 的行為

`tests/` 測的是 skill 附的腳本與它依賴的外部工具行為。skill 本身是寫給 agent 讀的文字，寫得夠不夠清楚、agent 照著做會不會做對，只能讓一個不知道這次改了什麼的 agent 實際跑一次。這頁寫怎麼跑，而且不動到你平常用的 plugin 與 session。

## 什麼時候跑

看改的是什麼，分成三種情況：

- **`upgrade-problem-router`**：每次改了都要跑，怎麼跑見 [`upgrade-problem-router` 的維護注意](problem-router/upgrade-problem-router.md#維護注意)
- **只看一支 skill 的文字**：改了步驟或判準，而光讀文字判斷不了 agent 會不會照做時，派一個新的 subagent 讀分支上的 `SKILL.md` 照做就夠了，不用開 session
- **要走完好幾步，或跟 session 本身有關**：例如把一張 ticket 從開工做到開 PR、壓縮之後接著做、會不會自己觸發，都要照下面開真的 session

## 用 sonnet 測，看到結果就停，只重測改到的那一步

真的模型每跑一次都要花時間與額度，所以不論用 subagent 還是 session，都照這三條把次數壓到最少：

- **預設用 sonnet**：使用者不一定用最強的模型，所以文字要寫到 sonnet 也做得對。做不對時先改文字，改了還是不行才換更強的模型，並在進度檔寫明是哪一步、試過哪些寫法
- **從紀錄看得出來的由腳本判斷**：例如有沒有叫用某支 skill、進度檔的格式、有沒有重做已經完成的單位、該不見的舊說法還在不在。看到結果就停掉那一次，不用等它做完。腳本看不出來的 (例如 PR 寫得清不清楚、兩段話意思一不一樣) 才交給 agent 判斷
- **改了文字只重測改到的那一步**：把 repo 擺成那一步開始之前的樣子，再開新的 session 或派新的 subagent，因為舊的已經讀過舊的文字。這樣看不到步驟之間接不接得起來，所以一份 spec 做完、驗收整份的時候，才從頭到尾跑一輪

## 驗收的流程

照下面的順序做，直到結果正確：

1. 準備一個用完就丟的 repo，照〈準備測試用的 repo〉
2. 照〈開一個測試用的 session〉開 session，只給它使用者會說的那句話，例如「把 ticket #2 做完」。不告訴它這次改了什麼，也不提示它該注意哪裡
3. 先寫腳本檢查跑出來的結果。腳本看不出來的，派另一個 agent 檢查，給它最後的 repo 狀態與 transcript，不給你的結論
4. 結果不對就改文字，再重測改到的那一步

## 準備測試用的 repo

放在暫存資料夾裡，用完整個刪掉：

- **remote** 指到同一個資料夾裡的 bare repo (`git init --bare`)，push 才不會送到外面
- **tracker** 用本地 markdown，`docs/agents/issue-tracker.md` 照 `setup-problem-router` 的 `local-tracker.md` 與 `pending-questions.md` 的 Local Markdown 那一版寫，才不會開出真的 issue 與 PR
- **`docs/agents/`** 的其他檔案與 `CLAUDE.md` 的指向也要齊，不然 agent 會停下來請你跑 setup
- **程式與測試**小到一眼看得完，結果對不對才看得出來。要測的狀況放進 repo 本身，例如 ticket 的留言說本文點名的函式已經不再使用，而那個函式還在程式裡，照本文做就會改錯地方

## 開一個測試用的 session

做法是換一個空的設定目錄，登入沿用你現有的。你的 plugin、hook 與 `~/.claude/CLAUDE.md` 都不會載入，載入的只有分支上的 plugin，而測試的 session 跟平常的 session 互相看不到。

### 三件不能做的事

- **不要在裡面打 `/logout` 或 `/login`**：登入檔只有一份，登出會把你平常的 session 也一起登出
- **不要 `export` 下面兩個變數**：寫在每一個 `claude` 指令前面，因為指令分開執行時 (例如 agent 的每一次工具呼叫) `export` 不會留到下一次，那一次就會改到你平常的 `~/.claude`
- **不要開跳過權限詢問的模式**：換的只有設定目錄，它跟平常的 session 一樣改得到這台機器上的檔案。用一般模式，只允許測試 repo 用得到的指令，其他的停下來由你看過再按

### 準備設定目錄

```bash
# 要是 true。完整的輸出有 email，不要貼到別處
CLAUDE_CONFIG_DIR=<新的空資料夾> CLAUDE_SECURESTORAGE_CONFIG_DIR=$HOME/.claude claude auth status | grep loggedIn
# problem-router 的依賴在這個 marketplace
CLAUDE_CONFIG_DIR=<新的空資料夾> CLAUDE_SECURESTORAGE_CONFIG_DIR=$HOME/.claude claude plugin marketplace add anthropics/claude-plugins-official
CLAUDE_CONFIG_DIR=<新的空資料夾> CLAUDE_SECURESTORAGE_CONFIG_DIR=$HOME/.claude claude plugin marketplace add <agent-skills 的 worktree>
CLAUDE_CONFIG_DIR=<新的空資料夾> CLAUDE_SECURESTORAGE_CONFIG_DIR=$HOME/.claude claude plugin install <plugin>@timsu92
```

只設第一個變數的話會變成沒登入。從本機資料夾加進來的 marketplace，skill 的文字直接從那個 worktree 讀，所以改完文字不用重裝，開新的 session 就會讀到。

另外寫一份只給這個 session 用的設定檔，用 `--settings` 載入：

```json
{
  "permissions": {
    "additionalDirectories": ["<測試資料夾>"],
    "allow": ["Read(/<測試資料夾>/**)", "Edit(/<測試資料夾>/**)", "Read(/<worktree>/plugins/**)", "Bash(git *)", "Bash(<測試 repo 的測試指令>)"]
  },
  "hooks": {
    "SessionStart": [{"hooks": [{"type": "command", "command": "{ cat; echo; } >> <測試資料夾>/events.jsonl"}]}],
    "Stop": [{"hooks": [{"type": "command", "command": "{ cat; echo; } >> <測試資料夾>/events.jsonl"}]}]
  }
}
```

- **權限**：路徑都是絕對路徑，前面多一個 `/`，所以寫出來是兩個斜線開頭
- **hook**：session 準備好與每個回合結束時各寫一行，不用靠畫面判斷。`SessionStart` 那一行有 transcript 的路徑

### 跑

操作 tmux 的做法 (自己的 server、指定目標、送文字與按鍵、等訊號、收尾) 照 `tools:tmux` 這支 skill，也就是 `plugins/tools/skills/tmux/SKILL.md` ([manual 頁](tools/tmux.md))，下面只寫 Claude Code 特有的地方：

1. 在測試 repo 裡啟動 `claude --model <模型> --permission-mode default --settings <設定檔>`，前面一樣寫上那兩個變數。新的設定目錄預設是 auto 模式，所以要明寫 `default`。從 Claude Code 裡面開時，tmux 用 `env -i` 只帶 `HOME`、`USER`、`PATH`、`SHELL`、`LANG`、`TERM`，兩個變數改用 `new-session -e` 給，因為外層 session 的 `CLAUDE_CODE_*` 變數 (含它的訊息通道) 會一起繼承下去
2. window 開高一點，例如 `-x 220 -y 160`，不然長的指令在權限詢問裡會被截掉，看不到全部就不該按
3. 第一次用新的設定目錄會先問配色與安全說明，都按 `Enter`。接著問信不信任這個資料夾，只有測試 repo 是你自己建的才送 `Down` 移到「Yes, I trust this folder」，讀畫面確認之後再送 `Enter`
4. 送出那句話，文字與 `Enter` 分兩次送
5. 等 `events.jsonl` 多一行 `Stop`，或畫面出現 `Do you want to`、`Enter to select`。前者是回合結束，後兩者是在等你回答。主 session 派出 subagent 之後回合也會結束，所以看到 `Stop` 時先看畫面最下面還有沒有 subagent 在跑
6. 權限詢問先讀完整個指令，只碰測試資料夾的才按 `Yes`
7. 要測壓縮時，等進度檔至少有一列 `done`、還有 `todo`，畫面又沒有權限詢問，再送 `/compact`，因為詢問開著時打的字會送進詢問裡。小 ticket 的這段時間只有幾秒，所以用迴圈等條件成立就送。壓縮期間 subagent 跳出來的詢問先不按，等 transcript 出現 `compact_boundary` 再按，不然壓縮還沒完成單位就做完了。之後只說「繼續」，看它有沒有先讀進度檔、有沒有重做已經 `done` 的單位。這時實作者通常還在跑，所以「沒有人在跑，要從 `todo` 開始做」要另外開一個 session 測，repo 先擺成做到一半的樣子
8. 跑完照 `tools:tmux` 關掉 server。要留證據時存下 `git log`、進度檔與 PR 檔。transcript 裡有帳號的 email，所以不複製原檔，只摘出每一步做了什麼、遮掉 email 與 uuid，並標上原檔的行號，檢查的人才找得回去

用的是你帳號的額度，一張小 ticket 從開工走到 review 就會派出好幾個 subagent。用量快到上限時畫面最下面會顯示用了多少。

登入是共用的，所以測試途中登入換成另一個帳號時，測試的 session 會停住，畫面寫「This session belongs to another account」，要送一則訊息選用哪個帳號才會繼續。那是在決定花哪個帳號的額度，所以由帳號的主人選，代跑的 agent 停下來回報就好。開始之前先確認剩下的用量夠跑完一輪，就不會停在半路。

## 維護注意

- **`CLAUDE_SECURESTORAGE_CONFIG_DIR` 官方文件沒有寫**：Claude Code 改版後先跑上面的 `claude auth status`，不是 `true` 就代表這個做法不能用了，不要改用重新登入解決
- **依賴 Claude Code 的地方**：畫面上的字 (`Do you want to`、`Enter to select`、`Yes, I trust this folder`)、`--permission-mode`、`--settings` 兩個旗標、設定檔的 `permissions` 寫法，以及 hook 的 `SessionStart` 與 `Stop` 事件。Claude Code 改了其中任何一項，就要回來改這頁
- **驗收方式**：照這頁實際跑一次，從準備設定目錄跑到收尾，每一步都照做得通才算改好

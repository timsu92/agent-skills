# tmux

## 什麼時候用

agent 要操作一個只能互動使用的程式時，模型會自己叫它，例如 TUI、REPL、會跳選單問問題的程式，或另開一個 Claude Code session 來測試。你要看得到或要自己打字的事，例如「開一個視窗讓我自己登入」，它也會叫，這時 window 開在你的 tmux 裡。請它開一個由你自己顧的 Claude Code (例如另外查一個 bug) 時也會叫，它開在獨立的 tmux session，不開在你現在的 window 旁邊。用它開 Claude Code session 測 skill 的完整做法，見[測試 skill 的行為](../testing-skills.md)。

## 會動到什麼

agent 自己操作的程式：

- 開一個新的 tmux server，名字每次不同，不讀 `~/.tmux.conf`，你原本的 tmux server 與 session 都不受影響
- 在 tmux 放 socket 的資料夾 (`$TMUX_TMPDIR` 底下的 `tmux-<uid>/`，沒設 `TMUX_TMPDIR` 時是 `/tmp`) 多一個以 server 命名的 socket 檔，收尾時刪掉
- 在那個 server 裡啟動要操作的程式，它本身會做的事照那個程式而定

你要看得到或要自己操作的事：

- 在 agent 所在的 tmux session 多一個 window，你正在看的畫面不換，你的 tmux 設定不改
- 在那個 window 的 shell 裡打指令，指令會做的事照它本身而定
- window 預設留著，你叫它關時只關它自己開的那個 pane

你要自己顧的 Claude Code：

- 在你的 tmux server 多一個 session，裡面的 shell 啟動 `claude`，你原本的 session 與 window 不變
- 你用它給的 `tmux a -t` 指令接上去

## 需要什麼

- **tmux**：系統要裝有 tmux
- **開在你的 tmux 裡時，agent 本身要跑在 tmux 裡**：不在的話它不會開，會請你在自己的終端機做，或改用另外的 server 並說明你看不到
- **zsh 或 bash**：只有這兩種 shell 它認得出「可以打字了」，別種 shell 時它只開 window，指令請你自己打
- **`ps`**：認「可以打字了」時要用。大部分系統都有，精簡的 container 沒有 (Debian 與 Alpine 要裝 `procps`)，這時跟別種 shell 一樣，指令請你自己打

## 維護注意

- **依賴的 tmux 行為**：skill 叫 agent 用的每一項都由 `tests/tools/tmux/` 用真的 tmux 檢查。`test_tmux.py` 管自己的 server，也就是 `-L` 的 server 互不影響、`kill-server` 之後 socket 檔還在 (由 `display-message -p '#{socket_path}'` 讀出路徑)、`-t <session>:<window>.<pane>` 只打到那個 pane、`send-keys -l` 照字面送出、參數結尾的 `;` 被吃掉而 `\;` 送得出 `;`、`Enter`、`Escape`、`C-c`、`BSpace`、`Tab` 與四個方向鍵送出的位元組，`new-session -c` 讓 pane 從指定的資料夾開始，`remain-on-exit on` 先於 `new-session` 設好時程式一結束 server、畫面與 socket 路徑都還在 (`pane_dead` 是 `1`，結束碼在 `pane_dead_status`，而 tmux 偶爾不回報結束碼)，`capture-pane` 的 `-J` 與 `-S`、`-` 開頭的文字要放在 `--` 後面，以及 `-c` 裡的 `#` 要寫兩次。SKILL.md 多叫 agent 用一個按鍵或參數時，同一個 PR 要在這裡加上對應的檢查
- **使用者 tmux 那一節的測試直接跑 SKILL.md 的指令**：`test_user_window*.py` 從〈使用者要看或要操作時〉取出程式碼區塊，在 bash 與 zsh 裡對一個扮演使用者的 server 執行。它用標題開頭找那一節、用 regex 找區塊 (見檔案裡呼叫 `block()` 的地方)，內文裡的幾個指令與數值也直接從句子裡取出來用 (呼叫 `prose()` 的地方，例如指令後面接的那一段與 attach 指令)，所以改標題、區塊或那幾句時，測試要一起改。`<名字>`、`<檔案>` 這類佔位字也是它代換的。第 3 節的送字區塊由它照那一節寫的代換改寫後執行
- **「shell 就緒了沒」跟 `open-owner.sh` 不完全一樣**：兩邊都看指令名稱加上 `stty` 的 `inlcr` (zsh) 或 `icrnl` (bash)，在 [`problem-router`](../../../plugins/problem-router/skills/problem-router/open-owner.sh) 裡是 `shell_ready`。兩邊各寫一份，因為 `tools` 與 `problem-router` 可以只裝一個，改一邊時檢查另一邊。`SKILL.md` 的 `ready` 還要求 `ps` 的 `stat` 有 `+`，也就是在前景的是 window 的 shell 自己，因為它在送出指令之後也用來等指令結束，那時在前景的可能是一支 bash 腳本或又開的一層 shell，前兩項看起來都像就緒。`open-owner.sh` 只在送出第一個指令之前用，而啟動檔沒用 `exec` 又開一層 shell 時也要照樣開，所以它不要求 `+`，改從 `/proc` 看前景的是不是互動的 shell (見 [problem-router 的維護注意](../problem-router/problem-router.md#維護注意))
- **`ready` 成立而 shell 其實還在忙的情況**：shell 自己在問問題 (bash 的 `read -e`、zsh 的 `vared`)，以及 bash 的啟動檔或 `$( )` 裡的程式把終端機切成 raw 模式，因為它們跟 shell 在同一個 process group。所以 skill 在 `ready` 成立之後都叫 agent 讀畫面，刪掉那幾句就會漏掉這些情況。改成「前景只有 shell 一個程序」分得出後兩種，但是 bash 的啟動檔寫了 `exec > >(tee <檔案>)` 的人，`ready` 會永遠不成立。`open-owner.sh` 沒有讀畫面這一步，所以它在 Linux 上另外要求 shell 不是停在等子程序或 pipe，擋掉後兩種。`SKILL.md` 不加這一項，因為 agent 本來就要讀畫面
- **獨立 session 的兩種開法**：裝了 `problem-router` 時 `SKILL.md` 叫 agent 執行它的 `open-owner.sh --own-session`，改那支腳本的參數或它印的 `attach:` 時一起改。沒裝時用 `SKILL.md` 自己的指令，`test_user_window.py` 在 `destroy-unattached` 開與關兩種設定下執行它
- **誰點名它**：`problem-router` 的 `main-session.md` 第 4 節寫了 `tools:tmux`。`tools` 不是 `problem-router` 的依賴，所以依賴表不會列它，而改名時漏改那一處，`validate.py` 會報錯
- **測試的輔助程式**：測試在 pane 裡跑 `tests/tools/tmux/record_keys.py`，它把終端機切成 raw 模式，把收到的每個位元組記下來，所以比對的是程式實際收到什麼，不是畫面上顯示什麼
- **tmux 版本**：CI 的〈Install tmux〉那一步每次都印出 `tmux -V`，要知道某次綠燈用的是哪一版，看那次 CI 的 log。tmux 出新的大版本，或測試在 CI 上變紅時，先比對這個版本
- **socket 檔的位置**：skill 不寫死 `/tmp/tmux-<uid>/`，而是在 server 還活著時讀 `#{socket_path}`，因為 `TMUX_TMPDIR` 會改變這個位置

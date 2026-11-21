# tmux

## 什麼時候用

agent 要操作一個只能互動使用的程式時，模型會自己叫它，例如 TUI、REPL、會跳選單問問題的程式，或另開一個 Claude Code session 來測試。用它開 Claude Code session 測 skill 的完整做法，見[測試 skill 的行為](../testing-skills.md)。

## 會動到什麼

- 開一個新的 tmux server，名字每次不同，不讀 `~/.tmux.conf`，你原本的 tmux server 與 session 都不受影響
- 在 tmux 放 socket 的資料夾 (`$TMUX_TMPDIR` 底下的 `tmux-<uid>/`，沒設 `TMUX_TMPDIR` 時是 `/tmp`) 多一個以 server 命名的 socket 檔，收尾時刪掉
- 在那個 server 裡啟動要操作的程式，它本身會做的事照那個程式而定

## 需要什麼

- **tmux**：系統要裝有 tmux

## 維護注意

- **依賴的 tmux 行為**：skill 叫 agent 用的每一項都由 `tests/tools/tmux/test_tmux.py` 用真的 tmux 檢查，也就是 `-L` 的 server 互不影響、`kill-server` 之後 socket 檔還在 (由 `display-message -p '#{socket_path}'` 讀出路徑)、`-t <session>:<window>.<pane>` 只打到那個 pane、`send-keys -l` 照字面送出、參數結尾的 `;` 被吃掉而 `\;` 送得出 `;`、`Enter`、`Escape`、`C-c`、`BSpace`、`Tab` 與四個方向鍵送出的位元組，`new-session -c` 讓 pane 從指定的資料夾開始，`remain-on-exit on` 先於 `new-session` 設好時程式一結束 server、畫面與 socket 路徑都還在 (`pane_dead` 是 `1`，結束碼在 `pane_dead_status`，而 tmux 偶爾不回報結束碼)，以及 `capture-pane` 的 `-J` 與 `-S`。SKILL.md 多叫 agent 用一個按鍵或參數時，同一個 PR 要在這個測試檔加上對應的檢查
- **測試的輔助程式**：測試在 pane 裡跑 `tests/tools/tmux/record_keys.py`，它把終端機切成 raw 模式，把收到的每個位元組記下來，所以比對的是程式實際收到什麼，不是畫面上顯示什麼
- **tmux 版本**：CI 的〈Install tmux〉那一步每次都印出 `tmux -V`，要知道某次綠燈用的是哪一版，看那次 CI 的 log。tmux 出新的大版本，或測試在 CI 上變紅時，先比對這個版本
- **socket 檔的位置**：skill 不寫死 `/tmp/tmux-<uid>/`，而是在 server 還活著時讀 `#{socket_path}`，因為 `TMUX_TMPDIR` 會改變這個位置

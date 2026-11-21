# 測試 skill 的行為

`tests/` 測的是 skill 附的腳本與它依賴的外部工具行為。skill 本身是寫給 agent 讀的文字，寫得夠不夠清楚、agent 照著做會不會做對，只能實際開一個 Claude Code session 讓它跑一次。這頁寫怎麼載入分支上還沒發佈的 skill 來跑，而且不動到你平常用的 plugin。

## 什麼時候跑

要不要跑看改的是哪一支 skill，分成兩種情況：

- **`upgrade-problem-router`**：每次改了都要跑，而且用 sonnet，因為它要寫到 sonnet 也能做對，見 [`upgrade-problem-router` 的維護注意](problem-router/upgrade-problem-router.md#維護注意)
- **其他 skill**：改了步驟或判準，而光讀文字判斷不了 agent 會不會照做時。用哪個模型先問使用者

## 驗收的流程

跑一次只能看到一個結果，所以驗收照下面的順序重複，直到結果正確：

1. 在要測的 repo 開一條新的 branch (或 worktree)，讓跑出來的改動之後還原得回去
2. 照下面〈開一個測試用的 session〉開 session，讓它跑那支 skill。不告訴它這次改了什麼，它看到的就只有 skill 本身
3. 派另一個 review agent 檢查跑出來的結果對不對
4. 結果不對而要改 skill 時，改完把要測的 repo 還原到第 1 步的狀態，再從第 2 步重跑

## 開一個測試用的 session

### 準備

- **分支上的 skill**：agent-skills 在一個 worktree 裡，`--plugin-dir <worktree>/plugins/<plugin>` 讓 session 載入那裡的 plugin，而不是已經安裝的版本
- **session id**：用 `python3 -c 'import uuid; print(uuid.uuid4())'` 產生一個 uuid 當 `--session-id`。之後用它找 transcript，也就是 `ls ~/.claude/projects/*/<session id>.jsonl`，不用去推目錄名，因為工作目錄的路徑裡除了 `/`，`.`、`_` 這些字元也會被換成 `-`
- **自己的 hook**：寫一份只給這個 session 用的設定檔，用 `--settings` 載入，讓它在 session 準備好與每個回合結束時各寫一行到檔案。hook 的工作目錄不一定是你以為的那個，所以檔案路徑寫絕對路徑。這樣不靠你機器上原本裝了什麼 hook 也判斷得出來，而 `--settings` 的 hook 跟你原本的 hook 會一起跑，不會取代它們

```json
{"hooks": {
  "SessionStart": [{"hooks": [{"type": "command", "command": "date +%s >> <暫存資料夾>/ready"}]}],
  "Stop": [{"hooks": [{"type": "command", "command": "date +%s >> <暫存資料夾>/stop"}]}]
}}
```

### 跑

操作 tmux 的做法 (自己的 server、指定目標、送文字與按鍵、等訊號、收尾) 照 `tools:tmux` 這支 skill，也就是 `plugins/tools/skills/tmux/SKILL.md` ([manual 頁](tools/tmux.md))，下面只寫 Claude Code 特有的地方：

1. 在要測的 repo 裡啟動，指令是 `claude --model <模型> --session-id <uuid> --plugin-dir <worktree>/plugins/<plugin> --settings <設定檔>`
2. 沒在這個資料夾用過 Claude Code 時，它會先問信不信任這個資料夾，`SessionStart` hook 要等這個問題答完才會跑。只有在要測的 repo 是你自己的時候，才送 `Down` 把游標從預設的「No, exit」移到「Yes, I trust this folder」，讀畫面確認之後再送 `Enter`
3. 等 `ready` 檔出現，輸入框就可以打字了
4. 記下 `stop` 檔現在有幾行 (第一個回合之前它還不存在，當成 0 行)，再送出 slash command，例如 `/<plugin>:<skill>`，文字與 `Enter` 分兩次送
5. 等回合結束，也就是 `stop` 檔多一行。skill 用 AskUserQuestion 問問題時，對話框開著回合就還沒結束，`Stop` hook 不會跑，所以同時看畫面上有沒有出現 `Enter to select`，有就是在等你回答
6. 讀結果。回覆的完整文字讀 transcript 裡 `role` 是 `assistant` 的 `text`，畫面只用來看它停在哪裡。畫面上 `●` 開頭的那一行可能是思考的摘要，不是回覆
7. 要回答問題時，照畫面用方向鍵與 `Enter` 選，或打字回覆，然後回到第 5 步
8. 跑完照 `tools:tmux` 關掉 server，刪掉設定檔與 `ready`、`stop` 檔

## 維護注意

- **依賴 Claude Code 的地方**：這頁的做法靠 Claude Code 畫面上的字 (`Enter to select`、`Yes, I trust this folder`、「No, exit」)、`--plugin-dir`、`--session-id`、`--settings` 這幾個旗標，以及 hook 的 `SessionStart` 與 `Stop` 事件。Claude Code 改了其中任何一項，就要回來改這頁
- **驗收方式**：照這頁實際跑一次，從開 session 跑到收尾，每一步都照做得通才算改好

# 讓 agent 呼叫 Codex review：CLI、指示檔與用量上限

日期：2026-11-18。環境：Docker `ubuntu:24.04`，Codex CLI 0.169.0 (把 host 上的 release 目錄唯讀掛進去)，`auth.json` 唯讀掛載。目的是確認 problem-router 的 review 點能不能不靠 codex plugin，直接用 CLI 呼叫 Codex review，以及要怎麼知道它撞到用量上限。

## 結論

| 問題 | 結果 | 對設計的影響 |
|---|---|---|
| codex plugin 的 `/codex:review`、`/codex:adversarial-review` 能不能由 agent 觸發 | 不能，兩支都設了 `disable-model-invocation: true` | review 點改用 CLI，plugin 只留給人手動用 |
| `codex exec review` 是不是內建功能 | 是 CLI 子命令，有 `--base`、`--commit`、`--uncommitted`，會進入內建的 review 模式 | 三種用法對應 task、branch、單一 commit |
| 內建 review 模式會不會跑測試 | 不會，系統 prompt 只要它讀 diff 找 bug，「patch 對不對」是讀程式碼推出來的 | host 上一律用 read-only sandbox |
| `--base` 能不能同時帶自訂 prompt | 不能，clap 報 `the argument '--base <BRANCH>' cannot be used with '[PROMPT]'` | 要另找管道傳指示 |
| `-c developer_instructions=...` 在 review 模式有沒有效 | 有效，要求每條 finding 結尾加一行含暗號的 `TRIAGE: ...`，Codex 照做 | spec、plan 路徑與回報欄位都從這裡傳 |
| Codex 讀不讀 `CLAUDE.md` | 預設不讀。設定 `project_doc_fallback_filenames = ["CLAUDE.md"]` 後會讀 | `-c` 每次帶上，env_setup 也寫進 `config.toml` |
| `codex exec review --json` 的最終輸出 | 不是內建 prompt 定義的 JSON，而是轉成文字的 finding 清單，例如 `- [P2] 標題 — /repo/stats.py:5-5` 接一段內文 | wrapper 不解析，把文字交給 controller |
| 撞到用量上限的訊息 | 執行檔裡至少 8 種「You've hit your usage limit」開頭的變體，時間另一段字串 `or try again at `，格式有 `%H:%M` 與 `%-d %b %Y` | 不從訊息解析時間 |
| `account/rateLimits/read` | app-server 回傳結構化資料，review 前後各讀一次結果相同 | 撞到上限後改讀 `resetsAt` |

## 內建 review 模式的 prompt

從執行檔取出的系統 prompt 開頭是 `# Review guidelines:`，重點：

- 只回報這次改動造成的 bug (第 4 條)，不依賴對作者意圖的未明說假設 (第 6 條)，刻意的改動不算 bug (第 8 條)
- 每條 finding 要寫出讓 bug 發生的情境、環境或輸入
- 優先級 P0 到 P3，附信心分數，最後給「patch is correct / incorrect」的整體結論
- 依 `AGENTS.override.md`、`AGENTS.md`，再加上設定的備用檔名，讀專案規範並引用

## CLAUDE.md 的對照組

repo 裡只有一個 `CLAUDE.md`，內容是一條暗號。要求 Codex 不執行指令、不讀檔案，只憑已載入的指示回答暗號：

| 設定 | 回答 | 執行的指令 |
|---|---|---|
| 沒有 `project_doc_fallback_filenames` | `UNKNOWN` | 無 |
| `config.toml` 寫 `project_doc_fallback_filenames = ["CLAUDE.md"]` | 答出暗號 | 無 |

review 模式下用 `-c 'project_doc_fallback_filenames=["CLAUDE.md"]'` 時，finding 引用了只寫在 `CLAUDE.md` 的規則並附上 `CLAUDE.md#L2`。這一次沒有對照組。

## `account/rateLimits/read`

用 `codex app-server` 走 JSON-RPC：先送 `initialize` 與 `initialized`，再送 `{"id":2,"method":"account/rateLimits/read"}`。回應的主要欄位：

| 欄位 | 範例 | 意思 |
|---|---|---|
| `ordinaryUsageAllowed` | `true` | 目前能不能正常使用 |
| `rateLimits.primary.usedPercent` | `8` | 這個窗口用了多少 |
| `rateLimits.primary.windowDurationMins` | `10080` | 窗口長度，這裡是 7 天 |
| `rateLimits.primary.resetsAt` | epoch 秒數 | 重置時間 |
| `rateLimits.secondary` | `null` | 第二個窗口，這個帳號沒有 |
| `rateLimits.rateLimitReachedType` | `null` | 撞到上限時應該有值，這次沒有撞到，未實測 |

回應裡也有帳號 ID 與重置額度的 ID，展示時要遮蔽。

## 還沒驗證的

- 撞到上限時 `rateLimitReachedType` 的值，以及 `codex exec` 的結束碼與錯誤輸出長什麼樣子，因為沒辦法刻意把額度用完
- Codex 執行的子程序裡有哪個環境變數能判斷「自己跑在 Codex 裡」。執行檔裡有 `CODEX_THREAD_ID`、`CODEX_SESSION_ID`、`CODEX_SANDBOX` 等候選

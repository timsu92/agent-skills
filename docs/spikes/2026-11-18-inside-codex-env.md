# 判斷「跑在 Codex 裡」的環境變數，以及 `codex login status`

日期：2026-11-18。環境：Docker `ubuntu:24.04` 加裝 `ca-certificates`，Codex CLI 0.169.0 (把 host 上的 release 目錄唯讀掛進去)，`auth.json` 唯讀掛載後複製進 container 裡的 `~/.codex`。接續 [2026-11-18 的 Codex review CLI 實測](2026-11-18-codex-review-cli.md)〈還沒驗證的〉第二項。

## 結論

| 問題 | 結果 | 對設計的影響 |
|---|---|---|
| Codex 執行的指令裡有哪些 `CODEX_` 環境變數 | `CODEX_THREAD_ID`、`CODEX_SESSION_ID`、`CODEX_TOOL_CALL_ID`、`CODEX_VERSION`、`CODEX_CI`、`CODEX_APPLY_PATCH_PRESERVE_LINE_ENDINGS` | wrapper 以 `CODEX_THREAD_ID` 或 `CODEX_SESSION_ID` 有值判斷跑在 Codex 裡 |
| Codex 外面的 shell 有沒有這些變數 | 沒有，同一個 container 裡 `env` 只看得到自己設的 `CODEX_HOME` | 不會把一般的 shell 誤判成 Codex |
| `CODEX_SANDBOX` | 用 `--dangerously-bypass-approvals-and-sandbox` 跑時不存在 | 不拿它判斷，因為 container 裡的 Codex 都關掉 sandbox |
| `codex login status` 沒登入 | 印 `Not logged in`，結束碼 1 | `check` 以結束碼判斷 `not-logged-in` |
| `codex login status` 有登入 | 印 `Logged in using ChatGPT`，結束碼 0 | 同上 |
| container 沒有 CA 憑證時 | `codex exec` 重試 5 次後印 `workspace routing discovery failed`，結束碼 1 | 這種失敗歸進 `skipped error`，不是 `unavailable` |

## 做法

讓 Codex 執行 `env | grep -i codex | sed -E "s/=.*/=<set>/" | sort`，只看變數名稱不看值，並用 `-o` 取最後一則訊息：

```bash
codex exec --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox -o last.txt "Run exactly this shell command and print its output verbatim, nothing else: env | grep -i codex | sed -E \"s/=.*/=<set>/\" | sort"
```

## 還沒驗證的

- host 上用 sandbox 跑的 Codex 會不會多出或少掉哪個變數。沒在 host 上跑，因為那會動到真的 `~/.codex`。`CODEX_THREAD_ID` 由 Codex 為每個 thread 設定，與 sandbox 無關的可能性較高

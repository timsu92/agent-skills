# Codex 的 plugin 格式實測

日期：2026-11-16。環境：Docker `ubuntu:24.04`、Codex CLI 0.165.0，只唯讀掛載 `~/.codex/auth.json`。用一個實驗用的 marketplace(`spike3`)觀察 `codex plugin add` 的結果，並用 `codex exec` 問 Codex 它的 skill 清單裡有什麼。

## 結論

| 問題 | 結論 | 對本 repo 的影響 |
|---|---|---|
| 只有根目錄 `plugin.json`(可攜格式，Codex 設定在 `extensions.com.openai`)時，Codex 讀得到嗎？ | 讀得到。沒有 `.codex-plugin/` 也能安裝，skill 列成 `alpha:vault` | 每個 plugin 只放根目錄 `plugin.json` 與 `.claude-plugin/plugin.json` 兩份 |
| plugin 能宣告依賴嗎？ | 不能。`"dependencies": ["alpha"]` 與 `["alpha@spike3"]` 都被忽略，安裝後 `alpha` 仍是 `not installed`，也沒有警告 | Codex 的 manifest 不寫依賴，README 寫明 Codex 使用者先裝 superpowers 與 mattpocock-skills |
| marketplace 能列外部 repo 嗎？ | 能裝，不能用。`{"source": "url", "url": "https://github.com/wheresryan22/anatomy.git", "sha": ...}` 安裝成功，而且確實照 SHA 取出(`git rev-parse HEAD` 等於指定的 `e948829`)。但 anatomy 的 `SKILL.md` 在 repo 根目錄、沒有 `skills/`，Codex 不把它當成 skill，兩次問 skill 清單都沒有它 | anatomy 只列在 Claude Code 的 marketplace，README 寫 Codex 使用者自行 git clone 到 Codex 的 skill 目錄 |

## 觀察到的細節

- 外部來源安裝在 `~/.codex/plugins/cache/<marketplace>/<plugin>/local/`，本地 plugin 則在 `.../<plugin>/<version>/`
- 用 `$anatomy` 指名時 Codex 仍答得出 anatomy `SKILL.md` 的內容，但那是它自己搜尋檔案讀到的，不是 skill 機制載入。所以判斷依據是 skill 清單，不是能不能回答
- 同一個帳號在全新容器裡，`superpowers@openai-curated-remote` 一開始就顯示 `installed, enabled`(帳號層級的安裝)。所以依賴測試改用同一個 marketplace 裡的 plugin，避免動到帳號狀態
- `codex plugin list` 會列出外部項目的 URL 與 SHA，例如 ``https://github.com/wheresryan22/anatomy.git, sha `e9488296…` ``

## 關鍵指令

```bash
codex plugin marketplace add /work-mkt
codex plugin add beta@spike3          # beta 宣告 dependencies: ["alpha"]
codex plugin list | grep spike3       # alpha@spike3  not installed
codex plugin add anatomy@spike3
git -C ~/.codex/plugins/cache/spike3/anatomy/local rev-parse HEAD
codex exec --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox \
  "不要讀任何檔案或執行指令。照你 session 的 skill 清單原樣，列出全部名稱含 anatomy、alpha、beta、gamma 的 skill 完整名稱"
# → beta:hello、gamma:g，沒有 anatomy
```

## 真實 plugin 的結果

`problem-router` 與 `doc-formats` 用上面的結論寫好 manifest 後，在同樣的環境裝進 Codex：

- `codex plugin add` 兩個都成功，安裝在 `~/.codex/plugins/cache/timsu92-agent-skills/<plugin>/0.1.0/`
- skill 清單有 7 個，全部帶 plugin 前綴：`doc-formats:checking-drawio-diagrams`、`doc-formats:generating-pdf-documents`、`doc-formats:writing-obsidian-markdown`、`problem-router:closing-a-plan`、`problem-router:linting-a-manual`、`problem-router:problem-router`、`problem-router:setup-problem-router`
- 問 `$problem-router:linting-a-manual` 要執行哪個連結檢查腳本，Codex 回答 `/root/.codex/plugins/cache/timsu92-agent-skills/problem-router/0.1.0/skills/linting-a-manual/check-links.py`，用 `ls` 確認存在，並說明是把 `<skill-dir>` 換成 SKILL.md 所在的目錄。所以 SKILL.md 裡不寫絕對路徑的寫法在 Codex 上可行
- `setup-problem-router` 在 Claude Code 設了 `disable-model-invocation`，Codex 的清單裡仍然看得到它

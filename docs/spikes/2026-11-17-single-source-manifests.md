# 一份設定給兩個 agent：marketplace、manifest、ref 與 sha

日期：2026-11-17。環境：Docker `ubuntu:24.04`、Claude Code 2.1.326、Codex CLI 0.165.0。目的是確認 Codex 專用的檔案能不能拿掉，讓每項資訊只記在一個地方。

## 結論

| 問題 | Claude Code | Codex | 對本 repo 的影響 |
|---|---|---|---|
| 只有 `.claude-plugin/marketplace.json`，沒有 `.agents/plugins/marketplace.json` | 原本的格式 | 讀得到，三個 plugin 都列出、都能安裝 | 刪掉 Codex 的 marketplace |
| plugin 只有 `.claude-plugin/plugin.json`，沒有根目錄的 `plugin.json` | 原本的格式 | 讀得到，版本 0.1.0，7 個 skill 都以 `<plugin>:<skill>` 載入 | 刪掉根目錄的 `plugin.json` |
| plugin 只有根目錄的 `plugin.json` | 也讀得到，版本 0.1.0 | 原本的格式 | 兩種都行，留 Claude Code 原生的那份，因為 `dependencies` 寫在裡面 |
| 第三方項目只寫 `ref: "v1.1.0"` | 裝 tag 指向的 commit | 裝 tag 指向的 commit | `ref` 代表追 release |
| `ref` 和 `sha` 同時寫，而且指向不同 commit | 只看 `sha`，沒有警告 | 只看 `sha` | 兩個欄位只能擇一，`validate.py` 檢查 |
| marketplace 項目裡的自訂欄位 | `claude plugin validate` 警告「Unknown field，載入時忽略」 | 沒測 | 不用自訂欄位記追蹤方式 |

拿掉 Codex 專用檔案後，問 Codex 的 skill 清單：`problem-router:` 4 個、`doc-formats:` 3 個，加上靠 symlink 載入的 `anatomy:anatomy`。Claude Code 的 `claude plugin validate` 全部通過，安裝測試 `install_test: OK`。

## 失去的東西

Codex marketplace 的 `interface.displayName`、`category`、`policy`，以及根目錄 `plugin.json` 的 `extensions.com.openai.interface`。Codex 沒有它們也能安裝和載入，只是 Codex 的 plugin 清單裡沒有分類和顯示名稱。

## 關鍵指令

```bash
rm .agents/plugins/marketplace.json plugins/*/plugin.json
codex plugin marketplace add /r
codex plugin add problem-router@timsu92   # Installed plugin root: .../timsu92/problem-router/0.1.0
codex exec --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox \
  "不要讀任何檔案或執行指令。照你 session 的 Available skills 清單原樣，列出名稱含 problem-router、doc-formats、anatomy 的 skill 完整名稱"
claude plugin list --json   # anatomy@timsu92 的版本是 ref 指向的 commit 前 12 碼
```

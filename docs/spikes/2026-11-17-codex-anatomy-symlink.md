# Codex 上的 anatomy：自己找得到嗎、symlink 撐得過更新嗎

日期：2026-11-17。環境：Docker `ubuntu:24.04`、Codex CLI 0.165.0，只唯讀掛載 `~/.codex/auth.json`。接續 [2026-11-16 的實測](2026-11-16-codex-plugin-format.md)，當時發現 anatomy 從 marketplace 裝得起來，但不在 skill 清單裡。

## 結論

| 問題 | 結論 | 對本 repo 的影響 |
|---|---|---|
| 用 `codex plugin add anatomy@timsu92` 裝好 plugin、但沒有建 symlink 時，Codex 會不會自己找到 anatomy？ | 不會。安裝有成功(`Installed plugin root: .../timsu92/anatomy/local`)，之後兩次給它 anatomy 擅長的任務 (互動式等角 SVG 示意圖)，完全不提 anatomy，它都回答「沒有適用的 skill」。第二次它用 `rg` 搜了 `~/.codex/skills` 和工作目錄，沒有搜 `~/.codex/plugins/cache/` | 光是安裝 plugin 沒有用，還要另外讓它出現在 skill 清單裡 |
| 在 `~/.agents/skills/` 放一個指向 plugin 快取的 symlink，Codex 會載入嗎？ | 會。`~/.agents/skills/anatomy -> ~/.codex/plugins/cache/timsu92/anatomy/local` 之後，skill 清單出現 `anatomy:anatomy` | Codex 的 marketplace 也列出 anatomy，README 加上建 symlink 的步驟 |
| marketplace 換了釘選的 commit 之後，symlink 還有效嗎？ | 有效。先裝舊 commit (`e617a8f`)，把 marketplace 改成 `1482e84` 後重新 `codex plugin add`，快取目錄仍是 `.../anatomy/local/`，內容換成新 commit，symlink 指到的 `SKILL.md` 仍然存在 | symlink 只要建一次 |

## 觀察到的細節

- Codex 不會因為 marketplace 換了 commit 就自動更新已安裝的外部 plugin。`codex plugin list` 會顯示新的 SHA，但快取內容要等重新執行 `codex plugin add` 才換
- `codex plugin marketplace add` 不接受 `file://` 或 `git://` 網址 (`expected owner/repo, a git URL, or a local marketplace path`)，所以更新測試改用本機路徑的 marketplace，直接改檔案裡的 SHA

## 關鍵指令

```bash
codex plugin add anatomy@timsu92
ln -s ~/.codex/plugins/cache/timsu92/anatomy/local ~/.agents/skills/anatomy
codex exec --skip-git-repo-check --dangerously-bypass-approvals-and-sandbox \
  "不要讀任何檔案或執行指令。照你 session 的 Available skills 清單原樣，列出名稱含 anatomy 的 skill 完整名稱與路徑；沒有就回答「沒有」。"
# → anatomy:anatomy — r0/anatomy/SKILL.md
```

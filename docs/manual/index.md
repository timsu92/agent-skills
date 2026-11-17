# agent-skills manual

## 這是什麼

給 Claude Code 和 Codex 用的個人 skill marketplace，marketplace 名稱是 `timsu92`。skill 依「會一起用」分組成 plugin，所以只要裝需要的那幾組。第三方 skill 只指向對方 repo 的某個 release 或 commit，不複製進來。

## Plugin 清單

| Plugin | 用途 | 來源 |
|---|---|---|
| `problem-router` | 把工作依規模分派到 spec、ticket、plan 各層的流程，建立在 superpowers 和 mattpocock-skills 之上 | 本 repo <!-- TODO(#5): 補 plugin 頁 --> |
| `doc-formats` | 文件格式的技巧，包含 Obsidian markdown、看不到圖時檢查 draw.io、程式產生 PDF | 本 repo <!-- TODO(#6): 補 plugin 頁 --> |
| [`anatomy`](anatomy/index.md) | 立體 SVG 示意圖 | 第三方，Codex 需要另外建 symlink |

## 安裝

見 [README 的安裝](../../README.md#安裝)。

## 依賴圖與升級矩陣

<!-- TODO(#7): 寫成 dependencies.md -->

`problem-router` 依賴 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`，沒有寫版本範圍。測試過的版本和 commit 記在根目錄的 `tested-dependencies.json`。每週檢查發現官方 marketplace 換了 commit 就開 PR，列出用到它的 skill、release notes 和 commit 清單，major 版本會特別警告。這個 PR 擋不住新版本自動更新到使用者的機器上，合併它代表確認新版本能用，`tested-dependencies.json` 也會跟著更新。

## 發佈與驗證

- 改了 `plugins/<name>/` 底下的任何東西，就要調高 `plugins/<name>/.claude-plugin/plugin.json` 的 `version`，因為 Claude Code 只有在版本變了才會更新，CI 也會擋下忘記調版本的 PR
- 每個 PR 和 push 到 `main` 時，CI 跑單元測試、`validate.py`、`claude plugin validate`，再把全部 plugin 實際裝進 Claude Code 和 Codex
- 第三方項目在 `.claude-plugin/marketplace.json` 裡寫 `ref` 就是追 release，寫 `sha` 就是追預設分支。新增項目時用 `python3 scripts/check_third_party.py --track <name>` 決定，上游有發 release 就追 release，沒有才追預設分支
- 每週一的 `check-third-party` workflow 比對上游：寫 `ref` 的項目在上游發佈比目前更新的正式 release 時，寫 `sha` 的項目在預設分支有新 commit 時，開 `third-party/<name>` 分支的 PR 改那個值，不會退版，也不理 prerelease。PR 已經開著的話就更新那個 PR
- 各第三方項目追哪一種、升級時還要注意什麼，見各自的 plugin 頁，例如 [anatomy 的升級注意](anatomy/index.md#升級注意)

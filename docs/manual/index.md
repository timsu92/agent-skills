# agent-skills manual

## 這是什麼

給 Claude Code 和 Codex 用的個人 skill marketplace，marketplace 名稱是 `timsu92`。skill 依「會一起用」分組成 plugin，所以只要裝需要的那幾組。第三方 skill 只指向對方 repo 的某個 commit，不複製進來。

## Plugin 清單

| Plugin | 用途 | 來源 |
|---|---|---|
| `problem-router` | 把工作依規模分派到 spec、ticket、plan 各層的流程，建立在 superpowers 和 mattpocock-skills 之上 | 本 repo <!-- TODO: 補 plugin 頁 --> |
| `doc-formats` | 文件格式的技巧，包含 Obsidian markdown、看不到圖時檢查 draw.io、程式產生 PDF | 本 repo <!-- TODO: 補 plugin 頁 --> |
| [`anatomy`](anatomy/index.md) | 立體 SVG 示意圖 | 第三方，只有 Claude Code |

## 安裝

見 [README 的安裝](../../README.md#安裝)。

## 依賴圖與升級矩陣

<!-- TODO: 寫成 dependencies.md -->

`problem-router` 依賴 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`，沒有寫版本範圍。測試過的版本記在根目錄的 `tested-dependencies.json`，每週檢查發現新的 major 版本時會開 PR 提醒，但擋不住新版本自動更新到使用者的機器上。

## 發佈與驗證

- 改了 `plugins/<name>/` 底下的任何東西，就要把 `plugins/<name>/plugin.json` 和 `plugins/<name>/.claude-plugin/plugin.json` 的 `version` 一起調高，因為 Claude Code 只有在版本變了才會更新，CI 也會擋下忘記調版本的 PR
- 每個 PR 和 push 到 `main` 時，CI 跑單元測試、`validate.py`、`claude plugin validate`，再實際安裝全部 plugin
- 第三方項目的釘選與每週檢查見各自的 plugin 頁，例如 [anatomy 的升級注意](anatomy/index.md#升級注意)

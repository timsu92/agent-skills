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

`problem-router` 依賴 `claude-plugins-official` 的 `superpowers` 和 `mattpocock-skills`。依賴沒有寫版本範圍，因為版本範圍只認 `<plugin>--v<version>` 格式的 git tag，而這兩個專案沒有發佈這種 tag。所以新版本會透過官方 marketplace 自動送到使用者的機器上，這個 repo 擋不住，只能事後檢查。

測試過的版本和 commit 記在根目錄的 `tested-dependencies.json`。每週檢查發現官方 marketplace 上的 commit 跟它記錄的不同，就開 PR 更新這份記錄，說明裡會同時列出下面三項：

- 我們哪些 skill 用到它的哪些 skill，以及那些 skill 這次有修改、沒有修改還是被移除
- 這段期間的 release notes、commit 清單和比較連結
- major 版本變大時的警告，標題也會標出來，因為很可能有 breaking change

合併這個 PR 代表確認新版本能用。

## 發佈與驗證

一個改動要送到使用者手上，會經過下面四道關卡。前兩道守住這個 repo 自己的 plugin，後兩道讓第三方項目跟上上游：

- **版本號**：Claude Code 只有在 plugin 的 `version` 改變時才會送出更新，所以改了 plugin 就要調版本，規則見 [README 的開發](../../README.md#開發)。CI 會擋下忘記調版本的 PR
- **CI**：每個 PR 和 push 到 `main` 時，跑單元測試、`validate.py`、`claude plugin validate`，再把全部 plugin 實際裝進 Claude Code 和 Codex。兩者都裝最新版，不釘版本
- **第三方的追蹤方式**：第三方項目在 `.claude-plugin/marketplace.json` 裡寫 `ref` 就是追 release，寫 `sha` 就是追預設分支。新增項目時由 `check_third_party.py --track` 決定，上游有發 release 就追 release，沒有才追預設分支，之後不會換成另一種
- **每週檢查**：每週一的 `check-third-party` workflow 比對上游，寫 `ref` 的項目在上游發佈比目前更新的正式 release 時，寫 `sha` 的項目在預設分支有新 commit 時，開 `third-party/<name>` 分支的 PR 改那個值，附上這段期間的 release notes、commit 清單和比較連結。它不會退版，也不理 prerelease，PR 已經開著的話就更新那個 PR。同一個 workflow 也檢查依賴，見[依賴圖與升級矩陣](#依賴圖與升級矩陣)。workflow 本身用到的 GitHub Actions 則由 Dependabot 每週檢查，因為 Dependabot 看不懂 plugin marketplace，所以第三方項目和依賴由這個 workflow 自己做

各第三方項目追哪一種、升級時還要注意什麼，見各自的 plugin 頁，例如 [anatomy 的升級注意](anatomy/index.md#升級注意)。

# 依賴圖與升級矩陣

這頁記錄這個 marketplace 的 plugin 依賴哪些外部 plugin，以及依賴出新版時要回頭檢查我們的哪些 skill。安裝時怎麼帶上依賴，見各 plugin 頁的依賴一節。

## 依賴圖

依賴宣告在各 plugin 的 `.claude-plugin/plugin.json` 的 `dependencies`。目前的情況是：

- **`problem-router`**：依賴 `claude-plugins-official` 的 `superpowers` 與 `mattpocock-skills`，見 [problem-router 的依賴](problem-router/index.md#依賴)
- **`doc-formats`**：沒有依賴
- **`anatomy`**：沒有依賴，也還沒有 plugin 依賴它 <!-- TODO: winlab-addons 加入後補上它對 anatomy 的依賴 -->

依賴沒有寫版本範圍，因為版本範圍只認 `<plugin>--v<version>` 格式的 git tag，而 `superpowers` 與 `mattpocock-skills` 沒有發佈這種 tag。所以新版本會透過官方 marketplace 自動送到使用者的機器上，這個 repo 擋不住，只能事後檢查，做法見[依賴出新版時](#依賴出新版時)。

## 升級矩陣

一個依賴出新版時，它的哪支 skill 改了，就要回頭看我們用到那支 skill 的 skill。下面每個依賴一張表，左欄是依賴的 skill，右欄是用到它的我們的 skill，連到那支 skill 頁的升級注意，那裡寫著上游改了什麼時要跟著改。

「用到」的判斷方式是：我們某支 skill 的任何一個 `.md` 檔寫出了 `<依賴>:<skill>` 這種全名，就算它用到那支 skill。`setup-problem-router` 幾乎每支都點名，因為它要逐一檢查 `problem-router` 會叫到的 skill 都裝好了。

表格由 `scripts/validate.py` 檢查，它用每週檢查 (`scripts/check_third_party.py`) 開 PR 時同一個判斷方式重新算一次，跟這頁不一致就報錯，並印出正確的表格。所以改了 skill 點名的依賴之後，照錯誤訊息把表格貼回來即可。

### superpowers

| `superpowers` 的 skill | 我們用到它的 skill |
|---|---|
| `superpowers:brainstorming` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `superpowers:finishing-a-development-branch` | [`problem-router:closing-a-plan`](problem-router/closing-a-plan.md#升級注意)、[`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `superpowers:subagent-driven-development` | [`problem-router:closing-a-plan`](problem-router/closing-a-plan.md#升級注意)、[`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `superpowers:systematic-debugging` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `superpowers:test-driven-development` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `superpowers:writing-plans` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |

### mattpocock-skills

| `mattpocock-skills` 的 skill | 我們用到它的 skill |
|---|---|
| `mattpocock-skills:code-review` | [`problem-router:closing-a-plan`](problem-router/closing-a-plan.md#升級注意)、[`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:diagnosing-bugs` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:domain-modeling` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:grill-with-docs` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:grilling` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:implement` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:implement-spec` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:pr` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:prototype` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:research` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:setup-matt-pocock-skills` | [`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:tdd` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:to-spec` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:to-tickets` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |
| `mattpocock-skills:wayfinder` | [`problem-router:problem-router`](problem-router/problem-router.md#升級注意)、[`problem-router:setup-problem-router`](problem-router/setup-problem-router.md#升級注意) |

## 依賴出新版時

測試過的版本和 commit 記在根目錄的 `tested-dependencies.json`。每週檢查發現官方 marketplace 上的 commit 跟它記錄的不同，就開 PR 更新這份記錄，說明裡會同時列出下面三項：

- 上面升級矩陣的同一張表，另外標出每支依賴的 skill 這次有修改、沒有修改還是被移除
- 這段期間的 release notes、commit 清單和比較連結
- major 版本變大時的警告，標題也會標出來，因為很可能有 breaking change

合併這個 PR 代表確認新版本能用。

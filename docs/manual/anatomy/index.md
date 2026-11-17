# anatomy

## 用途

畫立體(等角)的 SVG 示意圖，把技術概念畫成一台看得懂的實體機器，可以互動，也能輸出成 A4 PDF。這是第三方 skill，來源是 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，授權 MIT。這個 repo 不複製它的內容，只在 marketplace 裡指向它的某個 commit。

## 包含的 skill

- `anatomy`：上游 repo 根目錄的 `SKILL.md`

## 依賴

這個 repo 裡沒有。上游自己需要 Node.js 20.10 以上，檢查圖時需要 Chrome 或 Chromium。

## 升級注意

**目前釘選的 commit**：`1482e8469b0a9e0d8cc18ea2740a01423d29ae80`

- 釘選的 commit 寫在兩個地方，也就是 `.claude-plugin/marketplace.json` 裡 anatomy 的 `source.sha`，以及上面這一行。`validate.py` 會檢查兩者一致，而且這一頁只能出現一次這個 SHA，因為每週檢查是用字串取代來更新它
- 每週一的 `check-third-party` workflow 比對上游預設分支，有新 commit 時開 `third-party/anatomy` 分支的 PR，同時改這兩個地方。PR 已經開著的話就更新那個 PR
- 要手動升級時，先看上游兩個 commit 之間的差異，再把兩個地方的 SHA 一起換掉
- 上游改寫歷史 (force-push) 時，每週檢查會失敗並顯示紅燈，不會開 PR，因為原本釘的 commit 可能會消失，需要人判斷要換到哪個 commit
- 只列在 Claude Code 的 marketplace。Codex 能從 marketplace 安裝它，但不會把放在 repo 根目錄的 `SKILL.md` 當成 skill 載入，所以 Codex 使用者要自己 `git clone` 到 `~/.agents/skills/anatomy`，這種裝法不受釘選控制

## 與其他 plugin 的關係

和其他 plugin 互不引用。`doc-formats` 的 `checking-drawio-diagrams` 也處理示意圖，但對象是 draw.io 檔，兩者的觸發條件不重疊。

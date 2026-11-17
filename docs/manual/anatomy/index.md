# anatomy

## 用途

畫立體(等角)的 SVG 示意圖，把技術概念畫成一台看得懂的實體機器，可以互動，也能輸出成 A4 PDF。這是第三方 skill，來源是 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，授權 MIT。這個 repo 不複製它的內容，只在 marketplace 裡指向它的某個 release。

## 包含的 skill

- `anatomy`：上游 repo 根目錄的 `SKILL.md`

## 依賴

這個 repo 裡沒有。上游自己需要 Node.js 20.10 以上，檢查圖時需要 Chrome 或 Chromium。

## 升級注意

- 追蹤上游的正式 release。目前釘在哪個版本，看 `.claude-plugin/marketplace.json` 裡 anatomy 的 `source.ref`，這裡不另外記，免得兩邊對不上
- 每週一的 `check-third-party` workflow 取得上游最新的正式 release，比目前的 `ref` 新才開 `third-party/anatomy` 分支的 PR，改的就是那個 `ref`。PR 已經開著的話就更新那個 PR
- 2026-11-17 從預設分支的 commit `1482e84` 退回 v1.1.0，因為改成只吃正式 release。那 53 個還沒發版的 commit 要等上游發佈下一個 release 才會進來
- 要手動升級時，先看上游兩個 release 之間的差異，再改 `ref`
- Codex 不會把放在 repo 根目錄的 `SKILL.md` 當成 skill 載入，也不會在 plugin 快取裡自己搜尋到它，所以 Codex 上要再建一個 symlink：`~/.agents/skills/anatomy` 指向 `~/.codex/plugins/cache/timsu92/anatomy/local`。這個快取路徑不含版本號，換版本之後 symlink 仍然有效
- Codex 不會因為 marketplace 換了版本就自動更新，要重新執行 `codex plugin add anatomy@timsu92`

## 與其他 plugin 的關係

和其他 plugin 互不引用。`doc-formats` 的 `checking-drawio-diagrams` 也處理示意圖，但對象是 draw.io 檔，兩者的觸發條件不重疊。

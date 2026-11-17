# anatomy

## 用途

畫立體(等角)的 SVG 示意圖，把技術概念畫成一台看得懂的實體機器，可以互動，也能輸出成 A4 PDF。這是第三方 skill，來源是 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy)，授權 MIT。這個 repo 不複製它的內容，只在 marketplace 裡指向它的某個 release。

## 包含的 skill

- `anatomy`：上游 repo 根目錄的 `SKILL.md`。Codex 不會載入放在 repo 根目錄的 `SKILL.md`，也不會在 plugin 快取裡自己搜尋到它，所以 Codex 上要另外建 symlink，指令見 [README 的安裝](../../../README.md#Codex)

## 依賴

這個 repo 裡沒有。上游自己需要 Node.js 20.10 以上，檢查圖時需要 Chrome 或 Chromium。

## 升級注意

Claude Code 會自己跟上 marketplace 換的新版本，Codex 不會，所以前兩點兩邊都適用，最後一點只有 Codex 要做：

- 追蹤上游的正式 release。目前釘在哪個版本，看 `.claude-plugin/marketplace.json` 裡 anatomy 的 `source.ref`，這裡不另外記，免得兩邊對不上。每週檢查怎麼開升級 PR 見[發佈與驗證](../index.md#發佈與驗證)
- 要手動升級時，先看上游兩個 release 之間的差異，再改 `ref`
- Codex 不會因為 marketplace 換了版本就自動更新，要重新執行 `codex plugin add anatomy@timsu92`。symlink 指向的快取路徑不含版本號，不用重建

## 與其他 skill、plugin 的關係

和其他 plugin 互不引用。`doc-formats` 的 [`checking-drawio-diagrams`](../doc-formats/checking-drawio-diagrams.md) 也處理示意圖，但對象是 draw.io 檔，兩者的觸發條件不重疊。

# anatomy

第三方 skill，來源是 [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) (MIT)，畫立體 (等角) 的 SVG 示意圖。這個 repo 不複製它的內容，只在 `.claude-plugin/marketplace.json` 指向它的某個 release，內容以上游為準，所以這一頁兼當 skill 頁。

## 什麼時候用

觸發條件寫在上游 `SKILL.md` 的 description。和 [`checking-drawio-diagrams`](../doc-formats/checking-drawio-diagrams.md#什麼時候用) 都處理示意圖，但這支畫立體 SVG，那支處理 `.drawio`，所以觸發條件不重疊。

## 會動到什麼

行為寫在上游，這個 repo 不記。這個 repo 這一側只有一個副作用，也就是 Codex 要手動建一條 symlink `~/.agents/skills/anatomy`，指令見 [README 的 Codex](../../../README.md#Codex)。

## 需要什麼

這個 repo 沒有額外需求。上游自己的需求見[上游的 README](https://github.com/wheresryan22/anatomy)。

## 維護注意

- **釘選的版本**：看 `.claude-plugin/marketplace.json` 裡 anatomy 的 `source.ref`。上游追蹤正式 release，每週檢查怎麼開升級 PR 見[發佈與驗證](../index.md#發佈與驗證)。手動升級時，先看上游兩個 release 之間的差異再改 `ref`
- **Codex 不會自己更新**：Claude Code 會跟上 marketplace 換的新版本，Codex 不會，要重新執行 `codex plugin add anatomy@timsu92` (指令見 [README 的 Codex](../../../README.md#Codex))。symlink 指向的快取路徑不含版本號，所以不用重建
- **symlink 依賴上游的檔案配置**：Codex 不會載入放在 repo 根目錄的 `SKILL.md`，所以才需要 symlink。上游若把 `SKILL.md` 搬進 `skills/` 之類的子目錄，symlink 就變成多餘或指錯，升級時要確認

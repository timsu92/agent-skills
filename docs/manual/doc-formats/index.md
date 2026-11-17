# doc-formats

## 用途

三種文件格式的寫法技巧，也就是 Obsidian 的 markdown、draw.io 的示意圖與用程式產生的 PDF。這三種格式有同一個難處，也就是 agent 寫的是原始碼 (markdown 文字、XML、HTML 與 CSS)，看不到渲染後的樣子，而很多錯誤在原始碼裡完全合法，只有渲染出來才看得到。所以每支 skill 都列出哪些地方不能憑原始碼判斷，能用算的就附腳本去算。

## 包含的 skill

三支 skill 各管一種格式，可以單獨使用。只有在 Obsidian vault 裡畫示意圖時，`writing-obsidian-markdown` 會把驗證交給 `checking-drawio-diagrams`：

- [`writing-obsidian-markdown`](writing-obsidian-markdown.md)：在 Obsidian vault 裡寫 markdown，包含表格格式、連結與錨點、引用 PDF 段落的 highlight
- [`checking-drawio-diagrams`](checking-drawio-diagrams.md)：直接改 `.drawio` 的 XML 時，用腳本檢查標籤重疊與字級，能預覽時再渲染出來看
- [`generating-pdf-documents`](generating-pdf-documents.md)：選產生 PDF 的工具，以及背景消失、內容被截掉這類排版問題的解法

## 依賴

`plugins/doc-formats/.claude-plugin/plugin.json` 沒有宣告任何依賴，也不需要 repo 裡有特定的設定檔。附的腳本都用 Python 3 執行，個別腳本另外需要的東西 (例如 PyMuPDF、Pillow) 寫在各自的 skill 頁。

## 升級注意

- 改了任何一支 skill 或腳本都要調高 `plugins/doc-formats/.claude-plugin/plugin.json` 的 `version`，規則見 [README 的開發](../../../README.md#開發)
- 這個 plugin 沒有依賴其他 plugin，所以[每週檢查](../index.md#發佈與驗證)不會為它開升級 PR。它要注意的是 Obsidian 與它的外掛、draw.io、各種產 PDF 工具改了行為，這些沒有自動檢查，細節見各 skill 頁的升級注意
- 缺套件時改用 `uv` 重跑的那段程式有三份，`writing-obsidian-markdown` 的 `pdf-rect.py` 用它帶上 PyMuPDF，`checking-drawio-diagrams` 的 `check-drawio-overlap.py` 用它帶上 Pillow，`problem-router` 的 `check-links.py` 也用它帶上 PyMuPDF。每支 skill 安裝後是各自獨立的目錄，兩個 plugin 也各自安裝，所以沒辦法共用一個檔案。改其中一份就要改另外兩份。`pdf-rect.py` 與 `check-drawio-overlap.py` 程式碼上方的註解列出另外兩份，`check-links.py` 的註解只指向 `pdf-rect.py`

## 與其他 plugin 的關係

和 `problem-router` 互不引用，但有兩處要保持一致：

- **錨點的寫法**：`problem-router` 的 `check-links.py` 認的標題錨點，跟 `writing-obsidian-markdown` 教的一樣是標題原文，見 [`writing-obsidian-markdown` 的關係一節](writing-obsidian-markdown.md#與其他%20skill、plugin%20的關係)
- **uv 退路**：`check-links.py` 缺 PyMuPDF 時改用 `uv` 重跑的程式，跟這個 plugin 的兩支腳本是複製的，見[升級注意](#升級注意)

和 `anatomy` 互不引用，兩者都畫示意圖但觸發條件不重疊，見 [anatomy 的關係一節](../anatomy/index.md#與其他%20skill、plugin%20的關係)。

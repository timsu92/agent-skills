# doc-formats

## 用途

agent 寫的是原始碼 (markdown、XML、HTML 與 CSS) 而看不到渲染結果，下面三支 skill 各補一種格式，擇一使用：

- [`writing-obsidian-markdown`](writing-obsidian-markdown.md)：在 Obsidian vault 裡寫或改 markdown
- [`checking-drawio-diagrams`](checking-drawio-diagrams.md)：直接改 `.drawio` 的 XML
- [`generating-pdf-documents`](generating-pdf-documents.md)：用程式產生 PDF

只有在 vault 裡畫示意圖時，前兩支會接力，由 `writing-obsidian-markdown` 把驗證交給 `checking-drawio-diagrams`。

另一支管讀，agent 讀長的 markdown 時先看有哪些章節，再只讀需要的那幾節：

- [`reading-obsidian-markdown`](reading-obsidian-markdown.md)：讀 markdown 來回答問題或找出該改的章節，或跟著連到標題或 block id 的連結去讀

## 維護注意

- **版本**：改了任何一支 skill 或腳本都要調高 `plugins/doc-formats/.claude-plugin/plugin.json` 的 `version`，規則見 [README 的開發](../../../README.md#開發)
- **uv 退路有三份副本**：缺套件時改用 `uv` 重跑的那段程式，同時存在 `writing-obsidian-markdown/pdf-rect.py` (帶上 PyMuPDF)、`checking-drawio-diagrams/check-drawio-overlap.py` (帶上 Pillow)，以及 `problem-router` 的 `linting-a-manual/check-links.py` (帶上 PyMuPDF，見[那一頁的維護注意](../problem-router/linting-a-manual.md#維護注意))。因為每支 skill 安裝後是各自獨立的目錄，兩個 plugin 也各自安裝，所以沒辦法共用一個檔案。改其中一份就要改另外兩份，每一份上方的註解都列出另外兩份
- **沒有自動檢查**：這個 plugin 沒有依賴其他 plugin，所以[每週檢查](../index.md#發佈與驗證)不會為它開升級 PR。它依賴的是外部工具的行為 (Obsidian 的表格編輯器與讀標題的規則、PDF++ 的連結格式、drawio-editor 的檔案配置、各種產 PDF 工具)，這些改了沒有人通知，各項在各 skill 頁的〈維護注意〉
- **腳本的測試**：改了腳本之後跑 `python3 -m unittest discover -s tests`，測試在 `tests/doc-formats/`

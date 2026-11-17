# generating-pdf-documents

## 觸發條件

用程式產生 PDF 時，包括在 Playwright、WeasyPrint、reportlab 或 fpdf2、pandoc 之間挑工具，處理中文字型、控制分頁、嵌入圖片，以及除錯背景消失、內容被截掉、視覺上沒對齊這類排版問題。

## 做什麼

這支 skill 沒有腳本，內容是選工具的依據和常見排版問題的解法。它預設先寫 HTML，再用 headless Chromium (透過 Playwright) 轉成 PDF，因為這條路的 CSS 支援最完整，只有環境裡沒有 Chromium 或專案只用 Python 時才換別的工具。

### 選工具

skill 裡有一張表，列出每種工具適合什麼、需要裝什麼、什麼情況不要選它。wkhtmltopdf 已經停止維護，一律改用 Playwright。用到 Python 套件時一律透過 `uv` 裝在專案裡，不裝進系統或使用者的 Python。

### 排版問題

下面幾個問題都會在 PDF 裡出錯，卻不會在瀏覽器的一般畫面上出現，skill 各給一個解法：

- **背景色消失**：Chromium 印成 PDF 時預設拿掉背景，要同時在 CSS 加 `print-color-adjust: exact`，並在 Playwright 加 `printBackground: true`，缺一個都不行
- **內容被截掉**：頁面的容器用 `min-height` 而不是 `height`，內容超過一頁時才會延伸出去
- **分頁位置**：用 `break-inside: avoid` 讓圖或卡片不被切成兩半，用 `break-before: page` 強制換頁
- **中文字型**：沒有圖形介面的 Linux 預設沒有中文字型，依序考慮裝系統字型、用 `@font-face` 指向字型檔、寫 CSS 的字型備援清單
- **圖片**：用 `file://` 開的 HTML，圖片的相對路徑從 HTML 檔所在的位置算。沒有檔案系統可用時改用 base64 內嵌
- **看起來沒置中**：`align-items: center` 置中的是外框，不是視覺重心。標籤欄窄、內容欄寬的表格看起來會偏右，改成每列一個 flex 讓標籤和內容一起移動

## 依賴

這支 skill 本身沒有腳本，所以沒有依賴。照它產生 PDF 時需要的東西隨選的工具而定，例如 Playwright 需要 Node.js 與 Chromium，WeasyPrint 需要系統的 libcairo 與 libpango，Python 的套件則需要 `uv`。

## 升級注意

工具表裡的判斷 (哪個工具停止維護、哪個需要什麼系統函式庫) 是寫下當時的狀況，各工具出新的大版本時要回頭對一次。

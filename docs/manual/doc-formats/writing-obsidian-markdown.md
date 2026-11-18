# writing-obsidian-markdown

## 觸發條件

在 Obsidian vault (含有 `.obsidian/` 資料夾的目錄) 裡新增或修改 markdown 檔時，特別是動到表格、連結、粗體、示意圖、引用來源 PDF 的 highlight，或 YAML frontmatter (Obsidian 稱為 properties) 的時候。

## 做什麼

它列出 Obsidian 會悄悄改寫或渲染錯的寫法，分成下面幾個面向。其中表格和 PDF highlight 兩項交給腳本算，因為對錯用眼睛看不出來：

- **表格**：Obsidian 的表格編輯器會把改過的表格重排成固定格式，欄寬照字元數補空白，中文字跟英文字母一樣算一個字元，所以在終端機裡看起來對齊的表格，下次有人在 Obsidian 裡改它時就會整張重排，git 上多出一段內容沒變的 diff。改完表格要跑 `fmt-tables.py` 排成那個格式，而且只跑這次動過的檔案。另外，cell 裡的 `|` 一律寫成 `\|`，表格也不放進引用區塊或 callout，因為這兩種寫法都會讓表格壞掉而不報錯
- **frontmatter**：結尾的 `---` 和內文的第一行之間不空行。有 `updated` 欄位的頁面，在改了內容的同一次編輯就更新它，而補連結、改格式這類不改變頁面說法的修改不動它
- **粗體**：粗體不把全形標點包在裡面，因為 `**結果。**接著` 這種寫法收不起來，後面整段都會變粗體
- **示意圖**：Mermaid 會讓標籤重疊，含中文標籤的 ASCII 圖會錯位，兩者都不報錯。vault 裝了 drawio-editor 外掛時改畫 `.drawio`，再用 [`checking-drawio-diagrams`](checking-drawio-diagrams.md) 驗證
- **連結**：用 markdown 連結還是 wikilink，照 vault 的 `.obsidian/app.json` 裡的 `useMarkdownLinks`，vault 另有成文規定時以規定為準。標題錨點寫標題原文，只把空白編碼成 `%20`，不寫 GitHub 那種小寫加連字號的寫法。要指向某一條清單項目時用 block reference (在那一行結尾加 `^id`，連結寫 `#^id`)，不指向它所在的小標題
- **PDF highlight**：PDF++ 是 Obsidian 的 PDF 外掛，連結寫成 `[[FILE.pdf#page=N&rect=…|說明]]` 時，點下去會框出 PDF 那一頁的一塊矩形。這個矩形的座標由 `pdf-rect.py` 從一段錨點文字算出來，因為 PDF 的座標原點在左下，而腳本用來讀 PDF 的 Python 套件 PyMuPDF 把原點放在左上，用眼睛估的 y 值會上下顛倒。腳本會印出 `captured:`，也就是矩形實際框到的文字，agent 要讀回來確認框到的是要引用的那段，不對就調參數重跑，不把範圍丟給人去對

## 依賴

- **Python 3**：跑兩支腳本。`fmt-tables.py` 只用標準函式庫
- **PyMuPDF**：只有 `pdf-rect.py` 需要。沒裝，或裝的版本舊到只能用 `fitz` 這個名字 import 時，腳本會自己用 `uv` 帶上新版重跑，PyMuPDF 只進 uv 的快取，不會裝進 repo。所以沒有可用的 PyMuPDF 時才需要 `uv`，第一次下載時還需要網路。沒有 `uv`、`uv` 抓不到，或重跑之後仍然 import 不到時，腳本以 exit code 3 停下，訊息會請 agent 問使用者要怎麼取得
- **vault 裡的外掛**：PDF highlight 要有 PDF++ 才點得出框，嵌入 `.drawio` 要有 drawio-editor。沒裝時連結還在，只是在 Obsidian 裡不會照預期顯示

## 升級注意

- `pdf-rect.py` 缺 PyMuPDF 時的 `uv` 退路有別的副本，改它時見 [doc-formats 的升級注意](index.md#升級注意)。退路的行為由 `tests/doc-formats/writing-obsidian-markdown/test_pdf_rect.py` 檢查，而 rect 的計算與 `fmt-tables.py` 沒有單元測試，改了之後要拿實際的 PDF 與表格跑一次
- 表格的固定格式是對照 Obsidian 實際寫出的表格驗證的，不是照文件推的。Obsidian 改了表格編輯器的排法時，要拿它新寫出的表格重新對照 `fmt-tables.py`
- `pdf-rect.py` 算的是 PDF++ 目前的 `rect` 格式，也就是原點在左下的 PDF 座標。PDF++ 改了連結格式時，要拿新版實際框一次來驗證

## 與其他 skill、plugin 的關係

- 在裝了 drawio-editor 的 vault 裡畫示意圖時，驗證交給 [`checking-drawio-diagrams`](checking-drawio-diagrams.md)
- `problem-router` 的 [`linting-a-manual`](../problem-router/linting-a-manual.md) 附的 `check-links.py` 認的標題錨點跟這支教的一樣是標題原文，也會用 PyMuPDF 檢查 `#page=` 有沒有超出 PDF 的頁數。兩支腳本缺 PyMuPDF 時的退路是複製的，見 [doc-formats 的升級注意](index.md#升級注意)

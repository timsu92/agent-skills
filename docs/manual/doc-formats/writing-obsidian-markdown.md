# writing-obsidian-markdown

## 什麼時候用

agent 在 Obsidian vault (含 `.obsidian/` 的目錄) 裡新增或改 markdown 時自動觸發，只改一個字也一樣，不需要人打指令。不是 vault 的 repo 不會觸發。

和 [`checking-drawio-diagrams`](checking-drawio-diagrams.md) 接力，也就是 vault 裡要畫示意圖時，這支先觸發，再由它指示改畫 `.drawio` 並叫另一支驗證。

## 會動到什麼

- `fmt-tables.py` 直接改寫傳給它的 markdown 檔，加 `--check` 時只回報不寫
- `pdf-rect.py` 只讀 PDF，把矩形座標與 `captured:` 印出來，不改 PDF 也不改筆記
- 缺 PyMuPDF 時 `pdf-rect.py` 用 `uv` 重跑自己，PyMuPDF 只進 uv 的快取，不進 repo

## 需要什麼

- **Python 3**：跑兩支腳本，`fmt-tables.py` 只用標準函式庫
- **PyMuPDF**：只有 `pdf-rect.py` 需要，沒有可用的就靠 `uv` 帶上，所以要有 `uv`，第一次還要網路。兩者都沒有時腳本以 exit code 3 停下
- **vault 裡的外掛**：PDF++ (引用 PDF 段落) 與 drawio-editor (嵌入 `.drawio`)。沒裝時連結還在，只是在 Obsidian 裡不會照預期顯示

## 維護注意

- **觸發條件**：description 寫明只改一個字也要用，也寫明 `.obsidian/` 用一般的 `ls` 看不到。少了這兩點時，agent 從請求看不出檔案在 vault 裡，改一句普通的話就常常不叫用這支。改 description 時照 [`reading-obsidian-markdown` 的維護注意](reading-obsidian-markdown.md#維護注意)重測要改檔的那一種說法，並拿同一句話在沒有 `.obsidian/` 的 repo 裡跑，確認那裡不會觸發
- **表格格式**：`SKILL.md` 的 Canonical form 表與 `fmt-tables.py` (例如 `MIN_WIDTH`) 是同一份規則的兩處，要一起改。這份格式是對照 Obsidian 實際寫出的表格驗證的，不是照文件推的，所以 Obsidian 改了表格編輯器的排法時，要拿它新寫出的表格重新對照 `fmt-tables.py`
- **rect 格式**：`pdf-rect.py` 算的是 PDF++ 目前的 `rect` 格式 (原點在左下的 PDF 座標)。PDF++ 改了連結格式時，要拿新版實際框一次來驗證
- **uv 退路**：`pdf-rect.py` 的 `uv` 退路另有兩份副本，見 [plugin 的維護注意](index.md#維護注意)。退路的行為由 `tests/doc-formats/writing-obsidian-markdown/test_pdf_rect.py` 檢查，而 rect 的計算與 `fmt-tables.py` 沒有單元測試，改了之後要拿實際的 PDF 與表格跑一次
- **錨點寫法**：`SKILL.md` 教的標題錨點 (標題原文，只編碼空白) 與 block id (行尾的 ` ^id`，以及 code block、表格這類區塊用的獨立成行的 `^id`)，必須是 `problem-router` 的 `check-links.py` 認得的寫法。腳本認得的比這裡教的寬鬆，所以反過來不成立，見 [`linting-a-manual` 的維護注意](../problem-router/linting-a-manual.md#維護注意)。`reading-obsidian-markdown` 教 agent 從連結找到標題與 block，也照同一套行為，見[那一頁的維護注意](reading-obsidian-markdown.md#維護注意)
- **數學語法**：`SKILL.md` 的 Math 一節 (MathJax 的 `$...$` 與 `$$...$$`、表格裡用 `\vert` 與 `\mid` 而不是 `\|`、非數學的 `$` 寫 `\$`) 是在真的 Obsidian 的閱讀模式裡量到的，不是照文件推的。Obsidian 換了數學的渲染器或改了 `$` 的配對規則時，要重新量一次
- **drawio 的位置**：`SKILL.md` 寫死了 vault 裡的外掛位置 `.obsidian/plugins/drawio-editor/`，與 [`checking-drawio-diagrams`](checking-drawio-diagrams.md#維護注意) 的 `render-drawio.py` 找 viewer 的位置是同一個，drawio-editor 改了配置時兩邊都要看

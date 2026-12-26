# reading-obsidian-markdown

## 什麼時候用

agent 要打開一份 markdown (manual、spec、README、changelog、筆記) 來回答問題時會自動觸發，不需要人打指令，使用者說「讀 X.md」時最容易觸發。跟著連到標題或 block id 的連結去讀時也適用，而已經知道檔案很短時不觸發。檔案不必放在 Obsidian vault 裡。

自動觸發不是每次都會發生。回答問題時，如果請求只說「照 X.md，…」而沒有叫它讀，agent 可能直接用 grep 找答案，要改文件時也可能直接用 grep 找到要改的地方。想確定它先看目錄，就在請求裡點名 `reading-obsidian-markdown`。

[`writing-obsidian-markdown`](writing-obsidian-markdown.md) 管的是寫與改。改一份長文件時的分工是先用這支找到該改的章節，再照那支的寫法改。

## 會動到什麼

只讀傳給它的檔案，不改檔案，也不寫暫存檔。

## 需要什麼

- **Python 3**：跑 `md-outline.py`，只用標準函式庫

讀檔時不需要 Obsidian，只有重測標題規則時才要 (見下面)。

## 維護注意

- **標題規則是量出來的**：哪些行算標題，照的是 Obsidian 實際讀到的結果，有好幾條跟 CommonMark 不同 (例如清單項目會把緊接著的、沒有縮排的行也算進去，而 HTML 區塊只有遇到完全空的行才結束，只有空格的行不算)，所以改之前要先量，不能照 CommonMark 的規格推。量到的頁面存成 `tests/doc-formats/reading-obsidian-markdown/obsidian_headings.json`，每一頁附上 Obsidian 讀到的標題與行號，量的是哪一版寫在檔頭的 `obsidian`。Obsidian 改版時跑同一個資料夾的 `measure_headings.mjs`，它重量每一頁、印出結果變了的頁面 (`changed:`) 並改寫那個檔案，之後測試紅在哪幾頁，就是 Obsidian 改了哪幾條
- **標題規則有兩份**：`problem-router` 的 `check-links.py` 也要判斷哪些行是標題，而兩個 plugin 各自安裝，所以沒辦法共用一個檔案。測試拿同一批量過的頁面比對兩份，只改一邊就會紅，改其中一邊要看另一邊。`check-links.py` 還有一些頁面讀得跟 Obsidian 不同，主要是清單與引用裡的程式碼區塊、`%%` 註解、`$$` 數學區塊、連結定義、沒有邊界 `|` 的表格與幾個 HTML 標籤，這些頁面在檔案裡標了 `check_links_differs`。有標記的頁面不參加兩份的比對，所以加頁面時，兩份讀法相同的寫法不要跟不同的放在同一頁，例如 HTML 標籤是相同的全部放在 `html-block-tags`，不同的各自一頁。`check-links.py` 讀對其中一頁時測試也會紅，那時把那一頁的標記拿掉
- **錨點怎麼對應到標題有三份**：SKILL.md 的〈Following a link〉教 agent 從連結找到標題或 block，`check-links.py` 判斷連結點不點得到，[`writing-obsidian-markdown`](writing-obsidian-markdown.md#維護注意) 教怎麼寫連結。三份都以同一套量到的行為為準 (不分大小寫、標題的標點怎麼算、block id 寫在哪裡才算)，改一份要看另外兩份
- **跟 Obsidian 不同、留著不改的地方**：放在同一個檔案的 `gaps`，理由寫在每一頁的 `why`，`test_the_known_gaps_are_still_gaps` 檢查它們仍然不同。前兩個是刻意的，第三個是試過之後沒有修
    - 清單後面接著 `1.4.0 / 2026-01-31` 這種底線式標題時，Obsidian 把它算進上面的清單，腳本仍然列出來，否則很多 CHANGELOG 的版本標題會整批不見
    - 單獨的 `\r` 在 Obsidian 算換行，腳本不算，因為 Read 工具也不算 (見下一條)
    - 連結定義 `[a]:` 的網址或標題寫在下一行時，Obsidian 把下一行也算進定義，腳本只認寫在同一行的定義。試過讓腳本記住上一行是還沒寫完的定義，要多一個狀態與三條比對規則，而標題自己跨行、定義寫在註腳後面時仍然讀錯，量過的 1049 份真實文件又沒有一份因此讀錯標題，所以沒有留下
- **行號跟 Claude Code 的 Read 工具一致**：讀者直接拿開始與結束的行號去讀，所以腳本只把 `\n` 當換行，單獨的 `\r` 不算。檔案以換行結尾時，Read 會在最後多顯示一個空行，而腳本不把它算進最後一節，其他每一行的行號都相同。Read 改了算法時，`test_only_a_line_feed_counts_as_a_line` 與 `test_the_line_break_that_ends_the_file_is_not_a_line` 的期待值要跟著改
- **量測用的 Obsidian**：`measure_headings.mjs` 用 `tests/obsidian_harness.mjs` 開 Obsidian，跟 `linting-a-manual` 的兩支量測腳本共用，改它時三支都要重跑一次。傳給它的資料夾可能放著使用者的檔案，所以它每次在裡面新建一個 `obsidian-` 開頭的資料夾來用，不刪除任何東西，用完的資料夾要自己刪

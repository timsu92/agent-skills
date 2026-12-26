# reading-obsidian-markdown

## 什麼時候用

agent 要讀一份長的 markdown，或跟著連到標題或 block id 的連結去讀時自動觸發，不需要人打指令。檔案不必放在 Obsidian vault 裡。

[`writing-obsidian-markdown`](writing-obsidian-markdown.md) 管的是寫與改，所以觸發條件不重疊。要改一份長文件時兩支會先後用到，先用這支找到該改的章節，再照那支的寫法改。

## 會動到什麼

只讀傳給它的檔案，不改檔案，也不寫暫存檔。

## 需要什麼

- **Python 3**：跑 `md-outline.py`，只用標準函式庫

讀檔時不需要 Obsidian，只有重測標題規則時才要 (見下面)。

## 維護注意

- **標題規則是量出來的**：哪些行算標題，照的是 Obsidian 1.16.2 實際讀到的結果，有好幾條跟 CommonMark 不同 (例如清單項目會把緊接著的、沒有縮排的行也算進去)，所以改之前要先量，不能照 CommonMark 的規格推。量到的頁面存成 `tests/doc-formats/reading-obsidian-markdown/obsidian_headings.json`，每一頁附上 Obsidian 讀到的標題與行號。Obsidian 改版時跑同一個資料夾的 `measure_headings.mjs`，它重量每一頁、印出結果變了的頁面 (`changed:`) 並改寫那個檔案，之後測試紅在哪幾頁，就是 Obsidian 改了哪幾條
- **標題規則有兩份**：`problem-router` 的 `check-links.py` 也要判斷哪些行是標題，而兩個 plugin 各自安裝，所以沒辦法共用一個檔案。測試拿同一批量過的頁面比對兩份，只改一邊就會紅，改其中一邊要看另一邊。`check-links.py` 還有一些頁面讀得跟 Obsidian 不同，主要是清單與引用裡的程式碼區塊、`%%` 註解與 `$$` 數學區塊，這些頁面在檔案裡標了 `check_links_differs`。它讀對其中一頁時測試也會紅，那時把那一頁的標記拿掉
- **刻意跟 Obsidian 不同的地方**：放在同一個檔案的 `gaps`，理由寫在每一頁的 `why`。一個是清單後面接著 `1.4.0 / 2026-01-31` 這種底線式標題時，Obsidian 把它算進上面的清單，腳本仍然列出來，否則很多 CHANGELOG 的版本標題會整批不見
- **沒有處理的寫法**：只有全形空格的行，以及空格與 tab 混用的縮排，在少數排列下跟 Obsidian 不同，隨機產生的頁面裡才遇得到，所以沒有處理
- **行號跟 Claude Code 的 Read 工具一致**：讀者直接拿開始與結束的行號去讀，所以腳本只把 `\n` 當換行，單獨的 `\r` 不算，檔尾的換行也不多算一行。Read 改了算法時，`test_only_a_line_feed_counts_as_a_line` 與 `test_the_line_break_that_ends_the_file_is_not_a_line` 的期待值要跟著改
- **量測用的 Obsidian**：`measure_headings.mjs` 用 `tests/problem-router/linting-a-manual/obsidian_harness.mjs` 開 Obsidian，跟 `linting-a-manual` 的兩支量測腳本共用，改它時三支都要重跑一次

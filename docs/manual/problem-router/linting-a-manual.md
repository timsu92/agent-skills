# linting-a-manual

## 什麼時候用

被要求檢查、稽核或健檢 manual 時，manual 比上次健檢長了一大截時，以及某一頁看起來過期或跟另一頁矛盾時，模型會自己叫它，你也可以直接叫。[`problem-router`](problem-router.md) 分流時遇到這幾種情況也會轉給它。

「manual 跟實作不一致」也是 [`closing-a-plan`](closing-a-plan.md) 的觸發條件。一份 plan 剛做完、要看它動到的範圍時用那支，要掃整份 manual 時用這支。

## 會動到什麼

- 純機械的 findings 直接改進 manual，例如補 frontmatter 欄位、修斷連結、補反向連結
- 要補內容的 findings 開成 tracker 上的 ticket，或寫進 `mattpocock-skills:wayfinder` 地圖的未決清單
- `check-links.py` 只讀不寫，但缺可用的 PyMuPDF 時，會用 `uv` 帶上 PyMuPDF，只下載進 uv 的快取，不會變成 repo 的依賴，細節見 `check-links.py`

## 需要什麼

只有 Python 3 缺不得。repo 的 manual 規則是選用的，沒有時用通用預設。PyMuPDF 與 `uv` 只在 manual 有 `#page=` 連結時才需要，而且二擇一：

- **Python 3**：跑 `check-links.py`，只用標準函式庫
- **repo 的 manual 規則 (選用)**：通常是 `docs/agents/manual.md`，`check-links.py` 的旗標值都從這裡來。沒有它時只用通用預設，而少了 `--scope` 就只查斷連結，不查孤兒頁與反向連結。這份檔案由 [`setup-problem-router`](setup-problem-router.md) 的 Step 5 寫
- **PyMuPDF**：檢查 `#page=` 有沒有超出 PDF 的頁數。沒裝，或舊到只能用 `fitz` 這個名字 import 時，改用下一項
- **`uv`**：帶上新版的 PyMuPDF 重跑腳本，第一次下載時還需要網路。uv 也拿不到時腳本以結束碼 3 停下

## 維護注意

- `page-rules.md` 與 `readability.md` 同時是寫 manual 的規則和 lint 的判準，`problem-router` 寫 manual 時照它們寫，`setup-problem-router` 與 `upgrade-problem-router` 也引用它們，所以改這兩份等於同時改了寫法、檢查標準與升級會刪掉的句子，哪些檔案連到它們見 [plugin 頁的維護注意](index.md#維護注意)
- `check-links.py` 比對錨點的規則照 Obsidian 實際解析 `#…` 的方式：標題兩邊都先把標點換成空白、合併空白再不分大小寫比 (標點是哪些寫在 `heading_key` 的 docstring)，block id 不分大小寫，行尾的 ` ^id` 與獨立成行的 `^id` (屬於它前面的區塊，檔案第一個區塊的不算) 都認，fenced code block 裡的標題與 `^id` 不算。這些規則是在 Obsidian 1.15.1 裡實際點連結量到的，不是照文件推的，做法與結果留在 #56 的 comment，所以 Obsidian 改版時要重測，只讀文件看不出來
- 上一條的規則比 `doc-formats` 的 [`writing-obsidian-markdown`](../doc-formats/writing-obsidian-markdown.md#維護注意) 教的寫法 (標題照原文、只把空白 percent-encode) 寬鬆，因為腳本是擋壞連結，而那份是教人怎麼寫才耐改標題。兩邊的結論要一致，改其中一邊要看另一邊
- `check-links.py` 缺 PyMuPDF 時的 `uv` 退路，跟 `doc-formats` 的 `pdf-rect.py` 與 `check-drawio-overlap.py` 是同一套寫法的副本，見 [doc-formats 的維護注意](../doc-formats/index.md#維護注意)
- `check-links.py` 的旗標名稱 (`--scope`、`--orphan-exempt`、`--no-link-to`、`--ignore`) 是 repo 的 `docs/agents/manual.md` 記值的鍵，`setup-problem-router` 的 Step 5 與 `upgrade-problem-router` 的 `migrations.md` 0.4.1〈lint 指令只寫旗標的值〉照它們寫，改旗標名稱時，已經設定過的 repo 要有遷移項目跟上
- 改了 `check-links.py` 之後跑 `python3 -m unittest discover -s tests`，測試在 `tests/problem-router/linting-a-manual/test_check_links.py`

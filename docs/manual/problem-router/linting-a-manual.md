# linting-a-manual

## 什麼時候用

被要求檢查、稽核或健檢 manual 時，manual 比上次健檢長了一大截時，以及某一頁看起來過期或跟另一頁矛盾時，模型會自己叫它，你也可以直接叫。[`problem-router`](problem-router.md) 分流時遇到這幾種情況也會轉給它。

「manual 跟實作不一致」也是 [`closing-a-ticket`](closing-a-ticket.md) 的觸發條件。一張 ticket 剛做完、要看它動到的範圍時用那支，要掃整份 manual 時用這支。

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
- `check-links.py` 比對錨點的規則是在 Obsidian 1.15.1 裡實際點連結量到的，不是照文件推的，所以 Obsidian 改版時要重測，只讀文件看不出來。量到的結果存成 `tests/obsidian_anchors.json`，每個案例是一頁 markdown 加上哪些連結點得到，哪些點不到，檔頭的 `how` 寫怎麼量。`AnchorTests` 拿它逐項對照腳本，重測跑 `measure_anchors.mjs` (見下面 HTML 區塊那條)，它直接寫出這個檔案，測試紅在哪裡就是 Obsidian 改了哪裡
- `check-links.py` 判斷哪些文字是行內 code 的規則也是在 Obsidian 1.15.1 裡量到的，結果存成 `tests/obsidian_inline_code.json`，用法同 `obsidian_anchors.json`，規則本身寫在 `strip_code` 與 `code_spans` 的 docstring。重測跑 `tests/problem-router/linting-a-manual/` 的 `measure_inline_code.mjs`，它在 Xvfb 裡開一個獨立 profile 的 Obsidian，對每一頁讀 `metadataCache`、讀閱讀模式的連結並點一次，三者不一致就停下來，量完直接寫出那個檔案，不動平常用的 Obsidian。反引號長度不一致時的收尾規則是從量到的案例歸納出來的，所以 Obsidian 改版後測試紅在那幾個案例，就是它改了這條
- HTML 區塊裡 Markdown 不被讀，所以區塊裡的連結不算，而 `<pre>` 這類到結尾標籤才結束的區塊會跨過空行。腳本的開頭與結束條件照 CommonMark 的七種，而量到的 Obsidian 有兩處不同，腳本還沒有跟上：幾個標籤的算法 (例如 `<hgroup>` 能打斷段落，而 `<textarea>` 的區塊遇到空行就結束，不等結尾標籤)，以及只有空格或 tab 的行 (Obsidian 不當成空行，所以區塊不在那裡結束)。量到這兩處的頁面在 `doc-formats` 的測試裡，見 [`reading-obsidian-markdown` 的維護注意](../doc-formats/reading-obsidian-markdown.md#維護注意)。HTML 區塊在引用與清單項目裡也成立，細節與 CommonMark 不完全一樣，所以都是量的：單獨一行的標籤不能打斷同一個容器裡的段落，新的清單項目結束上一個項目裡的區塊，而引用裡的區塊被沒有 `>` 的下一行打斷時 Obsidian 仍算在區塊裡。這些也是量到的，Obsidian 改版後測試紅在 `html-` 開頭的案例，就是它改了
- HTML 區塊裡的標題與 block id 不是錨點，`PageReader` 也不收，量到的案例是 `obsidian_anchors.json` 裡 `html-` 開頭的那些。例外是 `<div>` 或 `<pre>` 的下一行是 `---` 或 `===` 時，Obsidian 仍把它收成標題 (標題文字是標籤名)，腳本照做。重測錨點跑 `tests/problem-router/linting-a-manual/` 的 `measure_anchors.mjs`，它先把檔案裡原有的案例用同樣的量法再量一次，結果不同會印出 `changed:`，所以量法本身有驗證。量測用的 Obsidian 啟動寫在 `tests/obsidian_harness.mjs`，跟 `doc-formats` 的 `measure_headings.mjs` 共用，改它時三支量測腳本都要重跑一次。單獨一行的 `>` 結束 `<!FOO` 這類宣告區塊的寫法沒有處理，因為腳本把它當成引用符號
- 行尾的 `^id` 只在它所屬區塊的最後一行才算，所以後面還有同一個段落、引用或清單項目的續行 (含 lazy 續行) 時，前面的 id 不收，下一行是分隔線、`$$` 數學區塊、fence、引用或新的清單項目時照收。`PageReader` 在 `_read_text` 裡把前面的 id 收回來，案例是 `obsidian_anchors.json` 裡 `block-id-` 開頭的那些，Obsidian 改版後測試紅在它們，就是它改了這條。`^id` 單獨一行、下一行緊接不能打斷段落的標籤 (`</custom-tag>`) 時 Obsidian 當成同一段，腳本仍然收那個 id，罕見所以沒有處理
- 哪些行算標題的規則，在 `doc-formats` 的 `md-outline.py` 還有一份，改其中一邊要看另一邊。測試怎麼比對兩份，以及修好 `check-links.py` 讀錯的頁面之後要做什麼，見 [`reading-obsidian-markdown` 的維護注意](../doc-formats/reading-obsidian-markdown.md#維護注意)
- `fence_lines` 決定什麼算 fence，連結的檢查與錨點的收集共用它，規則寫在它的 docstring，案例是同一份檔案裡 `fence-` 開頭的那些，所以 Obsidian 改版後測試紅在那幾個案例，就是它改了 fence 的規則
- 檔案的 `gaps` 放腳本與 Obsidian 不一樣、而且還沒打算處理的頁面，目前是 `fence-` 開頭的六個：縮排 4 格或 tab 的 fence 與縮排 4 格的結尾行 (Obsidian 不當 fence)，以及引用與清單項目裡的 fence (Obsidian 當 fence，腳本不認)。它們同一個原因，`fence_lines` 不認容器，只收緊縮排的話，清單項目底下縮排的 fence 會跟著不是 fence，所以要讓它認容器才修得好。`test_the_known_gaps_are_still_gaps` 檢查放進去的案例仍然有差異，缺口被修好時它會紅，那時把案例從 `gaps` 搬到 `cases`
- 比對錨點的規則比 `doc-formats` 的 [`writing-obsidian-markdown`](../doc-formats/writing-obsidian-markdown.md#維護注意) 教的寫法 (標題照原文、只把空白 percent-encode) 寬鬆，因為腳本是擋壞連結，而那份是教人怎麼寫才耐改標題。兩邊的結論要一致，改其中一邊要看另一邊
- `check-links.py` 缺 PyMuPDF 時的 `uv` 退路，跟 `doc-formats` 的 `pdf-rect.py` 與 `check-drawio-overlap.py` 是同一套寫法的副本，見 [doc-formats 的維護注意](../doc-formats/index.md#維護注意)
- `check-links.py` 的旗標名稱 (`--scope`、`--orphan-exempt`、`--no-link-to`、`--ignore`) 是 repo 的 `docs/agents/manual.md` 記值的鍵，`setup-problem-router` 的 Step 5 與 `upgrade-problem-router` 的 `migrations.md` 0.4.1〈lint 指令只寫旗標的值〉照它們寫，改旗標名稱時，已經設定過的 repo 要有遷移項目跟上
- 改了 `check-links.py` 之後跑 `python3 -m unittest discover -s tests`，測試在 `tests/problem-router/linting-a-manual/test_check_links.py`

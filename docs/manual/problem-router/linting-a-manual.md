# linting-a-manual

## 觸發條件

被要求檢查、稽核或健檢 manual 或文件時，manual 比上次健檢長了一大截時，以及某一頁看起來過期或跟另一頁矛盾時。

## 做什麼

它先讀 repo 自己的 manual 規則 (通常是 `docs/README.md` 與 `docs/agents/manual.md`)，判準以那兩份為準，兩份都找不到時才用 skill 裡寫的通用預設。接著做四組檢查，其中寫一頁時就守得住的規則寫在 `page-rules.md`，寫 manual 的人也照它寫：

- **擺放**：頁面過長、孤兒頁、缺代表資料夾的頁、同一個定義寫在兩頁、內容放錯層級
- **內容**：frontmatter、宣稱有沒有來源、骨架合不合、殘留的未完成標記、該有頁卻沒有
- **漂移**：反向連結、斷連結、跟 ADR、spike 或程式碼不一致
- **可讀性**：以第一次讀的人的眼光逐條套用 `readability.md`，例如術語在第一次出現時有沒有交代、清單前有沒有說項目之間的關係

連結的部分交給 `check-links.py` 算，不用眼睛掃。它檢查斷連結、孤兒頁和反向連結，旗標的值來自 repo 的 manual 規則。

findings 分三桶，不靜默改寫 manual。純機械的直接修，動到內容或結構的列出兩邊理由給人選，要補內容的開成 ticket。報告最後寫出掃了幾頁、三桶各幾筆。

## 依賴

- **Python 3**：跑 `check-links.py`，只用標準函式庫
- **PyMuPDF**：manual 有 `#page=` 連結時才需要，用來檢查頁碼有沒有超出 PDF 的頁數。沒裝，或裝的版本舊到只能用 `fitz` 這個名字 import 時，腳本會自己用 `uv` 帶上新版，PyMuPDF 只進 uv 的快取，不會變成 repo 的依賴。所以沒有可用的 PyMuPDF 時才需要 `uv`，第一次下載時還需要網路

## 升級注意

`page-rules.md` 與 `readability.md` 同時是寫 manual 的規則和 lint 的判準，[`problem-router`](problem-router.md) 寫 manual 時也照它們寫。改它們等於同時改了寫法與檢查標準，兩邊不用另外同步。

## 與其他 skill、plugin 的關係

- [`problem-router`](problem-router.md) 在「manual 長大了一截」時把工作分給它
- [`setup-problem-router`](setup-problem-router.md) 第 5 步問出的答案，就是它要用的未完成標記字串與連結檢查的旗標值
- 和 [`closing-a-plan`](closing-a-plan.md) 不重疊，因為 `closing-a-plan` 只看一份 plan 動到的範圍
- `check-links.py` 認的錨點是 Obsidian 的寫法 (標題原文)，跟 `doc-formats` 的 [`writing-obsidian-markdown`](../doc-formats/writing-obsidian-markdown.md) 一致
- `check-links.py` 缺 PyMuPDF 時的 `uv` 退路，跟 `writing-obsidian-markdown` 的 `pdf-rect.py` 是複製的兩份，見[它的升級注意](../doc-formats/writing-obsidian-markdown.md#升級注意)

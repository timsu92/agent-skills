---
name: linting-a-manual
description: Health-checks a manual - placement, frontmatter, unsupported claims, drift against ADRs, measured results and the code, and readability for a first-time reader. Use when asked to lint, audit or health-check the manual or docs, when the manual has grown a lot since the last pass, and when a page looks stale or contradicts another.
---

# Linting a Manual

manual 會腐爛，不是因為有人寫錯，是因為它周圍的東西一直在變：規範改版、實測推翻結論、程式碼改名、ADR 被 superseded。每一次都只讓一兩頁失真，累積起來就沒人敢信。

這支是**定期健檢**，掃整份 manual。`problem-router:closing-a-ticket` 只看一張 ticket 動到的範圍，兩支不重疊。

## 先讀 repo 的規則

manual 的擺放規則、頁型與骨架、frontmatter 欄位定義，住在這個 repo 自己的文件裡（通常是 `docs/README.md` 與 `docs/agents/manual.md`）。**先讀它們，這支 skill 只提供檢查的動作，判準以那兩份為準。**

找不到那兩份時，用這裡與 [page-rules.md](page-rules.md) 寫的通用預設。

## 範圍

預設掃全部。manual 大到一次掃不完時，按上層資料夾分批，每批跑完整四組檢查再換下一批——不要用「每組檢查掃全部」的順序，那會讓同一頁被讀四次。

## 四組檢查

每組檢查分成兩部分。寫一頁時就守得住的規則寫在 [page-rules.md](page-rules.md)，寫 manual 的人也照它寫，lint 時逐頁對照。下面的表只列要掃過整份 manual 才看得出來的項目。

### 一、擺放

逐頁對照 [page-rules.md](page-rules.md#擺放) 的〈擺放〉，再查下面這幾項。

| 檢查 | 怎麼判 |
|---|---|
| 孤兒頁 | 沒有任何 inbound link。暫存區（`inbox/` 之類）豁免。見[連結](#連結) |
| 缺 folder note | 每個資料夾要有代表這一層的那一頁 |
| 資料夾只有一個實質子項 | 拆解沒有真的發生，該併回上層 |

### 二、內容

逐頁對照 [page-rules.md](page-rules.md#內容) 的〈內容〉，再查下面這幾項。

| 檢查 | 怎麼判 |
|---|---|
| tag 失控 | 三種都算：兩個 tag 是同義詞、tag 只是在重複資料夾階層、某個 tag 全 manual 只出現一次。表達生命週期的 tag 是第四種，判準在 page-rules.md 的〈未完成的地方標在內文〉，這裡不重複記 |
| 該有頁卻沒有 | 一個名詞被三頁以上提到、每次都要當場解釋一遍 |

### 三、漂移

這組是工程 repo 才有的軸，因為 manual 的周圍有凍結文件與會動的程式碼。逐頁對照 [page-rules.md](page-rules.md#漂移) 的〈漂移〉，其中斷連結與反向連結用腳本算，見[連結](#連結)。

### 四、可讀性

以第一次讀、從頁首往下讀的人的眼光，逐頁逐條套用 [readability.md](readability.md) 的規則：術語、公式、列舉、標題層級、標題與內文、指令、叫法、數據來源。

這組只能整頁讀過才判得出來，所以不要用 grep 代替閱讀。findings 多半進第 2 桶，因為改寫會動到內容。例外有兩種：`GLOSSARY.md` 已經定案的叫法可以直接統一，進第 1 桶，而要查來源才補得出的數據出處進第 3 桶。

## 連結

連結是四組檢查裡唯一**算得出來**的部分，別用眼睛掃：

`<skill-dir>` 是這份 SKILL.md 所在的目錄。

```bash
python3 <skill-dir>/check-links.py <vault 根目錄> \
  --ignore '.problem-router/*' --ignore '<唯讀區>/*' \
  --scope <manual 的資料夾> \
  --orphan-exempt '<入口頁>' \
  --no-link-to '<manual 不該指向的目標>'
```

`--scope` 沒給時只查斷連結，不查孤兒頁與反向連結——後兩者需要知道「哪些頁算 manual」。`--no-link-to` 收正規表示式，比對連結目標的原文，可重複。

`.problem-router/*` 每個 repo 都加，因為主 checkout 的那個資料夾放的是別的 skill 的工作紀錄，沒略過的話會報出裡面的斷連結，裡面指到 manual 的連結也會讓孤兒頁不被報出來。

**其他的值一律來自 repo 自己的規則**（通常在 `docs/agents/manual.md`，舊的 repo 可能在 `docs/README.md`）。值寫成一條產生它的指令時（例如從 `.gitmodules` 取出每個 submodule 的 path），先跑那條指令再把結果當成旗標的值，不要用這裡的示範當預設——哪些區域唯讀、manual 不該指向什麼，每個 repo 不一樣，腳本本身不認得任何 repo。

腳本會跳過 fenced code block 與行內 code，所以示範用的連結、bash 的 `[ -z "$x" ]`、C++ 的 `[[nodiscard]]` 都不會被誤判。

`#page=` 的範圍檢查需要 PyMuPDF。沒裝，或裝的版本舊到只能用 `fitz` 這個名字 import 時，腳本會用 `uv run --no-project --with 'pymupdf>=1.24.3'` 以同一個 Python 重新執行自己，PyMuPDF 只進 uv 的快取，不會變成 repo 的依賴。找不到 `uv`，或 uv 拿不到 PyMuPDF（例如沒有網路）時，腳本才停下來，結束碼是 3（有 finding 是 1，參數錯誤是 2），這時照訊息問使用者要怎麼取得 PyMuPDF。PDF 打不開時腳本不會停，而是列成一筆 finding。

### 什麼算斷連結

**包含但不限於**：

| 形態 | 典型成因 |
|---|---|
| 目標檔案不存在 | 相對路徑的 `../` 數錯、檔案改名或搬家、連到還沒寫的頁 |
| 連到資料夾而不是它的 folder note | 以為 `[X](x/)` 會落在 `x/x.md` |
| 標題錨點不存在 | **Obsidian 的錨點是標題原文（只把空白 percent-encode），不是 GitHub 的小寫連字號 slug**——`#Match%20可以比對什麼` 對，`#match-可以比對什麼` 在 Obsidian 是死的 |
| 標題錨點失效 | 標題被改字，而連結沒跟著改。只差大小寫或標點的連結 Obsidian 照樣解得開，`check-links.py` 也不報，所以那不算失效。標題是照原文比的，`**`、反引號只是標點，所以連到渲染後的文字 (`#The boldx idea` 對 `## The **bold**x idea`) 是死的 |
| block reference `#^id` 不存在 | 被指的那一段被改寫或刪掉，尾巴的 `^id` 跟著消失。code block、表格、引用這類區塊的 `^id` 寫在區塊後面獨立的一行，不在行尾，`check-links.py` 兩種寫法都認，id 不分大小寫。同一個區塊有好幾個 id 時只有最後寫的活著，id 後面有空白也不算 |
| PDF 嵌入的檔案不存在 | **只寫檔名沒寫路徑**——vault 裡多一份同名 PDF 就會指到錯的那份，而且不會報錯 |
| PDF 嵌入的 `#page=` 超出頁數 | 換了一版 PDF、或頁碼用了文件內的印刷頁碼而不是 PDF 的實際頁次 |
| 附件不存在 | `obsidian_attachment/` 底下的圖、`.drawio`、`.excalidraw.md` 沒跟著頁面一起搬 |
| 空的目標 | `[說明]()` |
| 站台絕對路徑 | `/docs/x.md` 這種從網站複製來的連結，在 vault 裡永遠解不開 |

前四項佔絕大多數，而**錨點那兩項是唯一會靜默失敗的**：Obsidian 不會標紅，GitHub 也照樣渲染成一個連結，只是點下去不動。

## findings 怎麼處理

分三桶，**不要靜默改寫 manual**：

1. **直接修** —— 純機械、沒有判斷空間的：補 frontmatter 欄位、修斷連結、更新 `updated`（只在內容真的變了而日期沒跟上時）、補上缺的反向連結。修完在報告裡列出改了哪些。
2. **要人裁決** —— 動到內容或結構的：拆頁、搬層、刪重複定義、與 ADR 矛盾該以誰為準。**兩邊都呈現**，說明各自的理由，讓人選。
3. **開成 ticket** —— 要補的內容，包含殘留的未完成標記，每一筆都進這一桶。lint 發現「這個概念缺一頁」時**不要當場把它寫出來**：寫那頁要讀一手來源，那是 ingest 的工作。記成 ticket 或進 map 的未決清單。

lint 途中冒出來的新問題（「這裡的行為在規範裡查得到嗎」「這兩份 TR 版本差在哪」）也進第 3 桶。這是 lint 最有價值的副產物之一，不要丟掉。

## 完成判準

- 每一頁都被四組檢查各掃過一次，而且說得出頁數。
- 每一則 finding 都落進三個桶其中一個，沒有懸空的。
- 第 1 桶的修改已經套用，並且逐條列出。
- 第 3 桶的每一項都已經有 ticket 編號或已寫進未決清單。
- 報告最後給出這次掃到的頁數、三個桶各幾筆。掃了零筆 finding 也要說「掃了 N 頁，零筆」——那跟沒掃是兩回事。

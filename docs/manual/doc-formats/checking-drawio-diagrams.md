# checking-drawio-diagrams

## 觸發條件

直接改 `.drawio` 檔的 XML (例如透過 drawio MCP) 而看不到渲染結果時，包括檢查標籤有沒有重疊、連接線有沒有變成折線，以及動筆前決定一張圖要用哪幾種畫法表達哪幾種意思。

## 做什麼

drawio MCP 沒有輸出圖片的工具，多數環境也沒有 drawio CLI，而標籤疊在一起、連接線繞成折線這類錯誤在 XML 裡完全合法，所以 agent 改完圖看不到錯在哪。這支 skill 用兩種方式驗證，再加上幾條從一開始就避開這些錯誤的畫法。

### 驗證

重疊檢查每次改完都要跑，渲染預覽只在環境允許時才跑：

- **重疊檢查**：`check-drawio-overlap.py` 用字型的實際寬度算出每個標籤的外框，兩兩比對，同時列出字級小於 15 的元素。算法刻意偏向多報，所以結果是 0 筆重疊時可以當真，有報出重疊時偶爾是擦邊的誤報
- **渲染預覽**：Obsidian vault 裝了 drawio-editor 外掛時，外掛裡帶著 draw.io 的網頁版 viewer。`render-drawio.py --serve` 把圖塞進這個 viewer，在本機開一個網頁，agent 再用 Playwright MCP 開網頁截圖來看。腳本找不到 viewer 時，會分開報「不是 vault」與「是 vault 但沒裝外掛」兩種原因，這時重疊檢查就是唯一的驗證

### 畫法

下面幾條規則各自避開一種常見的錯誤：

- **字級**：每個有文字的元素都明寫 `fontSize=18`，放不下時先放大框，最低 15。沒寫字級的元素會用 draw.io 預設的 12，圖縮到筆記頁寬之後讀不清楚。畫布寬度也盡量不超過 1000 px，理由相同
- **連接線**：水平或垂直的線兩端座標要相同。線接在形狀上時 draw.io 會自己挑連接點，兩個形狀沒對齊就會繞成折線，所以構圖定了之後用絕對座標畫線最可靠
- **交叉**：好幾條線免不了交叉時，用 draw.io 的跳線 (`jumpStyle`) 讓交叉處畫成一個小拱，不手動把線凹成繞路的折線
- **語意**：先決定一張圖有幾種意思，每種意思配一種畫法，並把圖例畫進圖裡。一則訊息帶著好幾種內容時，仍然只畫一條線，在線下加幾行小字分別說明

## 依賴

- **Python 3**：跑兩支腳本。`render-drawio.py` 只用標準函式庫
- **兩個字型**：重疊檢查用 DejaVu Sans 與 Droid Sans Fallback 量字寬，依序在 Debian/Ubuntu 與 Alpine 的安裝位置找。找不到或讀不出來時，腳本以 exit code 3 停下，什麼都沒檢查，並依 `/etc/os-release` 印出要以 root 執行的安裝指令 (Debian/Ubuntu 是 `apt install fonts-dejavu-core fonts-droid-fallback`，Alpine 是 `apk add font-dejavu font-droid-nonlatin`)，字型檔讀不出來時則印出重裝的指令 (`apt install --reinstall …`、`apk fix …`)。它不改用每個字固定寬度的估計，因為那種估計會少算英文字串的寬度而漏報重疊。裝字型要 root，所以由 agent 轉給使用者去裝
- **Pillow**：用來讀字型檔。這個 Python 沒裝 Pillow，或裝的版本舊到沒有量字寬的 `getlength`，或編譯時沒帶讀字型用的 FreeType 時，腳本會自己用 `uv` 帶上新版重跑，Pillow 只進 uv 的快取。所以沒有可用的 Pillow 時才需要 `uv`，第一次下載時還需要網路。沒有 `uv`、`uv` 抓不到，或重跑之後仍然 import 不到時，同樣以 exit code 3 停下
- **drawio-editor 外掛與 Playwright MCP**：只有渲染預覽需要。vault 沒裝外掛時，可以用 `--viewer` 指到別處的同一支 `viewer-static.min.js`。Playwright MCP 連不上瀏覽器時，腳本產生的 `index.html` 也可以直接用瀏覽器開

## 升級注意

- `render-drawio.py` 寫死了 viewer 在外掛裡的位置 (`.obsidian/plugins/drawio-editor/webapp/js/viewer-static.min.js`)。drawio-editor 改了檔案配置時，腳本會誤報成沒裝外掛
- 最低字級同時寫在 `check-drawio-overlap.py` 的 `MIN_FONT_SIZE` 與 SKILL.md 裡，改一邊要改另一邊
- `check-drawio-overlap.py` 缺 Pillow 時的 `uv` 退路有別的副本，改它時見 [doc-formats 的升級注意](index.md#升級注意)。缺字型、缺 Pillow 與判斷重疊的行為由 `tests/doc-formats/checking-drawio-diagrams/test_check_drawio_overlap.py` 檢查，但測試用的是假字型，量出來的寬度跟 draw.io 實際渲染差多少沒有測試
- `render-drawio.py` 沒有單元測試，改了之後要拿實際的 `.drawio` 檔跑一次

## 與其他 skill、plugin 的關係

- [`writing-obsidian-markdown`](writing-obsidian-markdown.md) 在 vault 裡要畫示意圖時，會改畫 `.drawio` 並叫這支驗證
- `anatomy` 也畫示意圖，但畫的是立體 SVG，觸發條件不重疊，見 [anatomy 的關係一節](../anatomy/index.md#與其他%20skill、plugin%20的關係)

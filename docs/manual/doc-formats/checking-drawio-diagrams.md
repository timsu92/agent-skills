# checking-drawio-diagrams

## 什麼時候用

agent 直接改 `.drawio` 的 XML 而看不到渲染結果時自動觸發，不需要人打指令。

[`writing-obsidian-markdown`](writing-obsidian-markdown.md) 在 vault 裡要畫示意圖時會叫它。[`anatomy`](../anatomy/index.md#什麼時候用) 也畫示意圖，但畫的是立體 SVG 而不是 `.drawio`，所以兩者的觸發條件不重疊。

## 會動到什麼

- `check-drawio-overlap.py` 只讀 `.drawio`，不改檔案，有重疊或字級太小時 exit code 為 1，缺字型或缺 Pillow 時為 3
- 缺 Pillow 時 `check-drawio-overlap.py` 用 `uv` 重跑自己，Pillow 只進 uv 的快取
- `render-drawio.py` 在系統暫存目錄寫一個資料夾，放 `index.html` 與 viewer 的副本，不寫進 repo
- `render-drawio.py --serve` 在 127.0.0.1 開一個本機 server，會一直跑到被中止

## 需要什麼

- **Python 3**：跑兩支腳本，`render-drawio.py` 只用標準函式庫
- **字型**：DejaVu Sans 與 Droid Sans Fallback，缺了時腳本停下並印出要以 root 執行的安裝指令，agent 轉給使用者去裝
- **Pillow**：沒有可用的就靠 `uv` 帶上，所以要有 `uv`，第一次還要網路
- **drawio-editor 外掛與 Playwright MCP**：只有渲染預覽需要。沒有外掛時可用 `--viewer` 指到別處的 `viewer-static.min.js`，Playwright MCP 連不上時可以直接用瀏覽器開 `index.html`

## 維護注意

- **viewer 路徑**：`render-drawio.py` 寫死了 viewer 在外掛裡的位置 (`.obsidian/plugins/drawio-editor/webapp/js/viewer-static.min.js`)。drawio-editor 改了檔案配置時，腳本會誤報成沒裝外掛。`writing-obsidian-markdown` 的 `SKILL.md` 也寫了同一個外掛位置
- **最低字級**：寫在 `check-drawio-overlap.py` 的 `MIN_FONT_SIZE` 與 `SKILL.md` 兩處，改一邊要改另一邊
- **uv 退路**：`check-drawio-overlap.py` 的 `uv` 退路另有兩份副本，見 [plugin 的維護注意](index.md#維護注意)
- **字型與發行版**：`check-drawio-overlap.py` 的字型搜尋路徑 (`LATIN_FONTS`、`CJK_FONTS`) 只涵蓋 Debian/Ubuntu 與 Alpine 的位置，安裝指令依 `/etc/os-release` 的 `ID`、`ID_LIKE` 對照 `DISTRO_FAMILY` 挑。要支援別的發行版時，兩個表都要補
- **測試範圍**：`tests/doc-formats/checking-drawio-diagrams/test_check_drawio_overlap.py` 檢查缺字型、缺 Pillow 與重疊判斷，但用的是假字型，所以量出來的寬度跟 draw.io 實際渲染差多少沒有測試。`render-drawio.py` 沒有單元測試，改了之後要拿實際的 `.drawio` 檔跑一次

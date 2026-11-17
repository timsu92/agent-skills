---
name: checking-drawio-diagrams
description: Use when editing a .drawio file's XML directly (e.g. via a drawio MCP) with no way to see the rendered result — checking for overlapping labels, connectors that bent into polylines, or deciding a diagram's visual vocabulary before drawing it
---

# Checking Drawio Diagrams

## Overview

drawio MCP 沒有輸出圖片的工具，多數環境也沒裝 drawio CLI。標籤疊在一起、連接線變成折線，這些排版錯誤在 XML 裡完全合法——MCP 不會抱怨，你也看不到。**每次寫完或改完 `.drawio`，都要用算的來驗證，不能只憑座標算得對不對的印象。**

## 重疊檢查

`<skill-dir>` 是這份 SKILL.md 所在的目錄。

```bash
python3 <skill-dir>/check-drawio-overlap.py <file.drawio> [...]
```

把每個標籤的外框算出來兩兩比對，回傳碼 1 代表有重疊或字級太小（見下一節）。寬度用真實字型度量（Pillow ＋ DejaVu Sans／Droid Sans Fallback），不是 em 估計——em 估計對 CJK 只差 2%，但純英文字串會少算 16%，而少算正是會漏報的方向。

**這仍是估計，不是像素級精確**，而且是刻意往「寧可多報」的方向偏：量測用的 DejaVu Sans 字身比 drawio 實際渲染的字型略寬，重疊面積小於兩者較小外框的 4% 也不算數（擦邊，當作估算誤差內）。所以「0 overlap」可以當真，「有 overlap」偶爾會是灰色地帶的擦邊——真的要百分之百確定時，才需要走下面的 render 預覽。

同一支腳本也檢查字級，輸出裡的 `SMALL FONT` 就是字級問題。

**腳本缺東西時不會拿估計將就。** 找不到 DejaVu Sans 或 Droid Sans Fallback，或字型檔讀不出來時，它以回傳碼 3 停下，什麼都沒檢查，並印出這台機器要以 root 跑的安裝指令（Debian／Ubuntu 用 `apt`，Alpine 用 `apk`）。裝字型要 root，所以把指令轉給人類，等他裝好再重跑。缺 Pillow（或 Pillow 沒有 FreeType）時，腳本會自己用 `uv run --no-project --with 'pillow>=8.0'` 在同一個 Python 上重跑，Pillow 只進 uv 的快取。找不到 uv、uv 拿不到 Pillow，或重跑之後仍然不能用時，同樣以 3 停下，這時照訊息問人類怎麼取得 Pillow。

## 字級預設 18，至少 15

**每個有文字的元素都明寫 `fontSize=18`**，包括邊上的標籤、圖例、註腳。框塞不下時先放大框，真的放不下才往下調，最低 15。圖嵌進筆記時會縮到頁寬，15 以下縮完就讀不清楚。沒寫 `fontSize` 的元素會套用 drawio 預設的 12，所以一定要明寫。值裡的 inline `font-size:…px` 也一樣。

字放大以後，框和間距也要跟著放大，改完重跑重疊檢查。

**畫布寬度盡量不超過 1000 px。** 畫布越寬，縮到頁寬後字就越小，前面放大的字級等於白費。位元欄位圖用每位元約 28 到 30 px，格寬正比於位元數。

## 想真的看一眼

**只有在目前這個 vault 裝了 drawio-editor plugin 時才走得通**——它自帶完整的 drawio webapp，裡面有 `js/viewer-static.min.js`，可以把圖渲染成網頁。

1. 在背景起預覽 server（它會一直跑到被中止），這次改過的檔案一次全部傳進去：

   ```bash
   python3 <skill-dir>/render-drawio.py <a.drawio> [<b.drawio> ...] --serve
   ```

   輸出第一行是 `index.html` 的路徑，第二行是 `http://127.0.0.1:<port>/index.html`。輸出資料夾預設開在系統暫存目錄，跟 repo 無關。
2. 用 playwright 的 `browser_navigate` 開那個 **http 網址**，再 `browser_take_screenshot`（`fullPage: true`）讀圖。playwright 只開 http(s) 網址，所以一律走 server。
3. 完成條件：**每個檔名標題底下都是畫出來的圖。** 框裡如果是一行 `Not a diagram file (…)` 或一片空白，代表 XML 本身壞了，回頭修 XML 再重跑。
4. 看完把背景的 server 關掉。

腳本會從第一個檔案所在目錄往上找最近的 `.obsidian` 目錄，再看它底下有沒有這顆 plugin。找不到分兩種情況，腳本會分開報：

- **這裡根本不是 Obsidian vault**（往上找不到 `.obsidian`）——這條路完全不適用，別去猜其他常見安裝位置，也別假設裝了 plugin。
- **是 vault，但沒裝這顆 plugin**——可以用 `--viewer <path>` 指到別處的同一支 `viewer-static.min.js`，否則就只能跳過這條路。

兩種都跳過時，重疊檢查就是唯一的驗證，照樣要跑。

playwright 仍要靠 host 上裝好的瀏覽器——連不起來時，把 `index.html` 的路徑報給人類，讓人自己開。頁面用相對路徑引用同資料夾裡的 viewer 副本，直接用瀏覽器打開檔案也看得到。

## 連接線不要變折線

**兩端的座標要完全相同**——水平線兩端同 `y`，垂直線兩端同 `x`。

問題的根源：把 `source`／`target` 接到形狀本身，drawio 會依兩個形狀的相對位置**自己動態挑連接點**（不是固定在某個百分比位置）。兩個形狀的中心沒有對齊在同一條水平／垂直線上時，挑出來的兩個點自然也不會對齊，於是 edge style 只好插入轉折點繞成折線——這不是隨機出錯，是預設行為本來就這樣設計的。

**最可靠的寫法是不接任何端點，直接給絕對座標**：

```xml
<mxCell id="m1" value="DHCP DISCOVER" style="html=1;endArrow=block;verticalAlign=bottom;" edge="1" parent="1">
  <mxGeometry relative="1" as="geometry">
    <mxPoint x="230" y="138" as="sourcePoint"/>
    <mxPoint x="460" y="138" as="targetPoint"/>
  </mxGeometry>
</mxCell>
```

這樣完全繞過「依形狀動態挑點」那段邏輯，兩端就是你寫的座標，保證對齊。代價是這條線不再跟著形狀移動——形狀之後如果搬動位置，線不會自己跟過去，要手動改。泳道圖的生命線也用同樣的絕對座標寫法。

**如果線需要跟著形狀移動**（形狀位置還會變、不想手動維護座標），替代寫法是仍然接 `source`／`target`，但用 `exitX`/`exitY`（起點形狀）和 `entryX`/`entryY`（終點形狀，都是 0～1 的相對位置）把連接點釘死，再加 `edgeStyle=none;` 讓 drawio 畫直線而不是繞路：

```
style="edgeStyle=none;exitX=1;exitY=0.5;entryX=0;entryY=0.5;"
```

這樣線會跟著形狀移動，但只有兩個形狀剛好對齊在同一條線上時才會是水平／垂直線；形狀之後被搬到不同高度，線就變成直的斜線（不會再折彎，但也不再水平）。兩種寫法選一種：**構圖底定、不會再搬動形狀**（本 repo 目前的圖大多如此）用絕對座標最省事；**形狀還會調整位置**才值得用固定連接點換取自動跟隨。

## 連接線交叉：跳線，不要手動繞路

**線與線盡量不要重疊**，但前一步驟有好幾個元件、後一步驟也有好幾個元件、彼此交叉連線時，重疊是必然的——硬要把每條都繞開，走向反而更難讀。這種情況不必手動凹成繞路的折線：**電路圖怎麼處理交叉線，drawio 原生就有同一招，叫跳線（line jump）**，設在要跳過去的那條線的 style 上：

```
style="edgeStyle=none;jumpStyle=arc;jumpSize=6;..."
```

`jumpStyle` 可選 `arc`／`gap`／`sharp`。跳線位置是 render 當下依實際路徑算出交叉點畫出來的，**不是你手動算座標插進去的轉折點**——形狀搬動、連接點換了，圖重畫時跳線位置會跟著重算，不必手動維護，這點跟上一節「連接線不要變折線」裡兩種寫法的取捨無關，兩種寫法上都能疊加跳線。

**限制**：
- 只認直線或正交路由；`curved=1` 的曲線邊拿不到跳線（官方明確回絕過這個 feature request），本檔案的線多半是 `edgeStyle=none` 或不設，不受影響。
- 沒有 diagram 全域設定，只認每條線自己的 style——想跳的線要一條一條加。
- 哪條線跳過哪條，由 z-order 決定：後面（前景）的線跳過前面（背景）的線。要指定哪條該跳，就把它的 `<mxCell>` 排到被跳過那條的後面，不是靠點選「移到最前」。

跳線位置是渲染當下算出來的幾何結果，重疊檢查腳本只量文字標籤，不會驗證跳線畫得對不對——要百分之百確定，走上面「想真的看一眼」那條 render 預覽路徑。

## 一種語意，一種畫法

同一個符號被拿來表達好幾件事，是最容易累積的毛病。箭頭上的 `→` 特別容易同時表示「接下來」「得到」「進入某狀態」。**先決定這張圖有哪幾種語意，每一種配一種畫法，並把圖例畫進圖裡。**

解釋性的文字（為什麼這樣排、代價是什麼）留在旁邊的 markdown，不要塞進圖裡——圖塞滿字就失去它相對於文字的唯一優勢。

## 一則訊息就畫一條線

規範上是一則訊息的東西，不要因為它裝了兩種內容就畫成兩條箭頭。**畫成兩條就等於宣稱線上有兩則訊息**，而那是會被讀者當真的事實陳述。一則訊息帶著好幾種內容時，畫一條線，底下掛好幾行小字說明各自是什麼。

## Common mistakes

- 改完 `.drawio` 沒跑重疊檢查，只憑座標算得對不對的印象。
- 沒寫 `fontSize`（吃預設的 12），或為了塞進框裡把字級調到 15 以下，而不是把框放大。
- 假設每個 vault 都裝了 drawio-editor plugin，沒讓 render 腳本找過就斷定看不到圖。
- 連接線接到 `source`/`target` 圖形上，兩端各自對齊到不同的連接點，變成折線。
- 多對多連接線交叉，手動凹成繞路折線，而不是設 `jumpStyle` 讓 drawio 自己算跳線。
- 一則訊息因為裝了兩種內容就畫成兩條箭頭。

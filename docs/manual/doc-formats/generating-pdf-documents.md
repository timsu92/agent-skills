# generating-pdf-documents

## 什麼時候用

agent 用程式產生 PDF 時自動觸發，不需要人打指令。它沒有腳本，只提供選工具的依據與排版問題的解法。

## 會動到什麼

這支 skill 本身沒有任何副作用，不會寫檔案或呼叫外部工具。

## 需要什麼

沒有固定需求，隨 agent 選的工具而定：Playwright 要 Node.js 與 Chromium，WeasyPrint 要系統的 libcairo 與 libpango，Python 套件一律靠 `uv`。

## 維護注意

`SKILL.md` 的 Tool Selection 表 (哪個工具停止維護、哪個需要什麼系統函式庫) 與 Playwright 範例是寫下當時的狀況，沒有自動檢查。各工具出新的大版本時，要人工回頭對一次。

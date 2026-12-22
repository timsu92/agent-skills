# writing-for-humans

## 什麼時候用

agent 要寫文件、報告、教材、簡報文字或影片旁白時自動觸發，不需要人打指令。有兩個時機：動筆前讀規則，以及稿子完成、要交給使用者之前審稿。

PR、issue、commit message 與寫給 agent 看的檔案不用它，因為各有自己的 skill。release 說明還沒決定歸誰管。

- **和 [`writing-obsidian-markdown`](writing-obsidian-markdown.md) 一起用**：那一支管 markdown 的語法，這一支管文字讀不讀得懂，在 vault 裡寫 wiki 時兩支都會觸發
- **和 `zyx:human-voice` 重疊**：兩支都管「聽起來像 AI 的句型」，因為這裡的部分規則取自它。裝了兩支時都可能觸發，說法一致，只有這一支會審稿

## 會動到什麼

- 審稿時直接改寫稿子，原稿在審稿期間被改過、或模型改到不能改的部分時不寫回
- 稿子的內容會送到 OpenAI (Codex) 或 Google (agy)，一起送出的還有使用者 `CLAUDE.md` 裡〈寫作〉與〈寫文件〉開頭的兩節
- 花掉 Codex 或 agy 的用量，一次審稿最多三輪
- 沒有寫回、或 Codex 與 agy 都不能用時，系統的暫存資料夾裡會留下 `review-draft-` 開頭的資料夾

## 需要什麼

- **Python 3**：只用標準函式庫
- **Codex CLI (`codex`) 或 Antigravity CLI (`agy`)**：已經登入。缺一個就都用另一個，兩個都不能用時由 agent 派跑 Sonnet 的 subagent 審
- **`writing-obsidian-markdown` 的 `md-outline.py`**：在同一個 plugin 裡，一起安裝

## 維護注意

- **使用者的規則不複製**：`review-draft.py` 每次執行才讀 `CLAUDE.md` 裡標題以「寫作」「寫文件」開頭的兩節 (`OWN_RULES`)。那兩節改了標題的開頭，審稿就會少了它們，而且不會報錯
- **`rules.md` 有兩個讀者**：寫稿的 agent 動筆前讀它，審稿的模型也拿到全文。每條規則都要留例子，因為只有規則時模型抓不到對應的問題
- **進過例子的稿子不能再拿來驗收**：`rules.md` 會整份交給審稿的模型，等於附上答案。`CLAUDE.md` 的例子也一樣，驗收時用 `CLAUDE_CONFIG_DIR` 指到一份拿掉相關例子的複本。用過的有課程 repo `Item9-design-note.md` 的 9.1、9.2 與 9.3 節
- **目錄產生器**：審稿腳本直接載入 [`writing-obsidian-markdown`](writing-obsidian-markdown.md#維護注意) 的 `md-outline.py`，兩支 skill 共用一份，改它時兩邊的測試都要跑
- **回報的格式**：腳本靠回報裡有沒有「交回作者」(`REPORT_MARK`) 判斷模型真的審了，所以改 `review-prompt.md` 的格式時要一起改 `review-draft.py`
- **依賴 Codex CLI 的地方**：`codex exec` 從標準輸入讀提示詞 (`-`)，以及 `-s workspace-write`、`--skip-git-repo-check`、`--ephemeral`、`-o`。sandbox 起不來時 Codex 仍以結束碼 0 結束，腳本靠 stderr 裡 `bwrap:` 開頭的行認出來，改用 agy。這裡不像 `problem-router` 那樣關掉 sandbox 重跑，因為還有別的審稿者可以換
- **依賴 agy 的地方**：`-p`、`--mode accept-edits`、`--model` 與 `--settings` 裡的 `permissions.deny`。模型名稱寫死在 `AGY_MODEL`，因為 agy 預設用的是上次在介面裡選的那個。那個模型下架時 agy 會失敗，每一輪都變成 Codex，要看 stderr 才會發現
- **驗證**：改了腳本之後跑 `python3 -m unittest discover -s tests`，測試用假的 `codex` 與 `agy`，所以兩個 CLI 改版時不會紅。改了 `rules.md`、`review-prompt.md` 或換模型時，拿一份沒進過例子的舊稿實際審一次，對照使用者當時要求的修改。改了 description 時，照[測試 skill 的行為](../testing-skills.md)開一個 session 只叫它寫文件，看它動筆前與交稿前會不會自己用

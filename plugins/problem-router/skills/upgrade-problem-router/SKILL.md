---
name: upgrade-problem-router
disable-model-invocation: true
description: problem-router 更新之後，把 repo 裡照舊版設定的 docs/agents/ 更新到目前安裝的版本。
---

# Upgrade Problem Router

`problem-router:setup-problem-router` 從零把 repo 設定到它當時的版本。problem-router 之後的變更有些需要 repo 這邊配合，例如 `docs/agents/manual.md` 裡的指令要換寫法。這支把一個已經設定過的 repo 帶到現在的版本。

每個遷移項目寫成兩部分，也就是怎麼偵測，以及偵測到之後要改什麼。版本記錄決定要看哪幾項，偵測決定那一項要不要改，因為 repo 可能已經被人手改過，版本記錄只代表上次設定或升級時的狀態。

## Step 1：查版本

- **現在的版本**：這支 skill 所屬 plugin 的版本，讀法見 `problem-router:setup-problem-router` 的 Step 4
- **repo 的版本**：`docs/agents/workflow.md` 的版本記錄，格式見 `problem-router:setup-problem-router` 的 Step 4。沒有版本記錄代表它是在有版本記錄之前設定的，下面每一項都要偵測

兩個版本相同就告訴使用者不用升級，到此結束。repo 記的版本比現在的版本新時，代表這台機器裝的 problem-router 比較舊，請使用者先更新 plugin，不要把版本記錄改低。`docs/agents/workflow.md` 根本不存在時，這個 repo 還沒設定過，請使用者改跑 `/problem-router:setup-problem-router`。

**Step 1 完成的判準**：兩個版本都確定了，或已經告訴使用者為什麼到此結束。

## Step 2：偵測

對 repo 的版本之後、到現在版本為止的每個遷移項目，照它的「偵測」檢查。偵測時可以讀 manual 本身，例如找 `#page=` 連結，但要改的只有 `docs/agents/`、`CLAUDE.md`、`AGENTS.md` 這些會持續修訂的檔案。spec、plan、spike、ADR 是凍結的文件，裡面的舊寫法是歷史紀錄，不改。偵測條件提到的指令或段落在 repo 裡根本不存在時，算沒命中，因為沒有東西要改。

把結果列成一張表給使用者看，每一項寫：命中或沒命中、命中的檔案與行號、打算怎麼改。需要使用者決定的項目 (例如要不要裝某個套件) 在這裡問。

**Step 2 完成的判準**：區間內每一項都有命中或沒命中的結論，需要決定的都有使用者的答案。

## Step 3：修改

使用者同意後，照表修改命中的項目，再把 `docs/agents/workflow.md` 的版本記錄改成現在的版本，沒有版本記錄就照 `problem-router:setup-problem-router` Step 4 的格式補上。

**Step 3 完成的判準**：表上每個命中的項目都改了，版本記錄是現在的版本。

## Step 4：回報

列出改了哪些檔案、哪些項目沒命中而跳過，以及更新後的版本記錄。改動要不要 commit、怎麼 commit，照 `docs/agents/workflow.md` 的慣例，由使用者決定。

## 遷移項目

依版本由舊到新排。repo 的版本早於某一項的版本 (或沒有版本記錄) 時，那一項的每個部分都要偵測。

### 0.2.0：有版本記錄以前設定的 repo

這一項收齊了到 0.2.0 為止所有需要 repo 配合的變更，每個部分各自偵測、各自修改。

#### 指令不寫 skill 的安裝路徑

plugin 的安裝路徑帶版本號，升版之後就失效，換成 Codex 也不在同一個位置。

- **偵測**：`docs/agents/*.md`、`CLAUDE.md`、`AGENTS.md` 裡有指向 skill 檔案的路徑，也就是家目錄底下的 `.claude/skills/<skill>/`、`.claude/plugins/cache/`、`.codex/plugins/cache/`，用 `~`、`$HOME` 開頭或展開成絕對路徑的都算
- **改法**：改成用 skill 稱呼檔案，例如「`problem-router:linting-a-manual` 的 `check-links.py`」，旗標與參數照舊保留

#### `check-links.py` 缺 PyMuPDF 時會停下來

manual 有 `#page=` 連結而沒裝 PyMuPDF 時，`check-links.py` 會停下來 (結束碼 3)，要先決定這個 repo 檢不檢查頁碼。

- **偵測**：manual 裡有 `#page=` 連結，而 `docs/agents/manual.md` 寫的連結檢查指令既沒有用 PyMuPDF 執行 (例如 `uv run --with pymupdf`)，也沒有 `--no-pdf-pages`
- **改法**：問使用者要不要檢查頁碼。要的話，指令改成用 PyMuPDF 執行，例如 `uv run --with pymupdf python <check-links.py> ...`。不要的話，指令加上 `--no-pdf-pages`，並在旁邊寫明這個 repo 不檢查 `#page=` 的範圍

#### `manual.md` 只寫 repo 專屬的值

寫 manual 時照 `problem-router:linting-a-manual` 的 `page-rules.md` 與 `readability.md`，通用規則都在那兩份。

- **偵測**：`docs/agents/manual.md` 裡有跟 `page-rules.md` 重複的通用規則，例如層級的判準 (「把下一層換掉還成立嗎」)、未完成標記為什麼不放 frontmatter、規範性的說法要附來源
- **改法**：重複的通用規則改成一句「通用的寫法見 `problem-router:linting-a-manual` 的單頁規則與可讀性規則」。repo 專屬的值留著，例如行數上限、frontmatter 欄位、未完成標記的字串、manual 不該指向的目錄，因為單頁規則就是靠這些值運作

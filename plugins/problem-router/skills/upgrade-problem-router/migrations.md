# 遷移項目

`problem-router:upgrade-problem-router` 的 Step 2 照這份偵測，Step 3 照這份修改。依版本由舊到新排。改法要寫成的樣子，`problem-router:setup-problem-router` 有定義的照那裡寫，這裡只寫怎麼找出舊寫法，以及遷移時才有的動作。

## 0.3.0：到這一版為止的所有變更

每個部分各自偵測、各自修改。

### skill 檔案的路徑

- **偵測**：`docs/agents/*.md`、`CLAUDE.md`、`AGENTS.md` 裡有指向 skill 檔案的路徑，也就是家目錄底下的 `.claude/skills/<skill>/`、`.claude/plugins/cache/`、`.codex/plugins/cache/`，用 `~`、`$HOME` 開頭或展開成絕對路徑的都算
- **改法**：照 setup Step 5 改成用 skill 稱呼檔案，旗標與參數照舊保留

### `#page=` 連結的頁碼檢查

- **偵測**：manual 裡有 `#page=` 連結，而 `docs/agents/manual.md` 寫的連結檢查指令既沒有用 PyMuPDF 執行 (例如 `uv run --with pymupdf`)，也沒有 `--no-pdf-pages`。這種指令遇到 `#page=` 連結時，`check-links.py` 會因為缺 PyMuPDF 停下來
- **改法**：問使用者要不要檢查頁碼。要的話，指令改成用 PyMuPDF 執行，例如 `uv run --with pymupdf python <check-links.py> ...`。不要的話，指令加上 `--no-pdf-pages`，並在旁邊寫明這個 repo 不檢查 `#page=` 的範圍

### `manual.md` 只寫 repo 專屬的值

- **偵測**：`docs/agents/manual.md` 裡有跟 `problem-router:linting-a-manual` 的 `page-rules.md` 重複的通用規則，例如層級的判準 (「把下一層換掉還成立嗎」)、未完成標記為什麼不放 frontmatter、規範性的說法要附來源，或是沒有引用單頁規則與可讀性規則的那一句
- **改法**：照 setup Step 5 把通用規則換成那一句引用。repo 專屬的值留著，例如行數上限、frontmatter 欄位、未完成標記的字串、manual 不該指向的目錄，因為單頁規則就是靠這些值運作

### issue 的種類標籤

- **偵測**：列出 tracker 上的所有標籤，看有沒有 `spec`、`ticket`，再看 `docs/agents/triage-labels.md` 有沒有列出它們。缺的時候，從清單裡找出用來標記 spec 或 ticket 的舊標籤，例如用 `plan` 標記 ticket
- **改法**：照 setup Step 3 建標籤 (有意思相同的舊標籤就改名) 並改好 `triage-labels.md`。還開著的 issue 要不要補貼種類標籤，問使用者

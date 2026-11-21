# 遷移項目

`problem-router:upgrade-problem-router` 的 Step 2 照這份偵測，Step 3 照這份修改。依版本由舊到新排。改法要寫成的樣子，`problem-router:setup-problem-router` 有定義的照那裡寫，這裡只寫怎麼找出舊寫法或缺少的新段落，以及遷移時才有的動作。

## 0.4.0：到這一版為止的所有變更

每個部分各自偵測、各自修改。

### skill 檔案的路徑

- **偵測**：`docs/agents/*.md`、`CLAUDE.md`、`AGENTS.md` 裡有指向 skill 檔案的路徑，也就是家目錄底下的 `.claude/skills/<skill>/`、`.claude/plugins/cache/`、`.codex/plugins/cache/`，用 `~`、`$HOME` 開頭或展開成絕對路徑的都算
- **改法**：照 setup Step 5 改成用 skill 稱呼檔案，旗標與參數照舊保留。路徑出現在 `check-links.py` 的整條指令裡時，整條指令照 0.4.1 的〈lint 指令只寫旗標的值〉處理

### `manual.md` 只寫 repo 專屬的值

- **偵測**：逐節讀 `problem-router:linting-a-manual` 的 `page-rules.md` 與 `readability.md`，每一節都拿去對照 `docs/agents/manual.md` 的每一段，不用關鍵字搜尋代替，因為換了說法的重複搜不到，而比通用規則更嚴的 repo 規則會被誤當成重複。對到的內容逐句分類，不以整條清單項目為單位，因為一條裡常常一半是通用規則、一半是 repo 的值。每一句分成三種：
  - **重複**：跟通用規則說得一樣。判斷方法是想像刪掉這一句、只照通用規則寫，看寫出來的東西是否還一樣。這一句只要多了一個通用規則沒有的條件 (寫在哪裡、什麼時候、用什麼格式)，答案就是不一樣，它就不是重複，例如通用規則說單一來源的說法要寫清楚，repo 說要在內文註明
  - **repo 的規則**：跟通用規則說得不一樣，不論更嚴、範圍更廣、更具體 (例如規定寫在哪裡、用什麼格式) 還是刻意放寬。例如通用規則只要求規範性的說法附來源，repo 要求每一句都追得到來源，或是通用規則要求必要章節都在，repo 允許某一段的角色由其他段落涵蓋時不另開一節
  - **repo 專屬的值**：通用規則要用的值，例如行數上限、frontmatter 欄位、未完成標記的字串、manual 不該指向的目錄

  只在解釋某條通用規則為什麼這樣定的句子，跟著那條規則歸類，即使舉的是這個 repo 自己的事例 (例如某個 tag 當初為什麼被拿掉)。另外看檔案裡有沒有 setup Step 5 那一句引用單頁規則與可讀性規則的話
- **改法**：刪掉重複的句子。一條整條都是重複時整條刪，不另寫替代的說明，只有一部分重複時只刪那一部分。同一句裡既有 repo 專屬的值、又有跟通用規則說得一樣的子句時 (例如「`type`：上表四種之一，與所在位置一致」)，刪掉那個子句，留下值。repo 的規則與 repo 專屬的值留著，因為單頁規則就是靠這些值運作。補上 setup Step 5 那一句引用，照原文寫，不加字。表上逐句列出分類結果，刪掉的寫它跟哪一份的哪一節說得一樣，留著的寫它是 repo 的規則還是值

### issue 的種類標籤

- **偵測**：tracker 是哪些 repo 照 setup Step 3 的判定，分在好幾個 repo 時逐一偵測。某個 repo 上連 `triage-labels.md` 列的 triage 標籤都沒有時，代表它沒採用這套流程，在表上註明並跳過。其他 repo 列出所有標籤，看有沒有 `spec`、`ticket`，再看 `triage-labels.md` 有沒有列出它們。缺的時候，從清單裡找出用來標記 spec 或 ticket 的舊標籤，例如用 `plan` 標記 ticket
- **改法**：照 setup Step 3 建標籤 (有意思相同的舊標籤就改名) 並改好 `triage-labels.md`。還開著的 issue 要不要補貼種類標籤，問使用者

### `issue-tracker.md` 的〈待決問題的操作〉

- **偵測**：`docs/agents/issue-tracker.md` 裡沒有標題為 `## 待決問題的操作` 的一節。已經有的就沒命中，不論是手寫的還是先前補的，也不看內容寫了什麼。`issue-tracker.md` 本身不存在時，先照 setup Step 2 讓 stock 三份補齊
- **改法**：照 setup Step 2 補上，用 `issue-tracker.md` 第一行的 tracker 種類選 [pending-questions.md](../setup-problem-router/pending-questions.md) 的那一版，附在檔案最後

## 0.4.1：多 repo 的 tracker、lint 指令、skill 的稱呼

每個部分各自偵測、各自修改。

### 用 0.4.1 的做法重查兩個 0.4.0 的部分

- **偵測**：repo 的版本記錄是 0.4.0 時，照 0.4.0〈`manual.md` 只寫 repo 專屬的值〉與〈issue 的種類標籤〉現在的偵測各做一次。0.4.0 當時的做法用關鍵字找重複，會漏掉換了說法的重複，也會把 repo 的規則誤當成重複，而且只看一個 tracker repo。這次本來就要跑 0.4.0 那兩部分時 (版本記錄比 0.4.0 舊或沒有)，這一部分併進它們，不另外列
- **改法**：照 0.4.0 那兩部分的改法

### lint 指令只寫旗標的值

- **偵測**：`docs/agents/manual.md` 裡有呼叫 `check-links.py` 的整條指令，不論腳本的路徑怎麼寫，也包括只寫檔名的
- **改法**：照 setup Step 5 把整條指令換成旗標值的清單。每個旗標的值照原本指令裡的寫，一個都不漏，原本用指令算出來的值 (例如用迴圈從 `.gitmodules` 取每個 submodule 的 path)，把那條指令原樣搬過來

### 列出標籤集合的地方

- **偵測**：`docs/agents/*.md`、`CLAUDE.md`、`AGENTS.md` 裡列出 tracker 上該有哪些標籤、或寫出標籤總數的句子 (例如「建十個標籤」「十個標籤齊全」)，而沒有算進 `spec`、`ticket`。只講五個 triage 角色的句子不算，因為 `spec`、`ticket` 不是 triage 狀態
- **改法**：把 `spec`、`ticket` 加進那份列舉，數字跟著改

### 〈Workflow〉那一節

- **偵測**：`CLAUDE.md` 或 `AGENTS.md` 的 `### Workflow` 一節跟 setup Step 6 的範本不同，例如 skill 的名字沒有 `problem-router:` 前綴，或還寫著 integration branch
- **改法**：換成 setup Step 6 的範本。範本沒有、這個 repo 自己加的句子保留在範本後面。範本的句子裡被這個 repo 改過的字詞 (例如在 `mainline branch` 前面加了分支的名字)，在表上逐一列出，由使用者決定保留還是換回範本

### skill 用短名稱呼

- **偵測**：`docs/agents/*.md`、`CLAUDE.md`、`AGENTS.md` 裡指 problem-router 這個 plugin 的 skill 時，沒寫 `problem-router:` 前綴，例如只寫 closing-a-plan，或寫成 the problem-router skill。指 plugin 本身的不算，例如「problem-router 的版本」。上一部分〈Workflow〉換掉的那一節不重複列
- **改法**：改成全名 `problem-router:<skill>`，因為好幾個 plugin 有同名的 skill，短名會叫錯。表上逐條列出每一處，使用者可以排除個別幾處

### 長期主線被叫成整合分支

- **偵測**：`docs/agents/workflow.md` 裡有一節或一條定義把整個 repo 的長期分支 (worktree 從哪裡分出來、做完 merge 回哪裡) 叫做「整合分支」或 integration branch，而檔案裡沒有另外寫長期主線。跟某一份 spec 綁在一起的用法不算，例如「每份 spec 的整合分支」「從長期主線分出來的整合分支」，因為那是 `problem-router:problem-router`〈名稱〉說的 integration branch 本來的意思
- **改法**：表上列出那一節，由使用者決定要不要改叫長期主線。改名時只換標題與內文裡的稱呼，其餘文字維持原樣。同時照 setup Step 4 的第 2 題問 spec 的 integration branch 與 ticket 分支怎麼命名，檔案裡還沒寫的話另外寫成一條

### 〈待決問題的操作〉的指令帶上 repo

- **偵測**：`issue-tracker.md` 第一行是 `# Issue tracker: GitHub`，而〈待決問題的操作〉一節裡有沒帶 `-R` 的 `gh issue comment`、`gh issue view`、`gh issue edit`，或有 `repos/{owner}/{repo}/`
- **改法**：照 [pending-questions.md](../setup-problem-router/pending-questions.md) 現在的 GitHub 版，那幾行指令補上 `-R <owner>/<repo>`、`{owner}/{repo}` 換成 `<owner>/<repo>`，並補上說明 `<owner>/<repo>` 的那一句。這一節其他的文字不動

## 0.4.2：GitLab 的〈待決問題的操作〉帶上 project

### 〈待決問題的操作〉的 GitLab 指令帶上 project

- **偵測**：`issue-tracker.md` 第一行是 `# Issue tracker: GitLab`，而〈待決問題的操作〉一節的程式碼區塊裡有沒帶 `-R` 的 `glab issue note`、`glab issue view`、`glab issue update` 指令行，或有 `projects/:id/`。說明文字裡提到這些指令名稱的不算
- **改法**：照 [pending-questions.md](../setup-problem-router/pending-questions.md) 現在的 GitLab 版，`glab issue` 那幾行補上 `-R <project 網址>`，`glab api` 那幾行補上 `--hostname <host> --placeholder project=<path>` 並把 `projects/:id/` 換成 `projects/:project/`，再補上說明這三個值的那一段。這一節其他的文字不動

## 0.4.3：本地 markdown 的 tracker 改成跟 GitHub 同形

### 本地 tracker 換成 problem-router 的本地版

- **偵測**：`issue-tracker.md` 第一行是 `# Issue tracker: Local Markdown`，而檔案裡沒有 `## 檔案的位置與編號` 一節。`.scratch/` 底下已經有的 issue 檔列在表上
- **改法**：照 setup Step 2 問用哪一種編輯器，再用 [local-tracker.md](../setup-problem-router/local-tracker.md) 蓋掉 `issue-tracker.md`。蓋掉之前，把 mattpocock 本地版沒有的小節 (使用者自己加的，以及〈待決問題的操作〉) 列在表上。〈待決問題的操作〉一律問使用者要換成 [pending-questions.md](../setup-problem-router/pending-questions.md) 現在的本地版還是保留，建議換，因為舊版的路徑是 `.scratch/`。其他使用者加的小節問要不要保留，保留的接在新內容的後面。`.scratch/` 底下的 issue 要不要搬到新的位置，跟確認表一起問使用者，搬的話照新的編號與欄位改寫，並改掉指向它們的連結

## 0.4.4：本地 tracker 的摘要不再指向 `.scratch/`

### `## Agent skills` 區塊與 `docs/agents/` 照 problem-router 的本地版描述 tracker

- **偵測**：`issue-tracker.md` 第一行是 `# Issue tracker: Local Markdown`，已經有 `## 檔案的位置與編號` 一節 (或同一次升級的 0.4.3 會換上新版)，而 `CLAUDE.md` 或 `AGENTS.md` 的 `## Agent skills` 區塊，或 `docs/agents/` 底下除了 `issue-tracker.md` 以外的檔案，有照 mattpocock 本地版描述 tracker 的句子，例如 issue 放在 `.scratch/`、一個 feature 一個資料夾、狀態寫在 `Status:` 行。判斷看意思，不比對固定的字串，只算說明 tracker 在哪、檔案怎麼排、狀態寫在哪的句子。`issue-tracker.md` 還是 mattpocock 的本地版時不算命中，因為 issue 還在 `.scratch/`，摘要改了反而對不上
- **改法**：照 setup Step 2，把那些句子改成 problem-router 本地版的說法，表上列出每一句的舊文字與新文字

### `issue-tracker.md` 的覆寫句也涵蓋「到 `.scratch/` 找」

- **偵測**：`issue-tracker.md` 是 problem-router 的本地版 (有 `## 檔案的位置與編號` 一節)，而開頭那句覆寫句只說「寫到 `.scratch/`」，沒有涵蓋到 `.scratch/` 找 issue、ticket 或 spec。`mattpocock-skills:code-review` 找 spec 時會到 `.scratch/` 找，舊的那句管不到它
- **改法**：把那一句換成 [local-tracker.md](../setup-problem-router/local-tracker.md) 現在的寫法，也就是 `# Issue tracker: Local Markdown` 下面第一段的第二句，這一段的其他文字不動

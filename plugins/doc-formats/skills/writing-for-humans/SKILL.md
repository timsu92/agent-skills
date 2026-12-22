---
name: writing-for-humans
description: "Writing for people who did not watch the work happen: rules with before/after examples, and a review by a model that has not seen the conversation. Use BEFORE drafting or rewriting a document, report, design note, wiki page, lesson, slide text or video narration, and AGAIN when such a text is finished, right before handing it to the user. Not for PRs, issues, commit messages, files written for agents, or chat replies."
---

# 寫給人看的文字

你知道這件事的來龍去脈，讀者不知道，而你重讀自己的稿子時看不出哪裡缺了東西。所以動筆前先讀規則，交稿前讓一個沒看過對話的模型審一次。

`<skill-dir>` 是這份 SKILL.md 所在的目錄。

## 動筆前

1. 讀 [rules.md](rules.md)。稿子是教材、課程或教學旁白時，再讀 [teaching.md](teaching.md)。使用者的 `CLAUDE.md` 有寫作規則時，衝突的地方以它為準
2. 說得出這三件事才動筆：讀者是誰、他已經學過什麼、作者有幾個人
3. 寫初稿。內容還在變的時候只寫，不審

## 交稿前：審稿

內容都確定、準備交給使用者時才開始。

### 1. 交給沒看過對話的模型

```bash
python3 <skill-dir>/review-draft.py review <稿子> --kind <document|teaching|slides|narration|teaching-narration> \
  --reader '<讀者是誰，學過什麼>' --authors <人數> --round 1 > <輸出檔> 2>&1
```

在背景執行，因為一次要幾分鐘。它會直接改稿子裡的簡單問題，再印出回報與差異。

- **教學影片的旁白**：`--kind` 用 `teaching-narration`，教學語氣才會一起給它
- **只改了其中幾節**：每一節加一個 `--section <標題的行號>`，它會連同前後的小節與整份目錄一起看。行號用 `doc-formats:writing-obsidian-markdown` 的 `md-outline.py` 查
- **有些內容已經繳交或定稿**：每一節加一個 `--frozen <標題的行號>`，整份都不能改就用 `--report-only`
- **第一行是 `unavailable`**：Codex 和 agy 都不能用。派一個 `general-purpose` subagent，model 用 `sonnet`，只告訴它「照 `<workspace>/prompt.md` 做，工作目錄是 `<workspace>/room`，把回報寫進 `<workspace>/report.md`」，不補充任何背景。完成後執行 `python3 <skill-dir>/review-draft.py collect <workspace>`

### 2. 看差異

逐一看它改了什麼。意思變了，或變得比原句難讀，就改回來。輸出寫「沒有寫回原稿」時，從它列出的檔案把要的修改搬過來。

### 3. 處理交回的問題

每一條都改掉或駁回。它不知道事實，所以要查證的由你查。先想換句話說、調順序或刪掉能不能解決，不行才加說明，因為每一輪都加說明，稿子會越改越長，反而更難讀。

- **駁回**：寫一句理由。理由是「讀者本來就懂」時，把讀者懂的東西補進下一輪的 `--reader`，例如「學過 kernel」。只補這個，不提前一輪爭論過什麼，不然下一個讀者就不是第一次讀了
- **標題蓋不住整節**：照這一節實際講的事改標題、搬走內容，或拆成兩節

### 4. 核對真的改了

拿 `git diff` 或前後兩版，逐條指出每個問題改在哪一行。指不出來就是還沒改。同一個問題出現在好幾份稿子時，每一份各自核對。

### 5. 決定要不要再審一輪

這一輪有「讀不懂」而且你沒有駁回，就用 `--round 2` 再跑，然後是 `--round 3`。每一輪都是新的讀者。只剩「可以更好」就停，最多三輪。

**完成**：最近一輪沒有未駁回的「讀不懂」，或已經跑完三輪，而且每一條交回的問題都指得出改在哪裡或為什麼駁回。

## 交給使用者時

除了稿子，列出駁回了哪些問題與理由，以及最後一輪還沒處理的問題，兩種標記都算。都沒有就不用提。

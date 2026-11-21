# 本地 markdown tracker 的範本

`problem-router:setup-problem-router` 的 Step 2 照這份檔案，把 tracker 是本地 markdown 的 repo 的 `docs/agents/issue-tracker.md` 換成下面的內容。從 `# Issue tracker: Local Markdown` 那一行到檔案結尾原樣複製，只有〈欄位〉一節依使用者選的寫法，保留〈一般 markdown〉或〈Obsidian〉其中一小節，另一小節拿掉，〈每個欄位的意思〉兩種都適用，保留。

這份取代 `/mattpocock-skills:setup-matt-pocock-skills` 寫的本地版。那一版一個 feature 一個資料夾 (`.scratch/<feature-slug>/`)，編號在資料夾裡各自從 01 起算，狀態寫在 `Status:`、`Type:` 行。problem-router 的流程是照 GitHub 寫的，所以這裡改成跟 GitHub 同形：全 repo 一套編號，種類與狀態都是欄位。

# Issue tracker: Local Markdown

issue 與 PR 都是這個 repo 裡的 markdown 檔，由這份檔案規定怎麼寫。skill 原文說寫到 `.scratch/`、或到 `.scratch/` 找 issue、ticket 或 spec、或寫 `Status:`、`Type:` 行時，一律改照這份：issue 在 `docs/issues/`，PR 在 `docs/PR/`，spec 檔在 `docs/agents/workflow.md` 規定的位置。這個 repo 不用 `.scratch/`。

## 檔案的位置與編號

- issue 放 `docs/issues/`，PR 放 `docs/PR/`。spec issue、ticket、小變更、wayfinder 的 map 與子票都是 issue，種類靠標籤分
- spec issue 的本文跟其他 tracker 一樣只放 Problem Statement、Solution 與一條指向 spec 檔的連結，spec 本身在 `docs/agents/workflow.md` 規定的位置
- 檔名是 `<編號>-<標題>.md`。標題只寫在檔名，本文不另寫 `# 標題`，改標題就是改檔名，同時改掉指向它的連結
- 編號是四位數補零，例如 `0012`。issue 與 PR 共用一套編號，所以 `#12` 只會指到一個檔案
- 標題裡的空白換成 `-`，並拿掉這些字元：`\ / : * ? " < > |` (Windows 不能用) 與 `# ^ [ ]` (Obsidian 與 markdown 連結會壞)。結尾不能是 `.`

## 寫在哪條 branch

tracker 檔是所有 worktree 共用的狀態，所以一律直接 commit 在長期主線上，不進 spec 或 ticket 的 branch。任何 worktree pull 長期主線，就看得到最新的狀態。

- 在長期主線所在的那個 worktree 改，沒有的話先為它開一個
- 只 `git add` 這次改的 tracker 檔，那個 worktree 裡其他還沒 commit 的東西不碰
- 開新的 issue 或 PR 之前先 pull，編號取 `docs/issues/` 與 `docs/PR/` 裡最大的加一。建檔、commit、push 一起做，push 之後再 pull 一次，確認沒有別的檔案用了同一個編號。撞號時不用問人，直接改：比較兩個檔案的建立時間，先建的保留編號，後建的改成下一個沒用過的編號 (用 `git mv`)，並改掉指向它的連結。建立時間取加入那個檔案的 commit 的 author date (`git log --follow --diff-filter=A --format=%aI -- <檔案>`)。不用 committer date，因為 `pull --rebase` 會把它改成 rebase 的時間，先建的反而變成後建的。也不看檔案系統的時間，因為 clone 或 checkout 下來的檔案，檔案系統的時間是寫到磁碟的那一刻。時間相同時，檔名排序在前的保留
- repo 沒有 remote 時跳過 pull 與 push

## 欄位

每個檔案開頭記這張 issue 或 PR 的狀態。全部欄位用同一種寫法，不混用。用不到的欄位整個省略。

### 一般 markdown

檔案最前面幾行，一行一個欄位，接一個空行再開始本文。連結是相對於這個檔案的路徑：

```markdown
Labels: ticket, ready-for-agent
State: open
Assignee: <名字>
Blocked by: [#11](0011-<標題>.md), [#14](0014-<標題>.md)
Parent: [#10](0010-<標題>.md)
```

PR 檔另外有：

```markdown
Branch: <branch>
Base: <base branch>
Reviewer: <名字>
```

### Obsidian

用 frontmatter。標籤放 `tags`，Obsidian 的 tag 不能有 `:`，所以 `wayfinder:` 開頭的標籤都把 `:` 換成 `/`，例如 `wayfinder:map` 寫成 `wayfinder/map`。屬性裡只認得加了引號的 wikilink，所以連結寫成 `"[[<檔名>|#<編號>]]"`：

```markdown
---
tags: [ticket, ready-for-agent]
state: open
assignee: <名字>
blocked_by: ["[[0011-<標題>|#11]]", "[[0014-<標題>|#14]]"]
parent: "[[0010-<標題>|#10]]"
---
```

PR 檔另外有 `branch`、`base`、`reviewer` 三個屬性。

### 每個欄位的意思

| 欄位 | 值 | 對應 GitHub 的 |
| --- | --- | --- |
| Labels | triage 標籤 (字串見 `triage-labels.md`)、種類標籤 `spec` 或 `ticket`、`wayfinder:<type>` | labels |
| State | issue 是 `open` 或 `closed`，PR 是 `open`、`merged` 或 `closed`，一次只有一個值 | open、closed、merged |
| Assignee | 認領的人，沒人認領就省略。PR 也可以有，非必填 | assignee |
| Blocked by | 擋住它的 issue | issue dependencies |
| Parent | 母票，wayfinder 的子票指向 map | sub-issue |
| Branch、Base | PR 從哪條 branch merge 進哪條 | head、base |
| Reviewer | PR 的 reviewer，非必填 | reviewer |

## 連結

- **檔案之間**：連結文字寫 `#<編號>`，目標是檔案。寫法照〈欄位〉選的那一種，一般 markdown 是相對於所在檔案的路徑，issue 之間寫 `[#12](0012-<標題>.md)`，從 PR 檔連到 issue 寫 `[#12](../issues/0012-<標題>.md)`，Obsidian 是 `[[0012-<標題>|#12]]`
- **commit 訊息**：寫檔案路徑，例如 `Closes docs/issues/0012-<標題>.md`。不寫 `#12`，因為 repo 有 GitHub 或 GitLab 的 remote 時，那邊會把它連到同號的另一張 issue

## 操作

- **開 issue** (skill 說 publish to the issue tracker)：照〈寫在哪條 branch〉取編號、建檔，欄位至少有 Labels 與 `State: open`
- **讀 issue** (skill 說 fetch the relevant ticket)：讀 `docs/issues/<編號>-*.md`，連同 `## Comments`
- **列 issue**：掃 `docs/issues/` 每個檔案的欄位，依 Labels 與 State 篩選
- **留 comment**：在檔案最後的 `## Comments` 底下加一個小節 `### <YYYY-MM-DD> <作者>`，還沒有 `## Comments` 時先加這個標題。待決問題的小節是另一種寫法，見〈待決問題的操作〉
- **貼或拿掉標籤**：改 Labels
- **關閉**：需要說明時先留 comment，再把 State 改成 `closed`。重新開啟就改回 `open`
- **開 PR** (skill 說開 pull request)：PR 也是本地檔，不開在 GitHub 或 GitLab 上。在 `docs/PR/` 建檔，本文就是 PR body，欄位有 `State: open`、Branch、Base，Assignee 與 Reviewer 非必填。merge 之後把 State 改成 `merged`，不 merge 就改成 `closed`。`superpowers:finishing-a-development-branch` 的選單裡沒有這個選項，所以在那裡選「Keep the branch as-is」，再照這裡建 PR 檔，merge 由人做

## Wayfinding operations

`/wayfinder` 用的。**map** 是一張 issue，**子票**是另外的 issue。

- **Map**：Labels 有 `wayfinder:map` 的 issue，本文放 Notes、Decisions-so-far、Fog
- **子票**：Parent 指向 map，Labels 有 `wayfinder:<type>` (`research`、`prototype`、`grilling`、`task`)，本文寫問題
- **Blocking**：寫在 Blocked by。列出的 issue 都是 `closed` 時就不再被擋
- **Frontier**：`docs/issues/` 裡 Parent 是這張 map、State 是 `open`、沒有還開著的 blocker、也沒有 Assignee 的檔案，編號最小的先
- **認領**：Assignee 填 `git config user.name` 的值，照〈寫在哪條 branch〉commit，這是那個 session 第一個寫入
- **解決**：答案寫成一則 comment，State 改成 `closed`，再在 map 的 Decisions-so-far 加一行指向它的摘要與連結

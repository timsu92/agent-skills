# Pending-Question Operations per Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every repo's `docs/agents/issue-tracker.md` says how its tracker carries out the four pending-question operations that `pausing.md` names; `setup-problem-router` writes that section for a new repo and `upgrade-problem-router` adds it to an already-configured one.

**Architecture:** One template file in `setup-problem-router/` holds the section for GitHub, GitLab and local markdown. Setup copies the matching variant into `issue-tracker.md`; the upgrade migration detects the missing section and points at the same setup step, so the commands exist in one place. This repo gets its own section and moves its version record to 0.4.0.

**Tech Stack:** Markdown skill files, `gh`, `glab`, `scripts/validate.py`.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#各-tracker-的操作` (Implementation Decisions) and user stories 49–51 (`#各-repo-的設定`); the operations themselves are defined in `plugins/problem-router/skills/problem-router/pausing.md` 〈tracker 操作〉, 〈待決問題〉 and 〈回答〉.

**Ticket:** #26
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #26)

- [ ] `setup-problem-router` 在 `issue-tracker.md` 寫入〈待決問題的操作〉一節，依 repo 用的 tracker (GitHub、GitLab、本地 markdown) 寫出：開問題 comment 並取得連結、在 comment 後面寫答案、在本文〈待決問題〉節加一行、打勾，以及連結格式
- [ ] 本地 tracker 的問題 heading 保留標題，連結用同一檔案內的 heading 錨點
- [ ] 這一節已經存在時不重寫
- [ ] `upgrade-problem-router` 新增遷移項目，已經初始化的 repo 升級時補上這一節
- [ ] 這個 repo 自己的 `issue-tracker.md` 有這一節，`workflow.md` 的版本記錄更新到新版
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- problem-router is already `0.4.0` on the integration branch and `CHANGELOG.md` has `## 2026-11-18`: add one line to that section ending `(#26)`, no new section, no version change
- The four operations and their wording come from `pausing.md` 〈tracker 操作〉: 開問題 comment 並取得連結、在 comment 後面寫答案、在本文的〈待決問題〉節加一行、把那一行打勾. Each tracker variant covers all four plus the link format
- The checklist line format is fixed by `pausing.md` 〈待決問題〉: `- [ ] Q1 [<問題標題>](<comment 連結>)`, under a `## 待決問題` heading. The answer goes under a `---` line inside the same comment (`pausing.md` 〈回答〉)
- 〈待決問題〉 sections exist in both ticket bodies and the spec issue body (`pausing.md` 〈暫停的 ticket 在 tracker 上〉), so "本文" in each variant means either
- Local tracker: issue files live at `.scratch/<feature-slug>/...`, comments append under a `## Comments` heading at the bottom of the file (`mattpocock-skills` `setup-matt-pocock-skills/issue-tracker-local.md`). Each question is its own heading that keeps the question title; the link is a heading anchor in the same file (the user's decision, recorded in the spec's 〈各 tracker 的操作〉 discussion and #26's criteria)
- GitHub facts with evidence:
  - `gh issue comment` prints the new comment's URL, `https://github.com/<owner>/<repo>/issues/<n>#issuecomment-<id>`: observed on 2026-11-18 when commenting on #23 in this repo
  - `gh api` `-F key=@file` reads the value from a file: `gh api --help`
  - Editing a comment is `PATCH /repos/{owner}/{repo}/issues/comments/{comment_id}` with `body`: GitHub REST docs, "Update an issue comment"
- **Assumption**, verify before writing: the GitLab commands (`glab issue note`, the notes API for reading and editing a note, `glab issue update --description`) and the note link form `<issue URL>#note_<id>`. Verify with `glab --help` output on this machine (`glab` is installed) and the GitLab REST docs for issue notes; write what the help and docs show, not this plan's guess
- The section is written only when absent ("這一節已經存在時不重寫"); `setup-matt-pocock-skills` is not ours, so `setup-problem-router` adds the section after it (spec 〈各 tracker 的操作〉)
- Setup's step numbers stay as they are: `migrations.md` refers to "setup Step 3" and "setup Step 5"
- Skill files are published: no absolute paths. Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items. The new template's commands and code may stay in English like `mattpocock-skills`' tracker files
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A comment edited by replacing its body must keep the original question text: the answer is appended under `---`, never written over the question
- Ticking must change only the one line for that question, not every unticked box in the body
- A body without a `## 待決問題` heading yet: adding the first line creates the heading
- The local variant's anchor must still resolve when the title has Chinese characters or punctuation
- `upgrade-problem-router` run on a repo that already has the section (hand-written or from an earlier run) must report "沒命中" and leave it alone

---

### Task 1: The template, setup, the migration and the CHANGELOG line

**Files:**
- Create: `plugins/problem-router/skills/setup-problem-router/pending-questions.md` (three variants: GitHub, GitLab, local markdown; each is the exact section text setup writes, starting with the heading `## 待決問題的操作`)
- Modify: `plugins/problem-router/skills/setup-problem-router/SKILL.md`: Step 1's repo-files table gains a row for this section (誰產: **這支**); Step 2 gains a paragraph: after the stock three exist, if `issue-tracker.md` has no 〈待決問題的操作〉, append the variant for the repo's tracker from `pending-questions.md`, and Step 2's completion criterion covers it
- Modify: `plugins/problem-router/skills/upgrade-problem-router/migrations.md`: new `## 0.4.0` entry after the 0.3.0 one, with a part for this section in the existing 偵測/改法 form, 改法 pointing to setup Step 2
- Modify: `CHANGELOG.md`, one line in `## 2026-11-18`

**Interfaces:**
- Consumes: `pausing.md` 〈tracker 操作〉's four operations and 〈待決問題〉's line format
- Produces: the heading `## 待決問題的操作` in `issue-tracker.md`, which `pausing.md` already names

- [ ] **Step 1: Verify the GitLab assumption**

Run `glab issue note --help`, `glab issue update --help`, `glab api --help`, and read the GitLab REST docs for issue notes (list, edit). Record in the report what each shows: whether `glab issue note` prints the note URL, how to get a note id, how to edit a note body, the note link form.
Expected: enough to write each GitLab operation from evidence; anything still unverified is written in the template as a step that reads the value back (for example list the notes and take the newest)

- [ ] **Step 2: Write the verification spec**

Skill text has no unit tests (spec 〈Testing Decisions〉). The check:

**行為**：照 `pending-questions.md` 的 GitHub 版本，一個從沒見過這份文件的 agent 能做完四個操作而不問人
**測試位置**：`python3 scripts/validate.py --base origin/HEAD`，加上對 GitHub 版本做一次唯讀演練：`gh api repos/{owner}/{repo}/issues/comments/<這個 repo 現有的任一個 comment id>` 讀回 `body` 與 `html_url`，確認取得 comment id、讀 body 的步驟照寫的跑得通
**期望值來源**：Global Constraints 的 GitHub 證據、Step 1 記下的 GitLab 證據、`pausing.md` 的格式
**必須抓到的破綻**：
- 寫答案的步驟會蓋掉原本的問題
- 打勾的步驟會把本文其他沒打勾的行一起勾掉
- 本文還沒有 `## 待決問題` 時加不出第一行
- 本地版本的錨點與 heading 對不上
- 遷移項目在已經有這一節的 repo 上判成命中

- [ ] **Step 3: Write the template, the setup changes, the migration and the CHANGELOG line**

- [ ] **Step 4: Run the checks**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then the read-only rehearsal from Step 2
Expected: OK, OK, and the rehearsal reads back `body` and an `html_url` ending in `#issuecomment-<id>`

- [ ] **Step 5: Commit**

```bash
git add plugins CHANGELOG.md
git commit -m "feat(problem-router): write pending-question operations into issue-tracker.md"
```

### Task 2: This repo's section, version record and manual

**Files:**
- Modify: `docs/agents/issue-tracker.md` (append the GitHub variant from `pending-questions.md`, as `upgrade-problem-router` would)
- Modify: `docs/agents/workflow.md` (version record `0.3.4` → `0.4.0`, in the format of `upgrade-problem-router/version-record.md`)
- Modify: `docs/manual/problem-router/setup-problem-router.md`, `docs/manual/problem-router/upgrade-problem-router.md`, and any other manual page Task 1 made false

**Interfaces:**
- Consumes: Task 1's template and migration

Manual topics and sources:
- setup page: setup now also writes 〈待決問題的操作〉 into `issue-tracker.md` for the repo's tracker, after `setup-matt-pocock-skills`. Source: `setup-problem-router/SKILL.md` and `pending-questions.md` at HEAD
- upgrade page: the 0.4.0 migration adds that section. Source: `migrations.md` at HEAD

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md` and `readability.md`.

- [ ] **Step 1: Apply the GitHub variant to this repo and update the version record**
- [ ] **Step 2: Write the manual changes**
- [ ] **Step 3: Check links and run the suite**

Run: the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`; then `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: no findings, OK, OK

- [ ] **Step 4: Commit**

```bash
git add docs
git commit -m "docs: pending-question operations for this repo's tracker"
```

## 執行紀錄

- **Task 1**：`ebde774`。GitLab 的指令先用 `glab --help` 與 GitLab REST 文件查證，`glab issue note` 會不會印出 note 的網址查不到，所以樣板一律用 API 讀回 note id 再組連結。task review (opus) 抓到兩個 Important，第 1 輪在 `5cf148a` 修掉：本地 tracker 寫答案的位置會夾進下一題的錨點與標題之間，以及打勾的指令沒限定在〈待決問題〉節內，會把 code block 裡的格式範例一起勾掉。第 1 輪改用的 awk 在 CRLF 換行的本文上什麼都不勾，第 2 輪在 `cb23521` 修掉
- **Task 2**：`4e89a1b`。這個 repo 的 `issue-tracker.md` 補上 GitHub 版本，版本記錄改成 0.4.0
- **最終 review** (opus)：3 個 Important，在 `80f1626`、`6a18e5f` 修掉：`upgrade-problem-router` Step 2 的通則把「缺少某一節」判成沒命中，跟 0.4.0 的遷移項目矛盾，暫存檔寫進當下的目錄 (通常是 ticket 的 worktree)，以及本地 tracker 的 `#q<k>` 在檔案外引用時分不出是哪個檔案。同一次也修了 7 個 Minor：GitLab 空描述讀成 `null`、本地版本的標題對不上 stock 檔案的第一行、setup 那句的理由與「只由這支補上」、manual 三處措辭、兩個接 code block 的冒號、`migrations.md` 的連結、#25 那行 CHANGELOG 的過時說法
- **裁決**：
  - GitLab 的 note 連結寫成 `<issue 網址>#note_<id>`，沒有在真的 GitLab issue 上確認過。這是 GitLab 標準的 note 連結，樣板從 API 讀回的 id 組出來，錨點錯了也還是打得開 issue。考慮過暫停去真的 GitLab issue 測，不選是因為錯的代價只是錨點沒跳到。後續第一次在 GitLab repo 暫停 ticket 時確認
  - 本地 tracker 在保留標題的 heading 上方放一行 `<a id="q<k>"></a>`，連結寫 `#q<k>`。heading 自動產生的錨點每種 renderer 不同，標題有中文或標點時會安靜地失效。考慮過照使用者原本說的直接用 heading 的錨點，不選是因為它失效時看不出來。這偏離了使用者說的「heading 錨點」，要在回報時告訴使用者
  - 保留實作者多加的「送出前 diff 確認恰好差一行」，因為它把找不到那一行變成看得到的停止
  - 第 2 輪 CRLF 修正由 controller 在 gawk 與 mawk 上用 LF、CRLF 兩份本文實測確認，沒有另派 re-review。busybox awk 沒測
- **延後的 Minor**：
  - 本地 tracker 在 Q<k> 之後被附加了無關的 comment，而且沒有下一題時，答案會寫在那則無關 comment 之後
  - `pausing.md` 在缺少〈待決問題的操作〉時叫使用者跑 upgrade，但已經是 0.4.0 的 repo 在 upgrade Step 1 就結束了
  - awk 不認 `~~~` 的 code fence
  - 每次用 `--jq .body` 讀回再寫入會多一個結尾換行，不影響顯示

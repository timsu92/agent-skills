# Findings Classification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** At every review point the controller confirms each finding, sorts it into one of nine kinds, and handles each kind one fixed way; reviewers attach the facts needed to judge whether a Critical or Important finding is worth fixing.

**Architecture:** One new skill file, `findings.md`, holds the nine-kind table, the handling of each kind, and the paragraph the controller appends to every reviewer dispatch. `ticket-layer.md` (task review, ticket-layer final review), `spec-layer.md` (code-review) and `closing-a-plan` point to it in one line each; the SDD `Override:` ledger line gains it so it survives compaction.

**Tech Stack:** Markdown skill files, `scripts/validate.py`.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#findings-的分類` and `#reviewer-的回報欄位` (Implementation Decisions), user stories 24 and 26–33 (`#findings-的處理`). Pausing is `plugins/problem-router/skills/problem-router/pausing.md`.

**Ticket:** #27
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #27)

- [ ] controller 在每個 review 點把 findings 歸進 spec 表格的九類：重複、誤報、確認不了、既有問題、直接修、外觀 Minor、其他 Minor、很難發生又很難修、要人決定
- [ ] 派 task reviewer、ticket 層最終 reviewer、`mattpocock-skills:code-review` 的 Standards 與 Spec 時，要求每條 Critical 與 Important 附上觸發條件、可能性 (高中低) 與修正成本 (小中大)，三項都寫理由
- [ ] 誤報不修，記進 ledger 並寫出理由，回報時列出
- [ ] 確認不了的交給修正者先寫測試重現，重現不了就回報給 controller
- [ ] 既有問題照 repo 的 `issue-tracker.md` 另開 issue，會讓這次改動本身出錯的除外
- [ ] 外觀 Minor 放進最後那次 fix dispatch，名稱出現在這次 branch 新增的文件或 manual 就一起改，已經凍結的文件不動
- [ ] 很難發生又很難修的，回報時附上不修的建議問人，不暫停
- [ ] 要人決定的導向 #25 的暫停流程
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- The spec's table in 〈findings 的分類〉 is binding: nine kinds, each kind's 判斷 and 處理 as written there. `findings.md` restates the table once; nothing else restates it
- Reviewer fields, exact (spec 〈reviewer 的回報欄位〉): every Critical and Important finding carries **觸發條件** (what input, environment or order of operations makes it happen), **可能性** (高/中/低 plus the reason), **修正成本** (小/中/大 plus what has to change). The paragraph asking for them is appended when dispatching the task reviewer, the ticket-layer final reviewer, and `mattpocock-skills:code-review`'s Standards and Spec sub-agents
- Out of scope here, owned by #28: Codex, `developer_instructions`, the P0–P3 mapping. `findings.md` says nothing about Codex; #28 will add Codex findings to the same flow
- "要人決定" uses `pausing.md` 〈什麼會暫停〉 as its test and pauses through `pausing.md`; `findings.md` links, never restates
- Rulings and ledger lines use `pausing.md` 〈不暫停的裁決〉's three-part form. The 誤報 ledger line is `誤報：<finding> — <為什麼不成立>` (spec table)
- 既有問題 opens an issue the way `docs/agents/issue-tracker.md` says, with the `needs-triage` role's label from `docs/agents/triage-labels.md`, because nobody has triaged it yet
- 外觀 Minor goes into the last fix dispatch of that layer: the SDD final review's fix wave at the ticket layer, the code-review fix dispatch at the spec layer. A task-review cosmetic Minor is ledgered so that final wave picks it up. Names in documents this branch added (spec, manual, ADR) change with it; frozen documents stay as they are
- 很難發生又很難修 is decided from the reviewer fields; it never pauses. The suggestion not to fix, with the three fields, goes into the ledger, the ticket's resolution comment (`closing-a-plan` item 5), and the report to the user, where the user decides
- problem-router is already `0.4.0` and `CHANGELOG.md` has `## 2026-11-18`: add one line to that section ending `(#27)`, no version change
- Never edit superpowers or mattpocock-skills (spec 〈Out of Scope〉). Skill files are published: no absolute paths
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- SDD's own handling must still read consistently: Minor findings never enter the fix loop (`fix-loop.md`), "Cannot verify" items follow `cannot-verify.md`. `findings.md` says where it adds to them, not a competing rule
- After compaction the controller reads the ledger, not ticket-layer.md: the `Override:` line must name `findings.md`
- 重複 across reviewers (task reviewer and, later, Codex) merges into one finding that names every reviewer, so it is fixed once
- 既有問題 that breaks this change is fixed on the branch, not split off (spec table, story 30)
- 確認不了 that the fixer cannot reproduce returns to the controller, who rules 誤報 or asks the user via `pausing.md`

---

### Task 1: `findings.md` and the pointers to it

**Files:**
- Create: `plugins/problem-router/skills/problem-router/findings.md`, with one heading for the classification table and its handling, and one for the reviewer-fields paragraph (written so the controller can paste it into a dispatch)
- Modify: `plugins/problem-router/skills/problem-router/ticket-layer.md` 〈`superpowers:subagent-driven-development`〉: one line pointing task review and final review findings to `findings.md`, and `findings.md` named in the `Override:` ledger line
- Modify: `plugins/problem-router/skills/problem-router/spec-layer.md` 〈收尾〉 code-review: one line, the dispatch paragraph goes to Standards and Spec, and the findings are classified per `findings.md` before 〈findings 一次處理〉
- Modify: `plugins/problem-router/skills/closing-a-plan/SKILL.md` item 5: the resolution comment also lists 誤報 and 不修建議, one line each
- Modify: `CHANGELOG.md`, one line in `## 2026-11-18`

**Interfaces:**
- Consumes: `pausing.md` 〈什麼會暫停〉, 〈不暫停的裁決〉
- Produces: `findings.md` headings that #28's `codex-review.md` links to: one for the table, one for the reviewer-fields paragraph. Keep one heading per topic so anchors are stable

- [ ] **Step 1: Write the verification spec**

Skill text has no unit tests (spec 〈Testing Decisions〉). The check:

**行為**：每個 review 點的 controller 拿到 findings 時，最近的文字都指向 `findings.md`，而 `findings.md` 涵蓋 spec 表格的九類與回報欄位
**測試位置**：`python3 scripts/validate.py --base origin/HEAD`，加上 `grep -n 'findings.md' plugins/problem-router/skills/problem-router/*.md plugins/problem-router/skills/closing-a-plan/SKILL.md`
**期望值來源**：spec〈findings 的分類〉的表格、〈reviewer 的回報欄位〉
**必須抓到的破綻**：
- 九類少了一類，或某一類的處理跟 spec 不同
- 某個 review 點 (task review、最終 review、code-review) 沒指向 `findings.md`
- `Override:` 那一行沒提 `findings.md`
- `findings.md` 寫了 Codex 或重寫了 pausing.md 的判準

- [ ] **Step 2: Run the check to see it fail**

Run: the grep from Step 1
Expected: no hits

- [ ] **Step 3: Write `findings.md`, the pointers and the CHANGELOG line**

- [ ] **Step 4: Run the check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD` and the grep
Expected: OK, OK, and hits in `ticket-layer.md` (twice: the pointer and the `Override:` line), `spec-layer.md` and `closing-a-plan/SKILL.md`

- [ ] **Step 5: Commit**

```bash
git add plugins CHANGELOG.md
git commit -m "feat(problem-router): classify review findings and ask reviewers for trigger, likelihood and cost"
```

### Task 2: manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, `docs/manual/problem-router/closing-a-plan.md`, and any other page under `docs/manual/` Task 1 made false

**Interfaces:**
- Consumes: Task 1's `findings.md` headings

Topics and sources:
- `problem-router.md` 〈做什麼〉: what the controller does with review findings (confirm, sort into kinds, fixed handling; reviewers add trigger, likelihood, cost). Source: `findings.md` at HEAD
- `closing-a-plan.md` 〈做什麼〉 item 5: the resolution comment also lists false positives and suggestions not to fix. Source: `closing-a-plan/SKILL.md` at HEAD

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md` and `readability.md`. The manual links only to ADRs, standards and other manual pages.

- [ ] **Step 1: Write the pages**
- [ ] **Step 2: Check links and run the suite**

Run: the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`; then `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: no findings, OK, OK

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(manual): describe how review findings are classified"
```

## 執行紀錄

- **Task 1**：`07c45bb`。task review (opus) 抓到兩個 Important，第 1 輪在 `e1b1bfa` 修掉：compaction 之後 ledger 的 `Override:` 行只叫 controller 分類，沒叫它派 reviewer 時附上回報欄位，以及 `findings.md` 沒說它多出來的出口與 SDD fix-loop「只在上限那一輪裁決」的關係
- **Task 2**：`673b4e9`。task review 認為 manual 重寫了九類的表，違反 plan 的 Global Constraints，controller 裁決保留，見下面的裁決
- **最終 review** (opus)：2 個 Important，在 `43f4aca`、`d8afee7` 修掉：「其他 Minor」在 ticket 層最終 review 與 spec 層 code-review 沒有去處，以及 ledger 裡的外觀 Minor 跟其他延後的 Minor 長得一樣，compaction 之後會被當成可挑可不挑。同一次也修了 6 個一句話的 Minor：不修建議在結案 comment 重複列、manual 漏了確認不了的例外、manual 的術語沒有解釋、manual 漏了 user story 32、SDD step 5 與新出口的關係、誤報 ledger 行加上 `Task <N>: `
- **裁決**：
  - 要人決定的判斷欄連到 `pausing.md`〈什麼會暫停〉，不照 spec 寫「見下一節的判準」，因為 `findings.md` 沒有下一節。考慮過把判準抄過來，不選是因為判準只該有一份
  - 回報欄位那一段要求 code-review 的 Standards、Spec 把每一條 finding 都當成要附欄位，而字數上限只算 findings 本身，因為 code-review 的 sub-agent 沒有 Critical、Important 的分級，又限 400 字。後續要注意 reviewer 的報告會變長
  - 有外觀 Minor 等著時，最後那次 fix wave 一定會派，即使沒有其他 finding。spec 要求外觀 Minor 在最後那次修正一起修。後續要注意乾淨的 branch 也可能多一次 dispatch
  - 多張 ticket 時，spec 層的誤報、不修建議與其他 Minor 寫進給使用者的回報，不寫進 PR 的〈偏離〉，因為那時沒有 ledger。考慮過擴充〈偏離〉，不選是因為超出這張的範圍。後續要注意 PR 的讀者可能看不到它們
  - 既有問題另開的 issue 貼 `needs-triage` 角色的標籤，因為還沒有人分流過它
  - manual 保留九類的清單，即使 plan 的 Global Constraints 寫了只有 `findings.md` 列表格。manual 是使用者唯一會讀的地方，而 manual 的「同一個定義只寫在一頁」說的是 manual 頁之間，`findings.md` 是 skill 檔案。後續要注意改了某一類的處理時 manual 也要跟著改，`closing-a-plan` 第 2 項會檢查
  - 要人決定的 finding 要等人回答後才算處理完，因為那張 ticket 本來就暫停了
  - 三次只改一兩行的修正由 controller 讀 diff 確認，沒有另派 re-review
- **延後的 Minor**：
  - 最終 review 新冒出的其他 Minor 沒說要寫進 ledger，在最終 review 與 `closing-a-plan` 之間 compaction 的話可能遺失
  - `<N>` 寫成 `final` 的說明只在誤報那一行，Ruling 那一行沒說
  - 表格裡的誤報欄沒有 `Task <N>: ` 前綴，因為是照 spec 抄的
  - manual 對 fix loop 的解釋比 SDD 窄，SDD 在 spec ❌ 與確認過的 ⚠️ 時也會進迴圈
  - `Override:` 行只說完成那一行要寫分類掉幾條，沒寫出 `<M> classified out` 的字面

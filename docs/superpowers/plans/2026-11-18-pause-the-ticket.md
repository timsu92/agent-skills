# Pause the Ticket, Not the Session Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When something needs the user's decision, problem-router pauses that one ticket, records the question on the tracker, and keeps the session working on everything else.

**Architecture:** One new skill file, `pausing.md`, holds the whole flow. The files that today say "stop and ask" (`ticket-layer.md`, `spec-layer.md`, `SKILL.md`, `closing-a-plan/SKILL.md`) each point to it in one line instead of restating it. The tracker is described only through four abstract operations; per-tracker commands are ticket #26.

**Tech Stack:** Markdown skill files, `scripts/validate.py`.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#暫停與待決問題` (user stories 34–48) and `#暫停與待決問題-1` (Implementation Decisions); decision record `docs/adr/0001-pause-the-ticket-not-the-session.md`; terms in `GLOSSARY.md` (controller, coordinator, 暫停, 待決問題, 裁決).

**Ticket:** #25
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #25)

- [ ] SDD 的四種停止情況與「真的要人決定的事」都改成暫停那張 ticket，session 繼續做不受影響的工作，沒有可做的工作時才停下來，一次列出所有還沒回答的待決問題
- [ ] 「真的要人決定」的判準照 spec：排除再想一下就很明顯、有一個做法明顯較好、副作用不大三種，剩下事實衝突、改變 spec 承諾的功能或意思、優劣相近但事後難改
- [ ] 覆寫寫在 SDD 重申「只有四種情況會停」的每個地方：開頭的 Rulings 段、修正迴圈的 breaker、最終 review
- [ ] 角色分工：implementer 照 SDD 回報給 controller，controller 判斷並寫問題、暫停 ticket，並行時 coordinator 發推播通知並派其他 ticket，單一 session 兼兩種角色。小變更也適用
- [ ] ticket 本文的〈待決問題〉節是凍結規則的例外，只放 checklist，每行是問題編號與標題，連到那則 comment
- [ ] 問題 comment 一題一則，寫出在什麼情況下遇到什麼問題，以及現有的解法或要人抉擇的難處
- [ ] 回答的流程：先讀那則 comment 取回背景，再判斷要追問、開新問題還是已有結論，有結論才在 `---` 分隔線下寫決定與理由並打勾
- [ ] spec 層收尾時的問題寫在 spec issue
- [ ] ledger 的裁決格式是「做法、考慮過的其他做法與不選的理由、後續要注意的事」，`problem-router:closing-a-plan` 把它們寫進 ticket 的結案 comment，已經寫成 ADR 的就連過去
- [ ] 流程只寫在一份新的 skill 文件裡，`ticket-layer.md`、`spec-layer.md` 與 SKILL.md 的〈小變更〉各用一行指過去
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- The spec's 〈暫停與待決問題〉 Implementation Decisions section is binding for every rule `pausing.md` states; where this plan paraphrases it, the spec wins
- The three SDD places that restate "only four things stop you", quoted from `superpowers` 7.0.2 (`skills/subagent-driven-development/`):
  - `SKILL.md` 〈Rulings, not stalls〉: "Four things stop you, and only these: … For those, stop and ask."
  - `references/fix-loop.md` 〈The breaker〉: "Stop only when the defect leaves every path forward a guess."
  - `references/final-review.md`: "Only the four things that stop a running plan (top of SKILL.md) stop you here."
- Ledger ruling format, exact: `Ruling: <做法> — <考慮過的其他做法與不選的理由> — <後續要注意的事>` (spec 〈暫停與待決問題〉 last bullet)
- The tracker is named only through four abstract operations: 開問題 comment 並取得連結、在 comment 後面寫答案、在本文的〈待決問題〉節加一行、把那一行打勾. Their per-tracker commands live in `docs/agents/issue-tracker.md` 〈待決問題的操作〉, which ticket #26 adds; this ticket names that section and writes no command
- Never edit superpowers or mattpocock-skills; every change is a problem-router override (spec 〈Out of Scope〉)
- Version: problem-router is still `0.3.4` on the integration branch (`plugins/problem-router/.claude-plugin/plugin.json`), so this ticket bumps it to `0.4.0` and adds a new `CHANGELOG.md` section on top, in the existing heading style (`## 2026-11-18`). This repo's own version record in `docs/agents/workflow.md` stays `0.3.4`: it records an upgrade of `docs/agents/`, and the migration for 0.4.0 arrives with #26
- Skill files are published: no absolute paths (`docs/agents/workflow.md` 〈展示輸出前要遮蔽〉)
- Chinese prose rules (the user's `~/.claude/CLAUDE.md` 〈寫作〉, which a subagent does not load): half-width `()` and `/`; join sentences with connectives (因為…所以、而、也就是) instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Skill files follow `mattpocock-skills:writing-for-agents` (leading words, positive phrasing, one source of truth); the existing problem-router files are the style reference
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A file that still says "stop and ask" without pointing to `pausing.md` would win, because a controller follows the nearest text: `spec-layer.md` (frontier empty, code-review findings that change behaviour), `ticket-layer.md` (test location not in the spec), `closing-a-plan/SKILL.md` item 2. Each must route to pausing instead
- A paused ticket must be recognisable after compaction or in a new session from the tracker alone (an unticked line in 〈待決問題〉), not from the agent's memory
- The rule "SKILL.md 〈文件之間的連結是單向的〉: ticket 內文不動" must gain the 〈待決問題〉 exception, or the two files contradict each other
- `pausing.md` must not restate SDD's text or the per-tracker commands; it states the override and points
- The spec-layer authorisation paragraph (merge is one of SDD's four stops) must still read correctly next to the new rule

---

### Task 1: `pausing.md` and the pointers to it

**Files:**
- Create: `plugins/problem-router/skills/problem-router/pausing.md`
- Modify: `plugins/problem-router/skills/problem-router/ticket-layer.md` (〈`superpowers:subagent-driven-development`〉 gains the override line; writing-plans §2's "由 controller 轉給人決定" routes to pausing)
- Modify: `plugins/problem-router/skills/problem-router/spec-layer.md` (〈一次一張還是並行〉 coordinator line; 〈ticket 迴圈〉's empty-frontier case and 〈收尾〉 code-review's "當下問人" route to pausing, questions at this layer go in the spec issue)
- Modify: `plugins/problem-router/skills/problem-router/SKILL.md` (〈小變更〉 one line; 〈文件之間的連結是單向的〉 adds 〈待決問題〉 to the live parts of a ticket; the 三層 list may name `pausing.md` beside the layer files only if it reads naturally)
- Modify: `plugins/problem-router/skills/closing-a-plan/SKILL.md` (item 1 reads rulings in the new format; item 2's "當下停下來問人" pauses the ticket via `pausing.md`; item 5's resolution comment lists every ruling in the new format and links an ADR when one records it)
- Modify: `plugins/problem-router/.claude-plugin/plugin.json` (`0.4.0`), `CHANGELOG.md` (new top section)

**Interfaces:**
- Consumes: nothing from other tasks
- Produces: `pausing.md` with these headings, which #26 (tracker operations) and #27 (findings classification) link to by anchor: 〈什麼會暫停〉, 〈角色〉, 〈待決問題〉, 〈回答〉, 〈session 什麼時候停〉, 〈不暫停的裁決〉, 〈覆寫 SDD 的三個地方〉. Exact wording of each heading is the implementer's, but keep one heading per topic so anchors are stable

`pausing.md` covers, each once (sources: spec 〈暫停與待決問題〉 Implementation Decisions, user stories 34–48, ADR 0001):
1. What pauses: SDD's four stop cases plus a decision only the user can make. Excluded: the answer becomes obvious after a little more thought, one option is clearly better, the side effects are small. Included: facts that conflict (standard, third-party implementation, spec) with no obvious winner; a change to what the spec promises; options of similar merit that are hard to change later (interfaces, data formats)
2. The override at each of the three SDD places quoted in Global Constraints: wherever SDD says stop and ask, pause the ticket instead
3. Roles: implementer reports `NEEDS_CONTEXT` / `BLOCKED` to the controller as SDD says and never asks the user; controller judges, writes the question, adds the checklist line, pauses the ticket; coordinator (parallel) receives the pause, sends a push notification where the harness has one, dispatches unaffected tickets, and writes spec-layer closing questions in the spec issue; one session takes both roles for a single ticket or a small change
4. What a paused ticket is on the tracker: ticket stays open, worktree and ledger stay, and its body's 〈待決問題〉 has an unticked line. Resuming means reading that section, not memory
5. 〈待決問題〉 section in the ticket body: checklist only, one line per question with its number and title, linked to the comment; it is the exception to the frozen body, beside status and dependencies
6. Question comment: one per question, (1) the situation and the problem met (2) the existing options, or the dilemma the user must settle
7. Answering: the user pastes the comment link in chat; the controller reads that comment first, then decides between a follow-up question (kept in the conversation), a new question comment, or a conclusion; only on a conclusion it writes decision and reason under a `---` line in that comment and ticks the body line
8. When the session stops: while any unaffected work remains it continues; when none remains it stops and lists every unanswered question at once
9. Rulings that do not pause: the ledger format in Global Constraints; `closing-a-plan` writes them into the ticket's resolution comment (linking an ADR when one exists); the spec layer gathers them into the PR's 〈偏離〉; the report to the user carries the same three parts
10. The four abstract tracker operations, pointing to `docs/agents/issue-tracker.md` 〈待決問題的操作〉; when that section is missing, ask the user to run `problem-router:upgrade-problem-router`

- [ ] **Step 1: Write the verification spec**

Skill text has no unit tests (spec 〈Testing Decisions〉: "skill 文字沒有單元測試：`validate.py` 檢查連結與依賴表"). The check for this task:

**行為**：每個原本叫 controller 停下來問人的地方都改指向 `pausing.md`，而 `pausing.md` 完整涵蓋上面十項，連結都解得開，版本已調
**測試位置**：`python3 scripts/validate.py --base origin/HEAD` 加上一次 grep：`grep -rn '問人\|停下來' plugins/problem-router/skills/problem-router plugins/problem-router/skills/closing-a-plan`
**期望值來源**：spec 〈暫停與待決問題〉逐條、Global Constraints 引用的 SDD 三句原文
**必須抓到的破綻**：
- 某個「停下來問人」沒改，grep 還找得到它而且沒指向 `pausing.md`
- `pausing.md` 的連結或錨點寫錯，validate 報斷連結
- plugin 改了卻沒調版本，validate 報錯
- `pausing.md` 抄了 SDD 原文或某個 tracker 的指令

- [ ] **Step 2: Run the check to see it fail**

Run: `python3 scripts/validate.py --base origin/HEAD; grep -rn '問人\|停下來' plugins/problem-router/skills/problem-router plugins/problem-router/skills/closing-a-plan`
Expected: validate passes (nothing changed yet), and grep lists the current stop-and-ask lines (`spec-layer.md` frontier and code-review, `closing-a-plan/SKILL.md` item 2, `SKILL.md` 〈尺寸〉's "停下來說出來"). Record which of them are user decisions: 〈尺寸〉's line only announces a size change and stays as it is

- [ ] **Step 3: Write `pausing.md`, then the pointers, then bump the version and write the CHANGELOG entry**

The CHANGELOG entry follows the existing entries: what changed for a user of the plugin, and that already-configured repos need nothing yet (the tracker section arrives in a later entry of the same section with #26), ending with `(#25)`.

- [ ] **Step 4: Run the check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then the grep from Step 2
Expected: suite OK, validate OK, and every grep hit is either the 〈尺寸〉 line or points to `pausing.md`

- [ ] **Step 5: Commit**

```bash
git add plugins CHANGELOG.md
git commit -m "feat(problem-router): pause the ticket instead of the session"
```

### Task 2: manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, `docs/manual/problem-router/closing-a-plan.md`, and any other page under `docs/manual/` whose text Task 1 made false (check `docs/manual/problem-router/index.md`)

**Interfaces:**
- Consumes: Task 1's `pausing.md` headings

Topics and sources:
- `problem-router.md` 〈做什麼〉: what happens when something needs the user (ticket pauses, question on the tracker, session goes on). Source: `pausing.md` at HEAD, ADR 0001
- `problem-router.md` 〈升級注意〉: SDD restates its four stop cases in three places that `pausing.md` overrides, so a superpowers update that rewords or moves them needs `pausing.md` checked. Source: Global Constraints quotes
- `closing-a-plan.md` 〈做什麼〉 items 1, 2 and 5: new ruling format, pausing instead of stopping, rulings in the resolution comment. 〈升級注意〉's line about `Ruling:` format stays true but should name the extended format. Source: `closing-a-plan/SKILL.md` at HEAD

Write them per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md` and `plugins/problem-router/skills/linting-a-manual/readability.md`; link ADR 0001 where the reason is needed instead of restating it. The manual links only to ADRs, standards and other manual pages, never to the spec, plan or tickets.

- [ ] **Step 1: Write the pages**
- [ ] **Step 2: Check links**

Run the `check-links.py` command given in `page-rules.md` 〈連結的方向與斷連結〉, with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`
Expected: no broken links, no back-links

- [ ] **Step 3: Run the suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK

- [ ] **Step 4: Commit**

```bash
git add docs/manual
git commit -m "docs(manual): describe pausing a ticket"
```

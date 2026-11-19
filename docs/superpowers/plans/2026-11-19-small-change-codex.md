# Codex Review for a Small Change Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A small change's `mattpocock-skills:code-review` also runs Codex in parallel, its findings are handled like the spec layer's (classify, one fix dispatch, one scoped re-review that Codex joins when it fixed a Codex finding, comparisons), and what stays unfixed is kept on the small change's issue and pointed to from its PR.

**Architecture:** Skill text only, `codex-review.py` is unchanged: `review` already takes any `--spec` path and an optional `--plan`. `codex-review.md` gains the small change as a review point with its file names; SKILL.md 〈小變更〉 overrides the code-review step of `/mattpocock-skills:implement` and the PR body, reusing the spec layer's 〈findings 一次處理〉 and record by pointer with the names substituted.

**Tech Stack:** Markdown.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#review-點的整合`, extended by the user's decision recorded in #35 (2026-11-19: the small change gets Codex review too).

**Ticket:** #35
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #35)

- [ ] `codex-review.md` 把小變更的 code-review 列為 review 點，寫明範圍、`--spec` 的來源與輸出檔名，re-review 與比較做法的檔名也有
- [ ] SKILL.md〈小變更〉在 code-review 那一步連到它
- [ ] 小變更沒修的 findings 留在它的 issue 上，PR body 指向它
- [ ] `codex-review.md`〈沒有 sandbox 時的通知〉裡小變更要檢查的檔案是這些輸出檔
- [ ] `validate.py` 與完整測試套件是綠的
- [ ] `CHANGELOG.md` 補一行
- [ ] manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- **The review point**: the small change's `mattpocock-skills:code-review` (run by `/mattpocock-skills:implement` at its end) is a fourth row of `codex-review.md` 〈最終 review 與 code-review〉's table. `--base` is the long-lived mainline, `--spec` is the issue file below, no `--plan` (a small change has none). Codex starts in the same turn as Standards and Spec, and classification waits for all three. The Standards and Spec dispatches get `findings.md` 〈派 reviewer 時附上的回報欄位〉 as they already do
- **The issue file** `.superpowers/codex/issue-<n>-body.md`: Codex can't read the tracker, so before the first Codex call the controller saves the issue's body and its comments (read per `docs/agents/issue-tracker.md`) verbatim into this file. Comments are included because a small change's supplements and pause answers live there, never in the edited body. Written once; the re-review and comparisons reuse it, and a comparison's `## spec` section names this path
- **File names**, all under `.superpowers/codex/` at the root of the small change's worktree (folder and its `.gitignore` made with the existing snippet), `<n>` the small change's issue number:
  - review output: `issue-<n>.txt`
  - re-review: findings file `issue-<n>-fixes.md`, output `issue-<n>-fix.txt`, no `--brief`
  - comparison: `issue-<n>-compare-<k>.md` and `issue-<n>-compare-<k>.txt`
  - record draft: `issue-<n>-record.md`
- **Codex off**: a small change has no ledger, so like the spec layer it reads the latest Codex comment on its own issue (where 〈開工檢查〉 already records the choice) to decide whether to call Codex at the review, re-review and comparison
- **Findings handling**: exactly the spec layer's 〈findings 一次處理〉 (one fix dispatch with the complete list, one scoped re-review, residue rulings), with the issue in place of the spec issue. The last fix dispatch of a small change is that one, so 外觀 Minors go there. Other Minors and Minors only listed in the record are not compared, as at the spec layer
- **The record**: same shape and timing as `## spec 層 review 的紀錄` (draft created before classification with three 「無」 categories; posted after the re-review, or right after classification with no fix dispatch; the draft is the ledger after compaction), posted on the small change's issue with the heading `## 小變更 review 的紀錄`. Comparisons write their lines (and a 不採用 `Ruling:` line) there without `Task <N>: `
- **PR body** (SKILL.md 〈小變更〉 step 5): a section `## 沒有修的 findings` right after Summary lists the record's rulings, 誤報 and 沒修的其他 Minor, one per line, pointing to the `## 小變更 review 的紀錄` comment; 「無」 when empty. A small change has no 〈偏離〉 section, so its rulings go here, not split off
- **Bypass notice**: the small change checks `.superpowers/codex/issue-<n>.txt` and `issue-<n>-*.txt` (the latter matches the fix and compare outputs, never `issue-<n>0.txt`) before posting the record, and adds 「Codex 在這台機器上沒有 sandbox」 on its own last line after the three categories, as the spec layer does. The report that ends the small change says it once if the record has it. SKILL.md :57's "small change has no comment, check its own output files" becomes this
- Every rule lives in one file: Codex rules in `codex-review.md`, the record's shape and timing in `spec-layer.md` 〈收尾〉, the small-change flow in SKILL.md 〈小變更〉. SKILL.md points, it does not restate. The 50-minute rule stays only in `codex-review.md` 〈用量上限與逾時〉
- Places that enumerate review points or name the spec layer's record and now must include the small change: `findings.md` (the opening list, the Minor bullets, the closing paragraph on the record), `pausing.md` 〈不暫停的裁決〉's destinations, `codex-review.md` 〈比較做法〉 (step 2's Codex-off check, step 6's record, the compaction paragraph), 〈re-review〉's "三處都適用"
- Version: problem-router is already `0.4.0`; add one line to the top of `CHANGELOG.md` `## 2026-11-19` ending `(#35)`, saying already-configured repos need no change
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A small change whose code-review finds nothing: the record is still posted with 「無」 in each category, and the PR's `## 沒有修的 findings` says 「無」
- Compaction while Codex or the fixer runs: the controller finds its place from `issue-<n>-record.md` and `issue-<n>-fixes.md`, as the spec layer does from its draft
- A session that chose 不用 Codex: no Codex at the review, re-review or comparison, and the comparison goes to a subagent
- Issue 1 and issue 12 in one repo, or a spec 1 and a small change 1: no output file of one is read as the other's
- A small change paused for a human: the answer in an issue comment reaches Codex through the issue file

---

### Task 1: Skill text and CHANGELOG

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (〈最終 review 與 code-review〉 table and its Codex-off sentence, 〈re-review〉 table and "三處都適用", 〈比較做法〉 table, steps 2 and 6 and the compaction paragraph, 〈沒有 sandbox 時的通知〉)
- Modify: `plugins/problem-router/skills/problem-router/SKILL.md` 〈小變更〉 (step 3 override, step 5 PR section, the :57 sentence)
- Modify: `plugins/problem-router/skills/problem-router/findings.md`, `pausing.md`, and `spec-layer.md` only where a sentence would otherwise be false for a small change
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: `codex-review.py review` at HEAD (`--spec` required and repeatable, `--plan` optional, `--findings` without `--brief` allowed)

Every value in Global Constraints (file names, the record heading, the PR section name, the notice sentence) goes in verbatim.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then `grep -n 'spec 層\|spec issue' plugins/problem-router/skills/problem-router/{findings,pausing,codex-review}.md` and `grep -n '50 分鐘' plugins/problem-router/skills/problem-router/SKILL.md`
Expected: OK, OK; every spec-layer-only sentence about the record, Codex-off, comparisons or re-review either also covers the small change or is about something a small change doesn't have; SKILL.md has no `50 分鐘`

- [ ] **Step 3: Commit**

```bash
git add plugins/problem-router/skills/problem-router CHANGELOG.md
git commit -m "docs(problem-router): run Codex in a small change's code-review"
```

### Task 2: Manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, and any other page under `docs/manual/` the change makes false

**Interfaces:**
- Consumes: Task 1 at HEAD

**要寫的主題**：
- review 點多了小變更的 code-review (manual 說 review 點有三個的地方、Codex 範圍的清單)
- 小變更沒修的 findings 留在它的 issue 上那則 `## 小變更 review 的紀錄`，PR 的 `## 沒有修的 findings` 指向它
- 不用 sandbox 的說明落在哪些檔案，加上小變更的，小變更結束的報告讀它的紀錄

**對照來源**：SKILL.md〈小變更〉、`codex-review.md`、`findings.md`、`spec-layer.md`〈收尾〉 at HEAD

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and `check-links.py` scoped to `docs/manual` (`--orphan-exempt docs/manual/index.md --orphan-exempt docs/manual/dependencies.md`, `--no-link-to` for `docs/specs/`, `docs/superpowers/plans/`, `docs/spikes/`)
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(problem-router): describe Codex review in a small change"
```

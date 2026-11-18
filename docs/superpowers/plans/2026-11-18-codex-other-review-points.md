# Codex at the Other Review Points Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Codex reviews beside the subagent reviewers at the ticket layer's final review, the spec layer's code-review, and every re-review whose round fixed a Codex finding; with one ticket, the final review and code-review become one four-way review.

**Architecture:** `codex-review.py review` gains `--findings` and `--brief` for re-reviews, both passed to Codex as paths in `developer_instructions`. `codex-review.md` replaces its 〈其他 review 點〉 placeholder with the rules for each point; `ticket-layer.md`, `spec-layer.md` and `SKILL.md` point to it and carry the new one-ticket order.

**Tech Stack:** Python 3 standard library, `unittest`, Markdown, Codex CLI 0.169.0.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#review-點的整合` (the four review points, parallel start, the one-ticket merge; not 比較做法, which is #31) and `#codex-wrapper` (the `review` bullet's 「re-review 時再接受 findings 清單檔與 brief 路徑」), `#testing-decisions`, user stories 2, 4–9 and 14.

**Ticket:** #30
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #30)

- [ ] ticket 層最終 review：Codex 用 `--base <integration branch>`，帶 spec (含錨點) 與這張的 plan
- [ ] spec 層 code-review：Codex 用 `--base <長期主線>`，帶 spec 與 spec 底下每張 ticket 的 plan
- [ ] re-review：只在那一輪修正含 Codex 的 finding 時叫 Codex，用 `--base <FIX_BASE>`，`developer_instructions` 帶這輪要確認的 findings 與 brief 路徑，回報每條改好了沒與有沒有新的破壞
- [ ] 只有一張 ticket 時，SDD 最終 reviewer、Standards、Spec、Codex 四路平行，之後一次 fix dispatch、一次 re-review，SKILL.md 寫的疊層順序跟著改
- [ ] wrapper 新增的參數在命令列介面測試
- [ ] `spec-layer.md` 的 code-review 處用一行指到 Codex review 的規則
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- Script: `plugins/problem-router/skills/problem-router/codex-review.py`, standard library only. Contracts from #28 and #29 stay: the first stdout line is the status, flushed before stderr; exit 0 for every status, exit 2 for a usage error; `--spec` required and repeatable, `--plan` repeatable; every argument non-empty; `main` keeps `stopping_codex_on_termination()` around every subcommand. Premises: the #29 comment on #30 (`https://github.com/timsu92/agent-skills/issues/30#issuecomment-6992453647`)
- New `review` arguments (spec 〈Codex wrapper〉): `--findings <path>`, optional, at most once; `--brief <path>`, optional, at most once, and valid only together with `--findings`. Each must name an existing file, otherwise the script exits 2 through `argparse` with a message, because a re-review whose list Codex can't read would silently become a general review
- With `--findings`, `developer_instructions` lists the two paths under the existing 「這次 review 的背景文件」 list, labelled exactly `- **findings**：<path>` and `- **brief**：<path>` (same form as `- **spec**：`). It adds a paragraph beginning exactly `這是修正之後的 re-review：`, which asks Codex to report, for every finding in the findings file, whether it is fixed, and then whether this round's fix broke anything new. The reviewer-fields block stays, because new breakage gets the same fields. Without `--findings`, neither the labels nor that paragraph appears. Paths only, never file contents (story 9)
- Review points (spec 〈review 點的整合〉 table):

  | point | `--base` | `--spec` / `--plan` | output file |
  |---|---|---|---|
  | ticket-layer final review | the integration branch (`**Base:**`) | the plan's **Spec:** paths with anchors; this plan | `<workspace>/codex-final.txt` |
  | spec-layer code-review | the long-lived main line | the spec; every plan under the spec (by `**Spec:**`) | `.superpowers/codex/spec-<spec issue>.txt` |
  | one-ticket merged review | the long-lived main line | as the final review | `<workspace>/codex-final.txt` |
  | re-review, only when that round fixed a Codex finding | `<FIX_BASE>` | as the point it re-reviews, plus `--findings`, `--brief` | `<workspace>/codex-task-<N>-fix<k>.txt`, `<workspace>/codex-final-fix.txt`, `.superpowers/codex/spec-<spec issue>-fix.txt` |

  `<workspace>` is the plan's SDD workspace. The spec layer has no workspace, so its files go in `.superpowers/codex/` at the root of the integration branch's checkout, created with a `.gitignore` holding `*` when missing, so they never show in `git status`
- Findings file: the controller writes the exact list it hands the fixer to a file before the fix dispatch: `<workspace>/fix-<N>-<k>.md` for task round k, `<workspace>/final-fixes.md` for the final fix wave, `.superpowers/codex/spec-<spec issue>-fixes.md` for the spec layer. `--brief` is the task brief (`task-<N>-brief.md`) for a task re-review and is omitted where the findings file is the fixer's only brief
- Parallel start and wait (spec, story 4–5): Codex starts in the background in the same turn the subagent reviewers are dispatched; fixing starts only when every reviewer and Codex are back (or Codex reported `skipped`). A Codex-only re-review is never run: Codex joins the scoped re-review, it doesn't replace it. A round whose findings are all from subagents doesn't call Codex (story 7)
- One ticket (story 14): SDD's final reviewer, `mattpocock-skills:code-review`'s Standards and Spec agents, and Codex run as four parallel reviewers, then one fix dispatch with the complete classified list and one scoped re-review. SDD's own final review isn't run separately. The order in `SKILL.md` 〈一張 ticket 時兩層疊成一層〉 becomes: SDD's task loop, the merged review, `problem-router:closing-a-plan`, spec-layer tests, `superpowers:finishing-a-development-branch` opening the PR
- "Codex off for this session" applies at every point: with a ledger, its `Override:` line; at the spec layer, the latest Codex comment on the spec issue (`codex-review.md` 〈開工檢查〉)
- All Codex rules live in `codex-review.md`; `ticket-layer.md` and `spec-layer.md` point to it in one line at each point (spec 〈review 點的整合〉 first bullet). The ledger `Override:` line in `ticket-layer.md` gains the final-review and re-review rule so it survives compaction (premise from #28)
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-18` ending `(#30)`
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A re-review where Codex was `skipped` in the first review: no Codex finding exists, so the re-review doesn't call Codex
- A fix round mixing Codex and subagent findings: Codex is called with the whole round's list, not only its own findings, because the fixer worked from the whole list
- The spec layer after every ticket workspace is gone: the output and findings files still have a fixed, git-ignored home that survives compaction
- One ticket: nothing in `ticket-layer.md`, `spec-layer.md`, `SKILL.md`, `findings.md` or the manual still says SDD's final review runs on its own first, or that there are two fix waves
- `--brief` given without `--findings`, or a path that doesn't exist: exit 2, never a review

---

### Task 1: Re-review inputs in the script

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py`
- Modify: `tests/problem-router/problem-router/test_codex_review.py` (the fake at `fakes/codex` already records argv)

**Interfaces:**
- Consumes: `developer_instructions(specs, plans)`, `build_review_args(scope, specs, plans, container)`, `main(argv)` at the base of this branch
- Produces: `review --findings <path> [--brief <path>]`, used by Task 2's rules

- [ ] **Step 1: Write the failing tests, one behaviour at a time**

**行為**：re-review 時 Codex 拿到這輪 findings 與 brief 的路徑和確認每條的要求，一般 review 不會拿到，參數錯了不跑 review
**測試位置**：wrapper 的命令列介面，假的 `codex` 在 `fakes/` (spec〈Testing Decisions〉)
**期望值來源**：Global Constraints 的標籤 `- **findings**：`、`- **brief**：` 與開頭 `這是修正之後的 re-review：`，測試自己寫的暫存檔路徑與內容
**必須抓到的破綻**：
- 給了 `--findings` 卻沒把路徑或 re-review 那段放進 `developer_instructions`
- 沒給 `--findings` 也出現 re-review 那段
- 把 findings 檔的內容貼進去而不是路徑
- `--brief` 沒有 `--findings`、檔案不存在或空字串時照跑 review 而不是結束碼 2
- 加了新參數之後 spec、plan 路徑或回報欄位從 `developer_instructions` 消失

- [ ] **Step 2: Run them and watch them fail**

Run: `python3 -m unittest discover -s tests -p 'test_codex_review.py' -v`
Expected: the new tests FAIL or ERROR, the existing ones pass

- [ ] **Step 3: Implement, one test at a time**
- [ ] **Step 4: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK with 185 + the new tests (state the number), validate OK

- [ ] **Step 5: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router
git commit -m "feat(problem-router): pass a re-review's findings and brief to Codex"
```

### Task 2: Rules for each review point

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (〈呼叫腳本〉 gains the two arguments; 〈其他 review 點〉 is replaced by sections for the final review and code-review, the re-review, and the one-ticket merged review, following the shape of 〈task review〉: numbered steps, the command, the output file, a completion criterion)
- Modify: `plugins/problem-router/skills/problem-router/ticket-layer.md` (the `Override:` line; a one-line pointer where SDD's final review and re-reviews run; the one-ticket case moves SDD's final review into `spec-layer.md` 〈收尾〉)
- Modify: `plugins/problem-router/skills/problem-router/spec-layer.md` (〈收尾〉 step 1: one line to `codex-review.md`; the one-ticket paragraph becomes the four-way review with one fix dispatch and one re-review)
- Modify: `plugins/problem-router/skills/problem-router/SKILL.md` (〈一張 ticket 時兩層疊成一層〉 order; the three-layer diagram if it states the order)
- Modify: `plugins/problem-router/skills/problem-router/findings.md` only where a sentence becomes false (e.g. which fix dispatch is "the last" with one ticket)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: Task 1's `--findings` and `--brief` at HEAD; the existing 〈task review〉, 〈Codex 的等級〉, 〈用量上限與逾時〉 sections

Every value in Global Constraints (bases, output and findings file names, `.superpowers/codex/` and its `.gitignore`, when Codex joins a re-review, the one-ticket order) goes in verbatim. Read `docs/agents/workflow.md` for this repo's conventions before writing.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then `grep -n '其他 review 點\|還沒有規則\|只有 subagent reviewer' plugins/problem-router/skills/problem-router/*.md`
Expected: OK, OK, and no line left saying a review point has no Codex rule

- [ ] **Step 3: Commit**

```bash
git add plugins/problem-router/skills/problem-router CHANGELOG.md
git commit -m "docs(problem-router): run Codex at the final review, code-review and re-reviews"
```

### Task 3: Manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, and any other page under `docs/manual/` the change makes false

**Interfaces:**
- Consumes: Tasks 1–2 at HEAD

**要寫的主題**：
- `problem-router.md` 講 Codex 的段落 (現在寫「目前只有 SDD 的 task review 會跑它」)：改寫成每個 review 點都跑，各點的範圍，re-review 何時叫 Codex
- 一張 ticket 時的順序：四路平行、一次 fix dispatch、一次 re-review，找出 manual 裡所有講疊層順序的地方 (`grep -rn '一張 ticket' docs/manual`)
- 〈升級注意〉若有提到 `review` 的參數，補上 `--findings`、`--brief`

**對照來源**：`codex-review.md`、`ticket-layer.md`、`spec-layer.md`、`SKILL.md` 與 `codex-review.py` 的 `main` at HEAD

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(problem-router): describe Codex at every review point in the manual"
```

## 執行紀錄

- **Task 1**：`4e7f116`，`review` 多了 `--findings` 與 `--brief`，10 支測試。task review 沒有 Critical 或 Important
- **Task 2**：`89a8805`，`codex-review.md` 的〈最終 review 與 code-review〉〈re-review〉〈只有一張 ticket 時〉與各檔的指標。task review (opus) 抓到兩個 Important，第 1 輪在 `8dec0b1` 修掉。第一個是 ledger 的 `Override:` 文字少了結尾的反引號，讀不出要抄到哪裡，這是 controller 派工時要求刪掉那個反引號造成的。第二個是只有一張 ticket 時不單獨跑最終 review 的規則不在 `Override:` 裡，壓縮之後會照 SDD 原文多跑一次 fix wave
- **Task 3**：`e1a84c2`，manual 的 Codex 段落、一張 ticket 時的順序，以及 `dependencies.md` 從 #28 就過期的一句
- **最終 review** (opus)：1 個 Important，在 `777eecc` 修掉。Codex 要不要加入 re-review 取決於那一輪有沒有修 Codex 提的 finding，但這件事沒有寫在任何地方，壓縮之後判斷不了。現在 findings 檔裡 Codex 提的每一條都標 `(Codex)`，上一輪 re-review 裡 Codex 報的也標，`Override:` 那句也指到〈re-review〉。同一次 (`777eecc`、`5c4c057`) 也修了所有外觀 Minor，scoped re-review 沒有新的問題
- **裁決**：
  - spec 層的 Codex 輸出與 findings 檔放在 integration branch checkout 的 `.superpowers/codex/`，目錄裡放一個內容是 `*` 的 `.gitignore`。spec 層在 `problem-router:closing-a-plan` 刪掉每張的 workspace 之後沒有 SDD workspace，而壓縮之後要靠固定的路徑找回結果，scratchpad 撐不過 session。錯了的代價是 `codex-review.md` 改一個目錄名
  - `--findings` 與 `--brief` 指的檔案不存在時結束碼 2。spec 只說 wrapper 接受這兩個參數，不檢查的話 Codex 讀不到清單，re-review 會安靜地變成一般 review。錯了的代價是拿掉檢查與一支測試
  - `--brief` 只在 task 的 re-review 帶，最終 review 與 code-review 的修正者沒有另外的 brief，清單本身就是它的說明
  - Codex 與 subagent 都提的重複 finding 算 Codex 提的，那一輪 re-review 要叫 Codex，因為 Codex 也要確認它提的有改好
  - 只有一張 ticket 時，`Override:` 那一行另外加一句「task 迴圈做完不跑 SDD 的最終 review」，多張 ticket 時不加
  - re-review 給 Codex 的說明開頭從 plan 指定的「這是修正之後的 re-review：」改成「這是修正之後的 re-review，」。冒號不在列舉前也不在粗體標題後，違反寫作規則，規則比 plan 的措辭優先
- **留著的 Minor**：
  - 只有一張 ticket 時，SDD 的最終 review 不單獨跑，所以 SDD 收尾那則〈Rulings I made〉訊息會不會送出沒寫清楚。裁決仍會經過 `problem-router:closing-a-plan` 第 5 項與 PR 的〈偏離〉到人手上
  - `.superpowers/codex/` 在 spec 的 PR 之後不會清掉，它被 git 忽略，檔名帶 spec issue 編號，不會互相覆蓋
  - `spec-layer.md`〈收尾〉第 1 步重述了 Codex 的等待、等級對應與加入條件，超出 spec 要的一行指標，目前與 `codex-review.md` 一致，只有之後漂移的風險
  - `codex-review.md`〈re-review〉步驟 1 說清單「原樣」寫進檔案，同一步又要加 `(Codex)` 標記
  - `ticket-layer.md` 的 `Override:` 裡 re-review 那句逗號太多

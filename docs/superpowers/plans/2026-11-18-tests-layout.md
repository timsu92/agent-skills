# Tests by Plugin and Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move every test under `tests/` into a folder that mirrors what it tests, and document the placement rule.

**Architecture:** `tests/<plugin>/<skill>/` mirrors `plugins/<plugin>/skills/<skill>/`, `tests/scripts/` mirrors the repo-level `scripts/`. Every folder gets an empty `__init__.py` so `unittest discover` walks into it. The suite command stays `python3 -m unittest discover -s tests`.

**Tech Stack:** Python 3 `unittest`, Markdown.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#測試的位置` (user stories 52–54) and `#測試的位置-1` (Implementation Decisions), plus the 〈測試搬家〉 line of Testing Decisions.

**Ticket:** #24
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #24)

- [ ] 測 skill 的測試在 `tests/<plugin>/<skill>/`，測 repo 層級 `scripts/` 的測試在 `tests/scripts/`，現有五支都搬好，寫死的腳本路徑跟著改
- [ ] 每一層資料夾都有 `__init__.py`
- [ ] 搬家前後各跑一次完整測試套件，測試數量相同
- [ ] 完整測試套件的指令不變，而且是綠的
- [ ] `docs/agents/workflow.md` 新增〈測試檔的位置〉：對應規則、共用檔案放在用到它的測試最近的共同上層 (只有自己用放旁邊，有 sibling 也用就往上搬，只有 child 用就往下搬)、沒有 `__init__.py` 時 `unittest discover` 安靜地少跑測試

## Global Constraints

- Suite command, unchanged: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD` (`docs/agents/workflow.md`〈測試指令〉)
- Baseline before the move: `Ran 126 tests` (measured on `4c5a567`, 2026-11-18)
- Without `__init__.py` a folder is skipped silently (`Ran 0 tests`): evidence in the spec's 〈測試的位置〉 Implementation Decisions line
- The placement rule belongs to this repo only: it goes in `docs/agents/workflow.md`, never in a problem-router skill file (spec 〈測試的位置〉)
- Commit messages: Conventional Commits, English, no issue number, no attribution lines (`docs/agents/workflow.md`〈commit 與 PR〉)

## Review Focus

- A folder missing `__init__.py` makes the suite smaller yet still green: the count must be compared, not just the exit status
- Hyphenated package names (`doc-formats`, `problem-router`, `linting-a-manual`) must still be discovered
- `tests/scripts/` is a package named `scripts`, the same name as the repo-level folder the tests add to `sys.path`: imports of `validate` and `check_third_party` must still resolve to the real scripts
- Manual pages that name a test file by path (`docs/manual/doc-formats/checking-drawio-diagrams.md`, `docs/manual/doc-formats/writing-obsidian-markdown.md`) must point at the new paths

---

### Task 1: Move the tests and document where tests go

**Files:**
- Move (`git mv`):
  - `tests/test_check_drawio_overlap.py` → `tests/doc-formats/checking-drawio-diagrams/`
  - `tests/test_pdf_rect.py` → `tests/doc-formats/writing-obsidian-markdown/`
  - `tests/test_check_links.py` → `tests/problem-router/linting-a-manual/`
  - `tests/test_validate.py`, `tests/test_check_third_party.py` → `tests/scripts/`
- Create: empty `__init__.py` in `tests/` and in every new folder above
- Modify: the `SCRIPT = ...` / `sys.path.insert(...)` line at the top of each moved test, so it still reaches the repo root from the new depth
- Modify: the two manual pages named in Review Focus
- Modify: `docs/agents/workflow.md`, new section 〈測試檔的位置〉 after 〈測試指令〉

**Interfaces:**
- Consumes: nothing
- Produces: the folder `tests/problem-router/` with `__init__.py`, which ticket #28 extends with `tests/problem-router/problem-router/`

- [ ] **Step 1: Record the baseline**

Run: `python3 -m unittest discover -s tests 2>&1 | tail -3`
Expected: `Ran 126 tests` and `OK`

- [ ] **Step 2: Move the files and add `__init__.py`**

The suite count is this task's test: no new test file is written, because the behaviour under test is "the suite runs exactly the same tests".

**行為**：搬家後 `unittest discover -s tests` 跑到的測試與搬家前完全相同
**測試位置**：完整測試套件本身 (spec 〈Testing Decisions〉的〈測試搬家〉)
**期望值來源**：Step 1 量到的 126，以及搬家前後 `-v` 輸出的測試名稱清單 (只比對 `test_xxx (… .ClassName.test_xxx)` 的最後兩段)
**必須抓到的破綻**：
- 任一層少了 `__init__.py` → 數量變少
- `SCRIPT` 的層數算錯 → `FileNotFoundError` 或 import 失敗
- `tests/scripts/` 的 package 名稱遮住 repo 的 `scripts/` → `import validate` 失敗
- 漏搬一支 → 名稱清單不同

- [ ] **Step 3: Run the suite and compare**

Run: `python3 -m unittest discover -s tests 2>&1 | tail -3` and diff the sorted test-name lists from before and after.
Expected: `Ran 126 tests`, `OK`, and an empty diff. Also confirm `ls tests/*.py` lists only `__init__.py`.

- [ ] **Step 4: Update the two manual pages**

Replace the old test paths with the new ones; nothing else on those pages changes.

- [ ] **Step 5: Write 〈測試檔的位置〉 in `docs/agents/workflow.md`**

Content, in the file's existing style (繁體中文, the user's writing rules in `~/.claude/CLAUDE.md` 〈寫作〉 do not reach a subagent, so: half-width `()` and `/`, no ending punctuation on list items, a colon only after a bold title or before a list):
- the mapping `plugins/<plugin>/skills/<skill>/` → `tests/<plugin>/<skill>/`, `scripts/` → `tests/scripts/`
- a file shared by tests (for example a fake `codex`) sits in the nearest common parent of the tests that use it: used only by one test, beside it; a sibling needs it too, move it up; only children use it, move it down
- every folder needs an empty `__init__.py`, because `unittest discover` skips a folder without one and the suite stays green with fewer tests

- [ ] **Step 6: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: `Ran 126 tests`, `OK`, and validate prints no error

- [ ] **Step 7: Commit**

```bash
git add -A tests docs
git commit -m "test: group tests by the plugin and skill they cover"
```

## 執行紀錄

- **Task 1**：照 plan 完成，`7001c5a`。搬家前後都是 `Ran 126 tests`，排序後的測試名稱清單相同。task review 通過，沒有 Critical、Important
- **最終 review**：可以 merge。三筆 Minor 都是 `docs/agents/workflow.md`〈測試檔的位置〉的措辭，在 `6606b9e` 一起修掉：「同層的另一支」會被讀成同一個資料夾裡的另一支測試，改成「隔壁資料夾的測試」，拿掉沒有根據的「後來」，「套件」改成「測試套件」
- **裁決**：`6606b9e` 只改兩行措辭，而且照最終 review 建議的字句改，所以由 controller 讀 diff 確認，沒有另派 re-review。錯了的代價是措辭的瑕疵留到 spec 層的 code-review 才被抓到
- **最終 review 的實測**：拿掉 `tests/scripts/__init__.py` 時跑 34 支、拿掉 `tests/doc-formats/__init__.py` 時跑 103 支，結果都是 OK。所以只有比對測試數量抓得到漏放 `__init__.py`，#28 新增 `tests/problem-router/problem-router/` 時也要比對

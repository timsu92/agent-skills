# Codex in the Task Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every ticket-layer task review runs Codex beside the task reviewer, through a wrapper problem-router ships; work checks at the start that Codex can run and asks the user when it can't.

**Architecture:** A standard-library Python script beside the problem-router skill, `codex-review.py`, with subcommands `check` and `review`, prints a status line and then Codex's own text. A new skill file, `codex-review.md`, holds every rule about Codex reviews; `ticket-layer.md`, `spec-layer.md` and `SKILL.md` 〈小變更〉 point to it in one line each. The reviewer-fields paragraph is read at run time from `findings.md`, so it exists once.

**Tech Stack:** Python 3 standard library, `unittest`, Markdown, Codex CLI 0.169.0.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#codex-wrapper` and `#review-點的整合` (Implementation Decisions; this ticket covers the `check` and `review` subcommands, the start-of-work check, the task review point, and the P-level mapping in `#reviewer-的回報欄位`), `#testing-decisions`, user stories 1, 3–5, 8–13, 17–20 and 25. Evidence: `docs/spikes/2026-11-18-codex-review-cli.md` and `docs/spikes/2026-11-18-inside-codex-env.md`.

**Ticket:** #28
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #28)

- [ ] 先實測 Codex 執行的子程序裡哪個環境變數能判斷「跑在 Codex 裡」，結果寫成新的 spike
- [ ] wrapper 的 `check`：沒裝、沒登入回報 `unavailable` 並附原因，跑在 Codex 裡回報 `skipped inside-codex`
- [ ] wrapper 的 `review`：接受 `--base` 或 `--commit` 與 spec、plan 路徑。每次都帶 CLAUDE.md 備用檔名，spec 與 plan 路徑和 Critical、Important 的三個回報欄位放進 `developer_instructions`。只在 container 裡加 bypass 參數，host 上用 read-only sandbox。第一行是狀態，之後原樣輸出 Codex 的文字
- [ ] 以上行為都在 wrapper 的命令列介面測試，PATH 最前面放假的 `codex` 記錄收到的參數，測試放在 #24 定的位置
- [ ] 開工檢查：spec 層開 integration branch 之前、小變更開 worktree 之前跑一次 `check`。`unavailable` 時停下整個 session 問人要安裝、登入還是不用 Codex 繼續，選了不用之後這個 session 不再呼叫、不再問。中途才 `unavailable` 時也停下來問。`skipped` 時安靜地略過
- [ ] task review：Codex 用 `--base <task 的 BASE>`，與 task reviewer 同時開始，兩邊都回來才進第 1 輪修正
- [ ] Codex 的 P0、P1 當 Critical，P2 當 Important，P3 當 Minor，再走 #27 的分類
- [ ] Codex review 的規則只寫在一份新的 skill 文件裡，`ticket-layer.md` 的 task review 處用一行指過去
- [ ] 依賴與升級矩陣的 manual 列出 Codex CLI，當作選用的外部工具
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

The first criterion is done: `docs/spikes/2026-11-18-inside-codex-env.md` (commit `3de60c2`).

## Global Constraints

- Script: `plugins/problem-router/skills/problem-router/codex-review.py`, Python 3 standard library only, executable, invoked as `python3 <skill-dir>/codex-review.py <subcommand> ...`. Out of scope here: `compare` (#31), rate-limit wait and the 30-minute timeout (#29), re-review inputs `--findings`/`--brief` and the other review points (#30)
- Output contract (spec 〈Codex wrapper〉): the first stdout line is the status, then Codex's text unparsed. Status lines, exact: `ok`, `unavailable not-installed`, `unavailable not-logged-in`, `skipped inside-codex`, `skipped error`. The exit code is 0 for every status, so the controller reads the first line; a usage error (bad arguments) exits 2 through `argparse`
- `check`, in this order: inside Codex when `CODEX_THREAD_ID` or `CODEX_SESSION_ID` is non-empty → `skipped inside-codex` (spike `2026-11-18-inside-codex-env.md`); no `codex` on `PATH` → `unavailable not-installed`; `codex login status` exits non-zero → `unavailable not-logged-in` (same spike: exit 1 "Not logged in", exit 0 "Logged in using ChatGPT"); else `ok`. `review` runs the same check first and returns its status when it is not `ok`
- `review` arguments: exactly one of `--base <ref>` / `--commit <sha>`; `--spec <path[#anchor]>` required; `--plan <path>` repeatable
- Every `codex` call carries `-c 'project_doc_fallback_filenames=["CLAUDE.md"]'` (spike `2026-11-18-codex-review-cli.md` 〈CLAUDE.md 的對照組〉)
- `--base` cannot take a prompt (same spike), so the spec path, plan paths and the reviewer-fields paragraph go in `-c developer_instructions=<text>`. The paragraph is the fenced block under `findings.md` 〈派 reviewer 時附上的回報欄位〉, read at run time from the `findings.md` beside the script; the text adds that Codex's P0–P2 are the Critical and Important it applies to. If that block can't be found the script fails loudly (non-zero exit, message on stderr), because a silent omission would drop the fields
- Sandbox: in a container (`/.dockerenv` or `/run/.containerenv` exists) add `--dangerously-bypass-approvals-and-sandbox`; elsewhere never add it and pass `-c 'sandbox_mode="read-only"'`. **Assumption**: `codex exec review` accepts `sandbox_mode` through `-c` (`codex exec review --help` lists `-c` but not `-s`); Task 1 verifies it in Docker before relying on it
- The review command is `codex exec review <scope> <-c options> [bypass] -o <tmpfile>`; Codex's text is the `-o` file's content (`--output-last-message`, listed in `codex exec review --help` for 0.169.0). Non-zero exit or an empty file → `skipped error`
- Tests: `tests/problem-router/problem-router/test_codex_review.py`, with the fake CLI at `tests/problem-router/problem-router/fakes/codex` (spec 〈Testing Decisions〉; `docs/agents/workflow.md` 〈測試檔的位置〉: every folder gets an `__init__.py`, compare the suite count before and after, today `Ran 126 tests`). The fake records its argv and answers from a script given by environment variables. Container detection is replaced with `unittest.mock` after importing the module the way `tests/problem-router/linting-a-manual/test_check_links.py` does; no test waits
- Codex levels map P0, P1 → Critical, P2 → Important, P3 → Minor, then `findings.md` 〈分類與處理〉 classifies them with the subagent findings (a finding both raise is 重複)
- Start-of-work check: before the spec layer opens its integration branch, and before a small change opens its worktree. `unavailable` stops the whole session and asks the user: install, log in, or carry on without Codex. Carrying on without Codex holds for the rest of the session: record it in the ledger's `Override:` line so it survives compaction. `unavailable` in the middle of a session also stops and asks. `skipped` is passed over silently. `inside-codex` means never call and never ask
- Task review: `review --base <the task's BASE> --spec <plan's **Spec:**> --plan <plan file>` starts at the same time as the task reviewer dispatch (in the background); the first fix round starts only when both are back or Codex reported `skipped`
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-18` ending `(#28)`
- Skill files are published: no absolute paths; refer to the script as `codex-review.py` beside the skill, invoked through the skill's own directory
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- On the host the bypass flag must never appear, whatever else fails (story 11); an exception while detecting a container must fall to "not a container"
- A Codex failure that is not "not installed" or "not logged in" (network, crash, empty output) must be `skipped error`, never `unavailable`, so the session is not stopped for a transient fault (story 20, spike: no CA certificates gave exit 1)
- The status line must be first even when Codex prints to stdout or stderr itself; Codex's own progress output must not leak before it
- Paths in `developer_instructions` reach Codex as given (with the anchor), and the spec text itself is never inlined (story 9)
- The `Override:` ledger line must carry "Codex off for this session" when the user chose that, so a compacted controller doesn't ask again

---

### Task 1: The wrapper and its tests

**Files:**
- Create: `plugins/problem-router/skills/problem-router/codex-review.py`
- Create: `tests/problem-router/problem-router/__init__.py`, `tests/problem-router/problem-router/test_codex_review.py`, `tests/problem-router/problem-router/fakes/codex` (executable; `fakes/` gets no `__init__.py` because it holds no tests)

**Interfaces:**
- Produces: the CLI above. `codex-review.md` (Task 2) and #29–#31 call it; #29 adds rate-limit and timeout statuses, #30 adds `--findings`/`--brief`, #31 adds `compare`. Keep `check`'s and `review`'s logic in functions those tickets can extend: `detect(env) -> str | None` (the non-`ok` status or `None`), `in_container() -> bool`, `build_review_args(scope, spec, plans, container) -> list[str]`, `run_review(argv) -> (status, text)`

- [ ] **Step 1: Verify the sandbox assumption**

In Docker (`ubuntu:24.04`, `ca-certificates`, the Codex release mounted read-only, `auth.json` copied in as in the spike), in a throwaway git repo with one commit on top of a base, run `codex exec review --base <base> -c 'sandbox_mode="read-only"' -c 'project_doc_fallback_filenames=["CLAUDE.md"]' -o out.txt` and check it is accepted and produces a review. Never run Codex on the host.
Expected: exit 0 and a non-empty `out.txt`. If `-c sandbox_mode` is rejected, use `codex exec -s read-only review ...` instead and record the ruling

- [ ] **Step 2: Write the failing tests, one behaviour at a time**

**行為**：wrapper 的命令列介面依環境回報正確的狀態，並組出正確的 `codex` 參數
**測試位置**：`tests/problem-router/problem-router/test_codex_review.py`，假的 `codex` 在旁邊的 `fakes/` (spec〈Testing Decisions〉)
**期望值來源**：Global Constraints 的狀態字串、spike 的 `codex login status` 結束碼、`codex exec review --help` 的旗標名稱
**必須抓到的破綻**：
- PATH 上沒有 `codex` 卻回報 `ok`，或回報 `skipped`
- `codex login status` 結束碼 1 卻回報 `ok`
- `CODEX_THREAD_ID` 有值卻照樣呼叫 Codex
- host 上出現 `--dangerously-bypass-approvals-and-sandbox`，或 container 裡沒有它
- 漏了 CLAUDE.md 備用檔名、`developer_instructions` 裡沒有 spec 或某個 plan 的路徑、或沒有回報欄位那一段
- Codex 失敗 (非零結束碼或空輸出) 時回報 `unavailable` 或 `ok`
- 狀態行不在第一行，或 Codex 的文字被改動

Cover each 破綻 with its own test; check the anti-patterns in `ticket-layer.md` 〈測試的紀律〉 (implementation-coupled, tautological, horizontal slicing).

- [ ] **Step 3: Run them and watch them fail**

Run: `python3 -m unittest tests.problem-router.problem-router.test_codex_review -v` from `tests/` (or `python3 -m unittest discover -s tests -p 'test_codex_review.py' -v`)
Expected: FAIL / ERROR because `codex-review.py` doesn't exist yet

- [ ] **Step 4: Implement `codex-review.py`, one test at a time**

- [ ] **Step 5: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK with 126 + the new tests (state the number), validate OK

- [ ] **Step 6: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router
git commit -m "feat(problem-router): codex-review.py checks Codex and runs a review"
```

### Task 2: `codex-review.md` and the pointers to it

**Files:**
- Create: `plugins/problem-router/skills/problem-router/codex-review.md`
- Modify: `plugins/problem-router/skills/problem-router/ticket-layer.md` (task review: one line pointing to `codex-review.md`; the `Override:` ledger line gains Codex: the task review runs it, P-level mapping, and "Codex off" when the user chose so)
- Modify: `plugins/problem-router/skills/problem-router/spec-layer.md` (〈開 integration branch〉: run the start-of-work check first, one line)
- Modify: `plugins/problem-router/skills/problem-router/SKILL.md` (〈小變更〉 step 2: the start-of-work check before the worktree, one line)
- Modify: `CHANGELOG.md` (one line in `## 2026-11-18`)

**Interfaces:**
- Consumes: Task 1's CLI; `findings.md` 〈分類與處理〉; `pausing.md` (the start-of-work stop is a session stop the user asked for, not a ticket pause, so it does not go through `pausing.md`)
- Produces: `codex-review.md` headings #29 and #30 extend: one for the start-of-work check, one for the statuses and what the controller does with each, one for the task review point. Keep one heading per topic

`codex-review.md` covers, each once: how to call the script; the statuses and the controller's action for each; the start-of-work check and the session-wide "Codex off" choice; the task review point (Global Constraints' command, parallel start, wait for both); the P-level mapping into `findings.md`. Source: spec 〈review 點的整合〉, 〈Codex wrapper〉, user stories 17–20.

- [ ] **Step 1: Verification spec**

Skill text has no unit tests (spec 〈Testing Decisions〉).
**行為**：每個 review 點與開工的位置，離 controller 最近的文字都指向 `codex-review.md`
**測試位置**：`python3 scripts/validate.py --base origin/HEAD` 與 `grep -n 'codex-review' plugins/problem-router/skills/problem-router/*.md`
**期望值來源**：spec〈review 點的整合〉、Global Constraints
**必須抓到的破綻**：
- task review、開 integration branch、小變更開 worktree 三處有一處沒指向 `codex-review.md`
- `Override:` 行沒提 Codex
- `codex-review.md` 把 `skipped` 寫成要告訴使用者，或把中途的 `unavailable` 寫成略過

- [ ] **Step 2: Write `codex-review.md`, the pointers and the CHANGELOG line**
- [ ] **Step 3: Run the checks**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then the grep
Expected: OK, OK, hits in `ticket-layer.md` (task review and `Override:`), `spec-layer.md`, `SKILL.md`

- [ ] **Step 4: Commit**

```bash
git add plugins CHANGELOG.md
git commit -m "feat(problem-router): Codex joins the task review"
```

### Task 3: manual

**Files:**
- Modify: `docs/manual/dependencies.md` (Codex CLI as an optional external tool: what uses it, what happens without it)
- Modify: `docs/manual/problem-router/problem-router.md` (〈做什麼〉 Codex at the task review and the start-of-work check; 〈依賴〉 Codex CLI optional; 〈升級注意〉 the Codex CLI flags the script relies on)

**Interfaces:**
- Consumes: Tasks 1–2 at HEAD

Sources: `codex-review.py`, `codex-review.md`, both spikes. Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`; the manual links only to ADRs, standards and other manual pages (spikes are frozen: name them as code text if needed).

- [ ] **Step 1: Write the pages**
- [ ] **Step 2: Check links and run the suite**

Run: the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`; then `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: no findings, OK, OK

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(manual): Codex CLI as an optional reviewer"
```

## 執行紀錄

- **實測**：判斷「跑在 Codex 裡」的環境變數寫成 `docs/spikes/2026-11-18-inside-codex-env.md` (`3de60c2`)。Task 1 在 Docker 裡確認 `codex exec review` 接受 `-c sandbox_mode="read-only"`，controller 另外確認 `review --base <SHA>` 可用 (回 `ok` 並找出預先埋的 P1 bug)
- **Task 1**：`a56e107`，`codex-review.py` 與 25 支測試。task review (opus) 抓到兩個 Important，第 1 輪在 `8f6c2e0` 修掉：stderr 與 stdout 合併時狀態行不在第一行，以及 Codex 的 sandbox 起不來 (stderr 有 `bwrap:` 開頭的行) 時仍回報 `ok`
- **Task 2**：`50f52c4`，`codex-review.md` 與各處指標。task review (opus) 抓到兩個 Important，第 1 輪在 `86c62de` 修掉：「不用 Codex」在第一份 ledger 開出來之前與兩張 ticket 之間沒地方留，以及 ledger 的 `Override:` 行沒寫「兩邊都回來才修」
- **Task 3**：`86855cb`，manual 的依賴頁與 problem-router 頁
- **最終 review** (opus)：3 個 Important。其中兩個在 `326ec99`、`517e495`、`f71edd3` 修掉：中途選的「不用 Codex」沒寫進手上的 ledger，以及「這個 session 不用 Codex」會延續到後面的 session。同一次也修了 `login status` 回 126/127、空參數、`--spec` 只留最後一個、stdin/stdout 改 DEVNULL，以及所有外觀 Minor。re-review 又找到新 session 直接從 ledger 接手時不會經過檢查，在 `3b4633b` 修掉。第三個 Important (sandbox 永遠起不來時每次都安靜地略過) 跟使用者「Codex 沒跑就不用告訴我」的決定衝突，寫成 spec issue #23 的待決問題 Q1，spec 層收尾前回答
- **裁決**：
  - 每個狀態的結束碼都是 0，controller 讀第一行，因為非零結束碼在背景執行時只出現在 harness 的通知裡
  - `bwrap:` 開頭的 stderr 行視為 sandbox 起不來，回 `skipped error`。考慮過比對更完整的訊息，不選是因為只實測過一次，訊息可能隨版本變。後續要注意別的 sandbox 失敗訊息仍會回 `ok`
  - 「不用 Codex」的效力照 spec 只限選了它的那個 session：每個 session 開始做一份 spec、接手一份 plan 或一個小變更時都跑一次 `check`，回 `ok` 而最新的 comment 是不用時，留一則「恢復使用」的 comment。reviewer 提過改成整份 spec 都不用，不選是因為 spec 寫的是「這個 session」。後續要注意每個新 session 會多一次 `check`
  - 三次只改幾行措辭的修正由 controller 讀 diff 確認，其中 `3b4633b` 是最終 review 之後的第二次修正，因為留著的話新 session 接手時 Codex 會一直安靜地關著，#29 到 #31 都建在這上面
  - Codex CLI 放在 manual 的〈依賴〉一節而不是〈關係〉，照 plan 的指定，內文寫明它不算在必要的三類裡
- **延後的 Minor**：
  - `sandbox_failed` 的 `lstrip()` 也會吃到審查內容裡縮排的 `bwrap:` 行，誤判的方向是安全的 (回 `skipped error`)
  - 診斷只留 stderr 最後 20 行，`bwrap:` 那一行可能被截掉
  - 只測了一種壞掉的 `findings.md` 格式
  - `login status` 沒帶 CLAUDE.md 備用檔名的 `-c`，它不讀專案文件所以沒有影響
  - 中途選了安裝或登入之後，這個 task 的 Codex 要不要重跑沒寫
  - 並行時中途的 `unavailable` 由誰問、怎麼通知已經開著的 ledger
  - `-c sandbox_mode` 是真的生效還是剛好等於 Codex 的預設值沒分出來，要在 Docker 裡讓 `config.toml` 寫別的值再確認

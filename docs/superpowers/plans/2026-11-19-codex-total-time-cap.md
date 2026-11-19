# Cap the Total Time of One Codex Call Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One `codex-review.py review` or `compare` takes at most 50 minutes from start to end, whatever happens inside it, so the controller never waits on Codex past the prompt cache's hour.

**Architecture:** `review` and `compare` take a deadline (`time.monotonic()` + `TOTAL_LIMIT`) before the login check, and every bounded step (login check, sandbox probe, first run, limits query, retry) gets the smaller of its own limit and what is left. A usage limit is waited out only when at least `MIN_RETRY_TIME` is left after the reset plus `RETRY_MARGIN`. `MAX_WAIT` goes away, because the total bounds the wait. The skill text and the manual replace the 113.5-minute sum with the 50-minute cap.

**Tech Stack:** Python 3 stdlib, unittest; Markdown.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md` (story 22, `#用量上限與逾時`), as changed by #34's body (the user's decision of 2026-11-19 to cap the total) and the premise comments on #34 from #32 and #33.

**Ticket:** #34
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #34)

- [ ] 一次 `review` 或 `compare` 從開始算最多 50 分鐘 (沿用故事 22 的數字)，包含登入檢查、sandbox 探測、第一次跑、查用量、等重置與重跑
- [ ] 第一次跑的時限是 30 分鐘與剩下時間取小的那個，超過回報 `skipped timeout`
- [ ] 撞到用量上限時，只有等到重置 (加 30 秒) 之後還剩至少 10 分鐘可以重跑才等，重跑的時限是剩下的時間，否則回報 `skipped rate-limited`
- [ ] 這些行為在 wrapper 的命令列介面測試，時間用 mock 替換，測試不真的等待
- [ ] `codex-review.md`、manual 與 `codex-review.py` 說明裡的最壞情況改成新的上限，原本的「約 115 分鐘」都不再出現
- [ ] 完整測試套件是綠的
- [ ] `CHANGELOG.md` 補一行

## Global Constraints

- **This narrows spec 23 on purpose** (the user's decision in #34): story 21 and the Implementation Decisions say a reset within 50 minutes is waited for and the retry gets 30 minutes, and story 23 that 30 minutes without an answer is skipped. Now a reset is waited for only when 10 minutes would still be left of the 50, so at most about 40 minutes when the first run fails at once, and the retry's limit is what is left. Story 22's goal (no waiting past the cache) is what the cap serves. closing-a-plan records this as a 人裁決 change on #23
- `TOTAL_LIMIT = 50 * 60` and `MIN_RETRY_TIME = 10 * 60` (seconds), module constants in `codex-review.py` beside the existing ones. `REVIEW_TIMEOUT` (30 min), `LOGIN_TIMEOUT`, `SANDBOX_PROBE_TIMEOUT`, `APP_SERVER_TIMEOUT` (60 s each) and `RETRY_MARGIN` (30 s) stay. `MAX_WAIT` is removed
- The total is measured with `time.monotonic()` from the start of `review()`/`compare()`, before the login check. `check` has no total (it is only the 60-second login check)
- Each step's limit is `min(<its own limit>, <what is left>)`. The retry's limit is what is left after the wait, not `REVIEW_TIMEOUT`
- Wait rule: `wait = reset - time.time()`; `slept = wait + RETRY_MARGIN if wait > 0 else 0` (unchanged); `left = <what is left now> - slept`; wait and retry only when `left >= MIN_RETRY_TIME`, else `skipped rate-limited` without sleeping, with a diagnostic that starts `codex-review.py: ` and names the reset and what was left
- Every new diagnostic starts with `codex-review.py: ` (controllers skip trailing lines with that prefix when reading `compare`'s JSON, per #33)
- Statuses and the status-first output are unchanged
- Tests at the wrapper's CLI seam (`main()` with the fake `codex`, the same seam as every existing test in `test_codex_review.py`); the clock is the existing `LimitCase` stand-in for the module's `time`, and nothing waits for real beyond the existing sub-second patched limits
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A first run that ends near the deadline and hits the limit: the reset is never waited for when less than 10 minutes would be left, so the call can't pass 50 minutes
- A reset already in the past: retry at once (no sleep), and the retry still gets only what is left
- The limits query that hangs: it ends within `min(60 s, left)`, then the wait rule decides
- The sleep is computed before sleeping, from the same clock the deadline uses, so a long sleep can't push the retry past the deadline
- The skill text after the change: no 113.5 / 115 sum survives anywhere (`grep -rn '115 分鐘\|113' plugins docs/manual`)

---

### Task 1: The wrapper

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py` (constants, `detect`, `sandbox_cannot_start`, `choose_sandbox`, `run_review`, `read_reset_time`/`ask_limits` timeout, `wait_for_reset`, `review`, `compare`, module docstring)
- Test: `tests/problem-router/problem-router/test_codex_review.py`

**Interfaces:**
- Produces: `TOTAL_LIMIT`, `MIN_RETRY_TIME`; the step functions take a `timeout` (seconds) argument instead of reading their constant, and `review`/`compare` compute it from one deadline. Exact helper names are the implementer's
- Consumes: the `LimitCase` clock (`types.SimpleNamespace(time=..., sleep=..., monotonic=...)` patched over `codex_review.time`)

**Test harness change:** `LimitCase`'s clock gets a `sleep` that also advances its `monotonic` by the slept amount (keep appending to `self.sleeps`), so a mocked wait uses up the total as a real one would. `time` stays fixed at `now`.

Existing tests whose meaning changes, adapt them (don't delete the behaviour they pin):
- The `MAX_WAIT` boundary tests (`test_a_reset_within_50_minutes…`, `…after_50_minutes…`, `test_exactly_50_minutes_waits_and_one_second_more_does_not`) become the new boundary below
- `test_a_retry_that_times_out_after_a_wait_is_skipped_timeout_not_rate_limited` and `test_the_retry_gets_a_limit_of_its_own` patch `REVIEW_TIMEOUT`; the retry is now bounded by what is left, so patch `TOTAL_LIMIT`/`MIN_RETRY_TIME` instead
- `test_the_limits_are_30_minutes_for_a_review_and_60_seconds_for_the_rest` drops `MAX_WAIT` and asserts `TOTAL_LIMIT == 50 * 60`, `MIN_RETRY_TIME == 10 * 60`, `RETRY_MARGIN == 30`

- [ ] **Step 1: Write the failing tests** (in `UsageLimitTests`/`TimeoutTests`, review and compare where the existing tests cover both)
  - `test_a_reset_that_leaves_10_minutes_is_waited_for_and_two_seconds_later_is_not`: the run's real elapsed time is a fraction of a second, so the boundary has a second of slack on each side. A reset in `39 * MINUTE + 29` → `ok`, `self.sleeps == [39 * MINUTE + 59]`, two reviews. A reset in `39 * MINUTE + 31` → `skipped rate-limited`, `self.sleeps == []`, one review, and the stderr diagnostic starts `codex-review.py: `
  - `test_the_first_runs_time_counts_against_the_wait`: a reset in `39 * MINUTE + 29` with the first run `{"exit": 1, "stderr": LIMIT_MESSAGE, "sleep": 1.5}` → `skipped rate-limited`, no sleep (10 min 1 s minus 1.5 s is under 10 minutes)
  - `test_the_first_run_gets_only_what_is_left_of_the_total`: patch `TOTAL_LIMIT` to `0.5`, first run `{"exit": 0, "text": "late", "sleep": 30}` → `skipped timeout`, and Codex's process group is gone (`assertGone` on the pidfile, as the existing timeout test does)
  - `test_the_login_check_counts_against_the_total`: patch `TOTAL_LIMIT` to `1.0`, `FAKE_CODEX_LOGIN_SLEEP` `0.7`, first run `{"exit": 0, "text": "the review", "sleep": 0.6}` → `skipped timeout`
  - `test_the_retry_gets_only_what_is_left_of_the_total`: patch `TOTAL_LIMIT` to `40 * MINUTE + 1.0` and `MIN_RETRY_TIME` to `0.5`, reset in `39 * MINUTE + 30`, retry `{"exit": 0, "text": "the review", "sleep": 30}` → `skipped timeout` (one sleep of `40 * MINUTE`); with retry `sleep` 0 → `ok`
  - `test_a_hanging_limits_query_ends_with_the_total`: patch `TOTAL_LIMIT` to `0.5` (and `APP_SERVER_TIMEOUT` left at 60), first run hits the limit at once, `FAKE_CODEX_APP_SERVER_HANG` set → `skipped rate-limited` and the call returns in under 5 real seconds; the app-server is gone
- [ ] **Step 2: Run them, they fail**
  Run: `python3 -m unittest tests.problem-router.problem-router.test_codex_review -k total -k leaves -k already_used` (or the module path the suite uses)
  Expected: FAIL / AttributeError on `TOTAL_LIMIT`
- [ ] **Step 3: Implement** the Global Constraints in `codex-review.py`. The module docstring's last paragraph says: the controller waits in the background up to 50 minutes in all, the first run gets up to 30 of them, and a usage limit is waited out only when at least 10 minutes would be left for the retry after the reset plus 30 seconds. `wait_for_reset`/`run_review` docstrings follow
- [ ] **Step 4: Run the whole suite**
  Run: `python3 -m unittest discover -s tests` (alone, not in parallel: #36) and `python3 scripts/validate.py --base origin/HEAD`
  Expected: OK, OK. Also the Docker run from #34's #32-premise comment: `docker run --rm -v <worktree>:/app:ro -w /app python:3.12-slim python3 -m unittest discover -s tests -p 'test_codex_review.py'` → OK
- [ ] **Step 5: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router/test_codex_review.py
git commit -m "feat(problem-router): cap one Codex review or comparison at 50 minutes"
```

### Task 2: Skill text, manual and CHANGELOG

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (`skipped timeout` row ~:39, 〈用量上限與逾時〉 ~:70-84, task review ~:120, 〈比較做法〉 ~:218), `spec-layer.md` ~:122 (「re-review 最久約 115 分鐘」)
- Modify: `docs/manual/problem-router/problem-router.md` (~:69, ~:90-91, ~:95), and any other page under `docs/manual/` the change makes false
- Modify: `CHANGELOG.md` (`## 2026-11-19`, one line ending `(#34)`, problem-router stays `0.4.0`)

**Interfaces:**
- Consumes: Task 1 at HEAD (the constants and the docstring are the source of the numbers)

The sum list in 〈用量上限與逾時〉 becomes the rule: one call at most 50 minutes in all, counted from the start (login check, sandbox probe, first run, limits query, wait, retry), the first run at most 30 minutes of it, a usage limit waited for only when the retry would still have 10 minutes after the reset plus 30 seconds, the retry gets what is left. The paragraph that tells the controller not to give up keeps its meaning with 50 minutes. Every 「約 115 分鐘」 becomes 「最久 50 分鐘」. The manual says the same for its reader (why 50: story 22, the prompt cache's hour), per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md` and `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**
  Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, `check-links.py` scoped to `docs/manual` (`--orphan-exempt docs/manual/index.md --orphan-exempt docs/manual/dependencies.md`, `--no-link-to` for `docs/specs/`, `docs/superpowers/plans/`, `docs/spikes/`), and `grep -rn '115 分鐘\|113\|MAX_WAIT\|50 分鐘之內' plugins docs/manual`
  Expected: OK, OK, no findings, no matches
- [ ] **Step 3: Commit**

```bash
git add plugins/problem-router/skills/problem-router docs/manual CHANGELOG.md
git commit -m "docs(problem-router): describe the 50-minute cap on a Codex call"
```

## 執行紀錄

- **來源**：使用者在 #34 決定以整次呼叫為單位設總時間上限。這縮窄了 spec 23 的使用者故事 21 (重置在 50 分鐘內就等)、故事 23 與 Implementation Decisions (每次跑 30 分鐘、重跑有自己的 30 分鐘)，是人裁決過的功能變更。現在一次 `review` 或 `compare` 從開始算最多 50 分鐘，重置要等完之後還剩至少 10 分鐘才等 (第一次跑立刻失敗時，最多約等 39.5 分鐘)，重跑拿剩下的全部時間。故事 22 的目標 (不為了 Codex 空等到 cache 冷掉) 是這個上限要守的
- **與計畫不同的地方**：
  - 邊界測試的數字改成兩邊各留一秒 (重置在 39 分 29 秒會等，39 分 31 秒不等)，因為測試本身的執行時間大於 0，計畫原本寫的 39 分 30 秒會落在錯的一邊。計畫內文已在開工前改好
  - 最終 review 之後，幾條只留 0.5 秒餘量的測試放寬到 1.5 到 3 秒。48 路平行壓測時失敗過 1 次 (#36 的同一類問題)，放寬後每條測試仍然分得出它守的那個錯
  - compare 補一條「第一次跑只拿總時間剩下的部分」的測試，而且先確認了把 compare 改回只用 30 分鐘上限時，它會紅
- **裁決**：
  - Ruling: 拿掉 `MAX_WAIT`，不和總上限並存 — 總上限 50 分鐘、重跑至少 10 分鐘時，它永遠決定不了任何事，留著等於留第二條規則 — 改回來是一個常數與一個比較
  - Ruling: 測試裡 mock 的 `sleep` 同時推進 mock 的 `monotonic` — 不推進的話，mock 的 40 分鐘等待不吃總時間，重跑上限的測試證明不了任何事 — 只影響測試的 harness
- **沒修的 Minor**：`test_..._10_minutes...` 一類的測試仍留約 1.5 秒給等待之前的步驟，重負載下理論上可能不穩，與 #36 同屬平行跑的問題

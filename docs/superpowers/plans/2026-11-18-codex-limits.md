# Codex Usage Limits and Timeout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When Codex hits its usage limit, the wrapper waits for a reset that is near and retries once, and skips when it is far or unknown; a Codex run that doesn't come back in 30 minutes is skipped.

**Architecture:** `codex-review.py` gains two statuses, `skipped rate-limited` and `skipped timeout`. On a failed review whose output says "usage limit", it asks `codex app-server` for `account/rateLimits/read` over JSON-RPC to learn `resetsAt`. `codex-review.md` adds the statuses and what the controller does with them.

**Tech Stack:** Python 3 standard library, `unittest` with `unittest.mock`, Codex CLI 0.169.0.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#codex-wrapper` (the rate-limit and timeout bullets), user stories 21–23; evidence `docs/spikes/2026-11-18-codex-review-cli.md` 〈`account/rateLimits/read`〉 and 〈還沒驗證的〉.

**Ticket:** #29
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #29)

- [ ] `codex exec` 失敗而輸出含不分大小寫的 `usage limit` 時，改讀 app-server 的 `account/rateLimits/read` 取 `resetsAt`
- [ ] 重置時間在 50 分鐘內就等到重置再試一次，再試還是撞到上限就回報 `skipped rate-limited`
- [ ] 超過 50 分鐘或讀不到 `resetsAt`，回報 `skipped rate-limited`
- [ ] Codex 超過 30 分鐘沒回來，回報 `skipped timeout`
- [ ] 不在開跑前預查用量
- [ ] 這些行為在 wrapper 的命令列介面測試，時間用 mock 替換，測試不真的等待
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- Script: `plugins/problem-router/skills/problem-router/codex-review.py`, standard library only. Existing contract stays: first stdout line is the status, flushed before anything goes to stderr; exit 0 for every status. Interfaces from #28: `detect(env)`, `in_container()`, `build_review_args(...)`, `run_review(argv) -> (status, text, diagnostic)`
- New status lines, exact: `skipped rate-limited`, `skipped timeout`
- Rate-limit trigger (spec 〈Codex wrapper〉): the review exits non-zero **and** its stderr or `-o` text contains `usage limit`, case-insensitive. Evidence: the CLI has at least 8 messages starting "You've hit your usage limit" (spike 〈結論〉). Exit code and exact output on a real limit are unverified (spike 〈還沒驗證的〉), so the match stays this loose
- Then read the limits once: run `codex app-server` (stdio JSON-RPC), send `initialize`, the `initialized` notification, then `{"id":2,"method":"account/rateLimits/read"}`; take `resetsAt` (epoch seconds) from `rateLimits.primary` and `rateLimits.secondary` when present (spike 〈`account/rateLimits/read`〉). **Assumption**: the exact `initialize` params and the response nesting; Task 1 verifies them in Docker before relying on them
- Which window: prefer the windows whose `usedPercent` is 100 or more; if none qualifies, use the earliest `resetsAt` present. The wait is `resetsAt - now`
- Wait rule (spec, story 21–22): wait ≤ 50 minutes (3000 s) → sleep until `resetsAt` plus 30 s, retry the same review once; the retry still hitting the limit → `skipped rate-limited`. Wait > 3000 s, `resetsAt` missing, or the app-server call fails or takes over 60 s → `skipped rate-limited`. No query before the first review (spec: 「不在開跑前預查」)
- Timeout (story 23): a review that runs over 30 minutes (1800 s) is killed and reported `skipped timeout`. `codex login status` in `detect` gets a 60 s limit; over it → `skipped timeout`. The retry after a wait gets its own 30 minutes
- Time is read through `time.time()` and waited with `time.sleep()` at module level, so tests replace both with `unittest.mock` and never wait (spec 〈Testing Decisions〉); subprocess timeouts are exercised by a fake that sleeps only as long as a test-chosen tiny timeout, which the module reads from a module constant tests can patch
- Tests extend `tests/problem-router/problem-router/test_codex_review.py` and the fake at `tests/problem-router/problem-router/fakes/codex` (it gains an `app-server` mode answering the three JSON-RPC messages from a script given by environment variables, and a way to fail the first review and pass the second). Never run the real `codex` on the host or touch `~/.codex`
- The app-server response holds an account id: never print it; the diagnostic may name the chosen window and wait, nothing else from the response (spike: 「回應裡也有帳號 ID…展示時要遮蔽」)
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-18` ending `(#29)`
- Spec issue #23 has an open question (Q1) about telling the user when Codex never runs; this ticket keeps `skipped` silent as the spec says and does not pre-empt the answer
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A non-zero exit whose text merely *mentions* usage limits inside a review of code that handles them would trigger the limit path; that is acceptable only because the worst case is one limits query and a skip, never a wrong `ok`
- `resetsAt` in the past or exactly now: no negative sleep; retry at once
- A retry that times out after a wait reports `skipped timeout`, not `rate-limited`
- The app-server process must not outlive the query (killed on every path), and a hung app-server can't hang the review past its limit
- The total time a `review` call can take (30 min + up to 50 min wait + 30 min) must be stated where the controller reads it, because it runs in the background and is waited on

---

### Task 1: Rate limits and timeouts in the script

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py`
- Modify: `tests/problem-router/problem-router/test_codex_review.py`, `tests/problem-router/problem-router/fakes/codex`

**Interfaces:**
- Consumes: #28's functions above
- Produces: `read_reset_time(codex_path, env) -> float | None` (the chosen `resetsAt`, or None when unknown) and the two statuses; `codex-review.md` (Task 2) documents them

- [ ] **Step 1: Verify the app-server assumption**

In Docker (`ubuntu:24.04` with `ca-certificates`, the Codex release mounted read-only, `~/.codex/auth.json` mounted read-only and copied to `/root/.codex/`), drive `codex app-server` over stdio with `initialize`, `initialized`, `account/rateLimits/read`, and record the exact request params that work and the response's nesting, with the account id and any email masked. One query, no reviews.
Expected: a response with `rateLimits.primary.resetsAt`; record where it sits

- [ ] **Step 2: Write the failing tests, one behaviour at a time**

**行為**：撞到用量上限時依重置時間等一次或略過，跑太久時略過，而且永遠不真的等
**測試位置**：`tests/problem-router/problem-router/test_codex_review.py`，假的 `codex` 在 `fakes/` (spec〈Testing Decisions〉)
**期望值來源**：Global Constraints 的 50 分鐘、30 分鐘、狀態字串，Step 1 量到的回應形狀
**必須抓到的破綻**：
- 重置在 49 分鐘後卻直接略過，或在 51 分鐘後卻去等
- 等完再試仍撞到上限卻回 `ok` 或 `error`，或試了不只一次
- 讀不到 `resetsAt` (app-server 失敗、欄位不在、逾時) 時去等或回 `error`
- 第一次就預查用量 (沒撞到上限也啟動 app-server)
- 結束碼 0 但文字含 usage limit 時走上限的路
- 跑超過 30 分鐘沒有回 `skipped timeout`，或等完再試逾時時回 `rate-limited`
- `resetsAt` 在過去時 sleep 負數
- 帳號 ID 出現在 stdout 或 stderr

- [ ] **Step 3: Run them and watch them fail**

Run: `python3 -m unittest discover -s tests -p 'test_codex_review.py' -v`
Expected: the new tests FAIL or ERROR, the old 34 pass

- [ ] **Step 4: Implement, one test at a time**
- [ ] **Step 5: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK with 160 + the new tests (state the number), validate OK

- [ ] **Step 6: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router
git commit -m "feat(problem-router): wait out a near Codex usage limit and skip a far one or a hung run"
```

### Task 2: `codex-review.md`, manual and CHANGELOG

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (〈狀態〉 gains the two statuses; a new 〈用量上限與逾時〉 section says what the script does and how long a `review` call can take, so the controller waits on the background run without giving up early)
- Modify: `docs/manual/problem-router/problem-router.md` (the status list; 〈升級注意〉 the app-server `account/rateLimits/read` dependency and the `usage limit` text match), and any other manual sentence the change makes false
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: Task 1's statuses and timings at HEAD

Write the manual per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add plugins CHANGELOG.md docs/manual
git commit -m "docs(problem-router): document Codex usage limits and timeouts"
```

## 執行紀錄

- **實測**：Task 1 Step 1 在 Docker (`ubuntu:24.04`、Codex 0.169.0) 對 app-server 送一次查詢，證實 Global Constraints 標成假設的兩件事。`initialize` 只要 `{"clientInfo":{"name","version"}}`，答案在 `result.rateLimits.primary.resetsAt` (epoch 秒的整數)，這個帳號的 `secondary` 是 `null`。另外量到 id 2 的回應之前會先來 `configWarning`、`remoteControl/status/changed`、`account/updated` 幾則通知，所以讀取端要跳過 id 不是 2 的行。回應裡有 `accountId`、`limitId` 與 credit 的 id，腳本一個都不印。真的撞到上限時的結束碼與訊息仍然沒驗證 (spike〈還沒驗證的〉)
- **Task 1**：`ff0decc`，腳本與 25 支測試。task review (opus) 抓到兩個 Important，第 1 輪在 `9b2053d` 修掉：測試替換的是真的 `time.sleep`，在負載下會不穩，以及共用的呼叫紀錄讓 3 個 subtest 什麼都沒驗到
- **Task 2**：`ae1e925`，`codex-review.md` 的狀態表與〈用量上限與逾時〉、manual、CHANGELOG。task review 沒有 Critical 或 Important
- **最終 review** (opus)：1 個 Important，在 `0d91c27` 修掉。這條 branch 讓 Codex 跑在自己的 session，好讓逾時時能殺掉整個 process group，但 wrapper 收到 SIGTERM 或 SIGHUP 時 Python 直接結束，Codex 就變成沒有時限的孤兒。現在 `check` 與 `review` 期間把這兩個信號轉成 `SystemExit(128 + 信號)`，清理路徑照常跑。同一次也修了最終 reviewer 挑出的兩條 Minor：用完的窗口讀不到 `resetsAt` 時改成略過，不再退回去等別的窗口；`read_reset_time` 的直接呼叫改從命令列介面測。所有外觀 Minor 在 `0d91c27`、`8c1ba99` 一起修掉，scoped re-review 沒有新的問題
- **裁決**：
  - 兩個窗口都用完時等比較晚的 `resetsAt`，因為兩個都要重置 Codex 才跑得動，等早的那個會直接再撞到另一個上限。後續要注意週窗口很遠時結果就是略過，這是預期的
  - 沒有窗口用完時照 plan 等最早的 `resetsAt`。考慮過「沒有窗口用完就直接略過」，不選，因為真的撞到上限時 `usedPercent` 會不會到 100 沒驗證過，那樣改可能連近的重置都等不到。後續要注意，review 的內容本身提到 usage limit、又因為別的原因失敗時，會多等最多 50 分 30 秒再跑一次，總時限仍在 115 分鐘內，不會回錯的 `ok`
  - Task 1 第 1 輪修正 (17 行測試) 由 controller 讀 diff 並在 16 個 busy loop 下跑過，沒有另派 re-review
  - spec 寫「輸出含 `usage limit`」，實作讀的是 stderr 與 Codex 寫進 `-o` 的文字，因為 `codex exec review` 的 stdout 接 `DEVNULL`
  - `codex login status` 也加上 60 秒上限，逾時回 `skipped timeout`，所以 `check` 也可能回 `skipped`。`codex-review.md`〈開工檢查〉原本說「`skipped` 不補」，改成只限 `skipped inside-codex`
- **留著的 Minor**：
  - `test_the_retry_gets_a_limit_of_its_own` 用真的時間 (1 秒 sleep 對 1.5 秒上限)，不穩時改成 2 秒對 3 秒
  - SIGHUP 原本被忽略 (`nohup`) 時也會被覆寫成結束並停掉 Codex。controller 透過 harness 背景執行，不會遇到
  - 信號剛好落在子程序 exec 與 `Popen` 回傳之間，或第二個信號打斷清理時，子程序仍可能漏掉，窗口極小
  - 終止測試沒有斷言 `-o` 的暫存目錄被刪掉，由 `with` 區塊保證

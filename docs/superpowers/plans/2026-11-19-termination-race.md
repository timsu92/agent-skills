# Stop Codex Even When the Signal Lands as It Starts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When `codex-review.py` is stopped by SIGTERM or SIGHUP, the Codex process it started always stops too, and the termination test stops failing now and then.

**Architecture:** `run_bounded` (and `read_reset_time`'s app-server start) make the stretch from "child forked" to "inside the try that kills the group" safe against `exit_on_signal`. The termination test's stage counts follow today's order (login check, sandbox probe, review, limits query), with the probe as a stage of its own, and a fault-injection test puts the signal exactly at Codex's start.

**Tech Stack:** Python 3 stdlib (`signal`, `subprocess`), unittest.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md` (the wrapper stops Codex with itself, from #29), and #37's body.

**Ticket:** #37
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #37)

- [ ] 訊號落在 Codex 起來的那一刻，Codex 也會被停掉 (例如建 `Popen` 時先擋住 SIGTERM、SIGHUP，進到 `try` 再放開)
- [ ] 終止測試的每個階段數符合現在的順序 (登入檢查、sandbox 探測、review、查用量)，探測階段也測
- [ ] 終止測試重複跑 40 次不失敗
- [ ] 完整測試套件與 Docker 裡的 `test_codex_review.py` 是綠的
- [ ] `CHANGELOG.md` 補一行

## Global Constraints

- Codex itself must start with the signal mask and handlers it would have had before this change. If you block SIGTERM/SIGHUP in the wrapper around `Popen`, the child inherits the blocked mask, so it must be unblocked in the child (e.g. `preexec_fn`, or `pthread_sigmask` restored there), or use the other approach: `exit_on_signal` records a signal that arrives while a child is being started, and the wrapper raises it right after the child is inside the killing `try`. Pick one, record why in the report
- A signal that arrives while no child is being started behaves exactly as today (`SystemExit(128 + signum)`, cleanup, exit code `128 + signum`)
- Every place that starts a Codex child in its own session gets the same protection: `run_bounded` and `read_reset_time`'s `codex app-server`
- Statuses, output and timeouts are unchanged
- Tests at the wrapper's seam: `main()` in-process with the fake `codex` (as every test in the file), plus the existing out-of-process `TerminationTests` that run the script with `subprocess.Popen`. The new race test is fault injection at the stdlib boundary: wrap `codex_review.subprocess.Popen` so the real `Popen` runs and then the test process sends itself SIGTERM before the wrapper returns from creating it
- CHANGELOG: one line under `## 2026-11-19` (newest first), problem-router stays `0.4.0`, ends `(#37)`, in 繁體中文 with half-width `()` and `/`, connectives instead of dashes and semicolons
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- The window this closes is microseconds wide, so the fault-injection test is the only proof: it must fail on today's code
- A child that inherited a blocked SIGTERM would ignore `kill -TERM` from anyone else: check the chosen approach can't leave that
- A signal during the limits query (`codex app-server`, started with its own `Popen`, not `run_bounded`)
- The stage counts: the fake records one pid per `login status`, `sandbox`, `exec` and `app-server`; inside a container the probe doesn't run (the test forces `in_container`? check how the out-of-process test decides, since it runs the real script)
- Docker: the out-of-process test runs the real script, which in Docker sees `/.dockerenv` and skips the probe, so the counts differ there; the test must hold in both

---

### Task 1: Close the race and fix the termination test

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py` (`exit_on_signal`/`stopping_codex_on_termination` as needed, `run_bounded`, `read_reset_time`)
- Test: `tests/problem-router/problem-router/test_codex_review.py` (`TerminationTests`, new race test)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: `run_bounded(argv, timeout, **options)`, `read_reset_time(codex_path, env, timeout)` as at HEAD; the fake's `FAKE_CODEX_PIDFILE`, `FAKE_CODEX_*_SLEEP`, `FAKE_CODEX_APP_SERVER_HANG`

- [ ] **Step 1: Write the failing tests**
  - `test_a_signal_as_codex_starts_still_stops_it`: for `review` (the first `exec`) and for the limits query (`app-server`), wrap `codex_review.subprocess.Popen` so that, for that child only, the real `Popen` runs and then `os.kill(os.getpid(), signal.SIGTERM)` is sent before returning; run `main()` with the fake (the child sleeps 60 s and records its pid). Assert: `main()` ends with `SystemExit` code `128 + SIGTERM` (or the result code the harness reports), and within a few seconds no recorded pid is alive. Clean up leftovers (SIGKILL) in `addCleanup`
  - `TerminationTests.test_stopping_the_wrapper_stops_codex`: stages become login check, sandbox probe (`FAKE_CODEX_SANDBOX_SLEEP` 60), review, limits query, each with the pid count at which that stage's child is the one running, so the signal lands while that child runs. Decide the counts from whether the probe runs in that environment (container or not), so the test holds on the host and in Docker
- [ ] **Step 2: Run them, the race test fails on today's code**
  Run: `python3 -m unittest discover -s tests -k a_signal_as_codex_starts`
  Expected: FAIL, a recorded pid still alive
- [ ] **Step 3: Implement** per Global Constraints
- [ ] **Step 4: Verify**
  Run: `python3 -m unittest discover -s tests` (alone), the termination test 40 times (`for i in $(seq 40); do python3 -m unittest discover -s tests -k test_stopping_the_wrapper_stops_codex >/dev/null 2>&1 || echo FAIL; done`), `docker run --rm -v "$PWD":/app:ro -w /app python:3.12-slim python3 -m unittest discover -s tests -p 'test_codex_review.py'`, `python3 scripts/validate.py --base origin/HEAD`
  Expected: OK; no FAIL lines; OK; OK
- [ ] **Step 5: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router/test_codex_review.py CHANGELOG.md
git commit -m "fix(problem-router): stop Codex when the wrapper is signalled as Codex starts"
```

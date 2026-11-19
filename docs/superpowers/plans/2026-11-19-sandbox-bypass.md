# Bypass Codex's Sandbox When It Can't Start Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Codex reviews and comparisons produce a result on machines where Codex's own sandbox can't start (LXC, Ubuntu 24.04 without a bwrap AppArmor profile) instead of being skipped silently every time.

**Architecture:** `in_container()` also treats a non-empty `/run/systemd/container` as a container (LXC). Elsewhere, before a `review` or `compare` run, the wrapper probes the sandbox with `codex sandbox -c 'sandbox_mode="read-only"' -- true`. A `bwrap:` line means the run uses `--dangerously-bypass-approvals-and-sandbox`, and stderr says so with a hint.

**Tech Stack:** Python 3 standard library, `unittest`, Markdown, Codex CLI 0.169.0.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#codex-wrapper` (the sandbox bullet), user stories 11 and 12, as changed by the user's answer to Q1 on #23 (`https://github.com/timsu92/agent-skills/issues/23#issuecomment-6991402108`): LXC counts as a container, and a host whose sandbox can't start runs Codex with bypass. This overturns story 11 by the user's decision; the spec text stays frozen.

**Ticket:** #32
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #32)

- [ ] LXC 裡 wrapper 跟其他 container 一樣加 `--dangerously-bypass-approvals-and-sandbox`，偵測方式先實測或附上文件證據
- [ ] host 上 Codex 的 sandbox 起不來時 (stderr 有 `bwrap:` 開頭的行)，`review` 與 `compare` 改用 bypass 再跑一次，不回報 `skipped error`。能在跑 review 之前就測出 sandbox 起不來的話，就不要白跑那一次
- [ ] 改用 bypass 的那一次在 stderr 的診斷寫明是在沒有 sandbox 的情況下跑的，並提示怎麼讓 sandbox 起得來 (例如 bwrap 的 AppArmor profile)
- [ ] 這些行為在 wrapper 的命令列介面測試
- [ ] 完整測試套件是綠的
- [ ] `CHANGELOG.md` 的 0.4.0 段落補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新，包括 host 上可能沒有 sandbox 這件事

## Global Constraints

- Script: `plugins/problem-router/skills/problem-router/codex-review.py`, standard library only; every existing contract stays (status first and flushed, exit 0 for every status, exit 2 for usage errors, the timeouts, the usage-limit wait, signal handling, `-c` fallback filenames)
- LXC (evidence: systemd's Container Interface, `https://systemd.io/CONTAINER_INTERFACE/`, "systemd early on also copies the value into `/run/systemd/container`, which is readable for everybody"; LXC sets `container=lxc` for PID 1): `in_container()` returns true when `/.dockerenv` or `/run/.containerenv` exists **or** `/run/systemd/container` exists with non-empty content. **Assumption**: a host that isn't a container has no such file; the page doesn't say so outright, and the probe below covers a host either way
- Probe (evidence: `docs/spikes/2026-11-19-codex-sandbox-probe.md`): outside a container, before the first run of `review` or `compare`, run `codex sandbox -c 'sandbox_mode="read-only"' -- true` with stdin and stdout `DEVNULL`, stderr captured, a 60 s limit, killed with its process group like every other child. A stderr line that starts with `bwrap:` (the same test as `sandbox_failed`) means the sandbox can't start: build the run with `--dangerously-bypass-approvals-and-sandbox` instead of `-c sandbox_mode="read-only"`. Any other outcome (exit 0, another failure, a timeout, `OSError`) keeps read-only, and the run decides as today. The probe runs once per call; the usage-limit retry reuses the same command line. `check` doesn't probe
- Diagnostic: when the probe switched to bypass, stderr (after the status line, as every diagnostic) says Codex ran without its sandbox because it couldn't start here, and how to let it start: a bwrap AppArmor profile on Ubuntu 24.04, or unprivileged user namespaces. English, like the other diagnostics. The status stays whatever the run gives (`ok` on success)
- After the run, a `bwrap:` line still means `skipped error` as today (it can only happen when the probe passed and the run's sandbox failed anyway)
- Tests: CLI seam only (spec 〈Testing Decisions〉); the fake `codex` gains a `sandbox` mode driven by environment variables (exit code, stderr, a sleep for the timeout case) and records its argv like the others. The container markers are patched the way existing tests already patch them; a test for `/run/systemd/container` uses that same mechanism with a path the test controls. Never run the real `codex` on the host or touch `~/.codex`
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-18` (or a `## 2026-11-19` section if the file's convention is one section per date; read it) ending `(#32)`
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A probe that hangs: 60 s and killed, then read-only as before, never a hung review
- A probe that fails for another reason (the binary can't run): read-only, and the run reports as today, never a silent bypass
- An empty `/run/systemd/container`, or one the user can't read: not a container
- The usage-limit retry keeps the bypass decision instead of probing again
- The manual and `codex-review.md` no longer say the host always runs read-only

---

### Task 1: LXC and the sandbox probe in the script

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py`
- Modify: `tests/problem-router/problem-router/test_codex_review.py`, `tests/problem-router/problem-router/fakes/codex`

**Interfaces:**
- Consumes: `in_container()`, `build_review_args(...)`, `build_compare_args(...)`, `run_review`, `wait_for_reset`, `run_bounded`, `sandbox_failed` at the base of this branch
- Produces: the probe and the LXC rule; Task 2 documents them

- [ ] **Step 1: Write the failing tests, one behaviour at a time**

**行為**：sandbox 起不來的機器上 review 與比較改用 bypass 跑出結果並在 stderr 說明，起得來或測不出來時照舊用 read-only，LXC 當成 container
**測試位置**：wrapper 的命令列介面，假的 `codex` 在 `fakes/` (spec〈Testing Decisions〉)
**期望值來源**：Global Constraints 的探測指令、`bwrap:` 開頭的判斷、60 秒上限，spike `2026-11-19-codex-sandbox-probe.md` 量到的 stderr 那一行
**必須抓到的破綻**：
- 探測印出 `bwrap:` 時仍用 read-only 跑，或回 `skipped error`
- 探測成功、失敗但沒有 `bwrap:`、逾時或執行不了時改用 bypass
- container 裡還去探測，或 `check` 也探測
- `/run/systemd/container` 有內容卻不當 container，或空的也當 container
- 改用 bypass 時 stderr 沒有說明，或說明出現在狀態行之前
- 撞到用量上限再跑時又探測一次，或忘了 bypass

- [ ] **Step 2: Run them and watch them fail**

Run: `python3 -m unittest discover -s tests -p 'test_codex_review.py' -v`
Expected: the new tests FAIL or ERROR, the existing ones pass

- [ ] **Step 3: Implement, one test at a time**
- [ ] **Step 4: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK with 227 + the new tests (state the number), validate OK

- [ ] **Step 5: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py tests/problem-router/problem-router
git commit -m "feat(problem-router): run Codex without its sandbox where the sandbox can't start"
```

### Task 2: Skill text, manual and CHANGELOG

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (every sentence that says the host always runs read-only, or that a sandbox failure is `skipped error`; the `skipped error` row)
- Modify: `docs/manual/problem-router/problem-router.md` (the sandbox paragraph; 〈升級注意〉: the `codex sandbox` probe and `/run/systemd/container` as dependencies, citing `docs/spikes/2026-11-19-codex-sandbox-probe.md` in backticks), `docs/manual/dependencies.md` if its Codex row mentions the sandbox, and any other manual sentence the change makes false (`grep -rn 'sandbox\|read-only\|bwrap' docs/manual plugins/problem-router/skills`)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: Task 1 at HEAD

**要寫的主題**：
- 什麼時候 Codex 沒有 sandbox：container (含 LXC)，以及 sandbox 起不來的 host。後者是使用者在 #23 Q1 的決定，取捨是寧可沒有 sandbox 也不要整份 spec 安靜地少了 Codex
- 怎麼讓 host 的 sandbox 起得來 (AppArmor profile、unprivileged user namespaces)
- 〈升級注意〉：腳本靠 `codex sandbox` 與它的 `bwrap:` 輸出、`/run/systemd/container`

**對照來源**：`codex-review.py` at HEAD，spike `docs/spikes/2026-11-19-codex-sandbox-probe.md`，#23 Q1 的回答

Write the manual per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and `check-links.py` scoped to `docs/manual` with the flags from `docs/agents/manual.md` (`--orphan-exempt docs/manual/index.md --orphan-exempt docs/manual/dependencies.md`, `--no-link-to` for `docs/specs/`, `docs/superpowers/plans/`, `docs/spikes/`)
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add plugins CHANGELOG.md docs/manual
git commit -m "docs(problem-router): say when Codex runs without its sandbox"
```

## 執行紀錄

- **來源**：使用者在 #23 Q1 決定 LXC 當成 container，host 上 sandbox 起不來時也改用 bypass。這推翻 spec 23 的使用者故事 11、12 與 Implementation Decisions、Testing Decisions 裡「host 上永遠不加」的寫法，是人裁決過的功能變更，理由與取捨記在 `docs/adr/0002-bypass-codex-sandbox-that-cannot-start.md`
- **實測**：`docs/spikes/2026-11-19-codex-sandbox-probe.md`。`codex sandbox -c 'sandbox_mode="read-only"' -- true` 不用登入、不跑模型，起不來時約 18 毫秒、結束碼 1、stderr 有 `bwrap:` 開頭的行，起得來時約 35 毫秒、結束碼 0，而且唯讀真的擋住寫入。同一份 spike 也記了 `codex exec` 的 stdout 只有最後那則回答 (與 `-o` 相同)，進度在 stderr，推翻 #28 以來「stdout 是進度」的說法
- **Task 1**：`8752ad0`，LXC 判斷與開跑前的探測，16 支測試。task review (opus) 抓到一個 Important，第 1 輪在 `1993e2f` 修掉：探測結束碼 0 卻有 `bwrap:` 行時也會改用 bypass。plan 的 Global Constraints 寫的是「有 `bwrap:` 行就算起不來」，實作照裁決改成結束碼不是 0 而且有 `bwrap:` 行才算
- **Task 2**：`df7a8d6`，`codex-review.md`、manual 與 CHANGELOG。task review 抓到一個 Important：取捨的理由寫在 manual 與 `codex-review.md`，而 repo 規定理由寫在 ADR。第 1 輪 (`23e6a08`) 新增 ADR 0002，第 2 輪 (`775c7ed`) 把 CHANGELOG 裡同一句理由換成指向 ADR
- **最終 review** (opus)：2 個 Important，在 `47c2ea5`、`86dd0cd` 修掉。新的 LXC 測試在 Docker 或 devcontainer 裡會失敗 (沒排除真的 `/.dockerenv`)，以及使用者看不出 Codex 沒用 sandbox 跑 (manual 補上說明在哪、怎麼自己檢查、bypass 允許什麼)。同一次也更正了「stdout 是進度」與所有外觀 Minor
- **裁決**：
  - 開跑前先探測，而不是 review 失敗再重跑。失敗的 review 要花一次完整的模型執行，探測只要幾十毫秒而且不花用量
  - 除了探測，LXC 另外用 `/run/systemd/container` 判斷。使用者明確選了「LXC 也關 sandbox」，只靠探測的話，sandbox 起得來的 LXC 會維持唯讀
  - 探測要結束碼不是 0 而且有 `bwrap:` 行才算起不來。這樣錯的時候是退回今天的 `skipped error`，不會在 sandbox 好好的 host 上不用 sandbox 跑
  - Task 2 第 2 輪的修正 (兩行) 由 controller 讀 diff 並搜尋理由字句確認，沒有另派 re-review
- **後續 ticket**：使用者另外決定 controller 在回報裡提一句「Codex 在這台機器上沒有 sandbox」，記在 #33 的補充 comment
- **留著的 Minor**：
  - 探測逾時的測試證明不了被殺的是探測本身 (最終 reviewer 判斷不會誤判)
  - 有一支測試只釘住 60 秒的常數
  - ADR 0002 的標題與第 3 行仍說 container 裡 sandbox 起不來，其他地方都改成「通常起不來」
  - spike 的開頭說「最後一列的 `codex exec`」，指令其實在〈做法〉
  - manual 說 container 裡不期待 sandbox 所以沒有說明，LXC 實際上沒有測過
  - WSL 有沒有 `/run/systemd/container` 沒驗證，有的話 WSL 會不經探測直接 bypass 而且沒有說明

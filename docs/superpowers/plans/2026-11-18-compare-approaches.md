# Compare Approaches Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When a finding says "another way would be better" and the spec, ADRs and manual can't settle it, the controller asks a second model to compare the two approaches, and uses the answer as a reference when classifying.

**Architecture:** `codex-review.py` gains a `compare` subcommand that runs `codex exec` with a prompt naming a description file, `--output-schema` pointing at a schema shipped beside the script, and the same sandbox, timeout and usage-limit handling as `review`. `codex-review.md` gains 〈比較做法〉: when to compare, the description file, the files it writes, the subagent fallback, and how the answer is used; `findings.md` points to it from classification.

**Tech Stack:** Python 3 standard library, `unittest`, JSON Schema, Markdown, Codex CLI 0.169.0.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#codex-wrapper` (the `compare` bullet and the status, fallback-filename, sandbox, rate-limit and timeout bullets as they apply to it) and `#review-點的整合` (the 比較做法 bullet), `#testing-decisions`, user stories 9–12, 15 and 16.

**Ticket:** #31
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #31)

- [ ] 觸發條件照 spec：finding 是替代做法而不是缺陷，而且 controller 從 spec、ADR、manual 都判斷不了
- [ ] wrapper 的 `compare`：輸入 spec 段落路徑、實作者的做法與理由、reviewer 的替代做法，用 `codex exec` 加 `--output-schema` 在 read-only sandbox 跑，輸出兩邊的優缺點與建議
- [ ] Codex `unavailable` 或 `skipped` 時改派 subagent 做同樣的比較
- [ ] 比較結果只當 controller 分類時的參考，不自動改程式碼
- [ ] `compare` 在 wrapper 的命令列介面測試
- [ ] 完整測試套件是綠的
- [ ] integration branch 上 problem-router 還沒調過版本時，調到 0.4.0 並在 `CHANGELOG.md` 新增這次的段落，已經調過就在同一段補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新

## Global Constraints

- Script: `plugins/problem-router/skills/problem-router/codex-review.py`, standard library only. Every contract of `review` holds for `compare`: `detect` first and its status printed as is; the first stdout line is the status, flushed before stderr; exit 0 for every status, 2 for a usage error; the same status lines (`ok`, `unavailable not-installed|not-logged-in`, `skipped inside-codex|error|rate-limited|timeout`); `-c 'project_doc_fallback_filenames=["CLAUDE.md"]'` on every call; on the host `-c sandbox_mode="read-only"`, in a container `--dangerously-bypass-approvals-and-sandbox` instead; `-o` into a temporary file, stdin and stdout `DEVNULL`; the 30-minute limit, the usage-limit wait and the signal handling come from reusing `run_review`/`wait_for_reset` and `stopping_codex_on_termination()`, not from copies. Premises: the #29 and #30 comments on #31
- Command line: `codex-review.py compare <description file>`. The one positional argument must be an existing file (reuse `existing_file`). Nothing else is accepted
- Description file (spec 〈Codex wrapper〉 `compare` bullet): Markdown with exactly these three second-level headings, each followed by non-empty text: `## spec` (the spec paragraph paths with anchors, and ADR or manual paths if any), `## 實作者的做法` (the approach and its reasons), `## reviewer 的替代做法` (the alternative and its reasons). A file missing a heading or with an empty section exits 2 with a message naming it, because Codex would otherwise compare half a question. The script checks only this shape and never passes the file's contents on the command line (story 9: paths, not text)
- Codex call: `codex exec` (never `exec review`) with a positional prompt naming the description file's absolute path, `--output-schema <absolute path of compare-schema.json beside the script>`, plus the shared `-c`, sandbox and `-o` arguments. The prompt (Chinese, the implementer writes it) asks Codex to read the description file and the paths it lists, compare the two approaches against them and the code, and answer in the schema. It begins exactly `請比較兩種做法，`
- Schema file `plugins/problem-router/skills/problem-router/compare-schema.json`: an object with `additionalProperties: false` and every property required: `implementer` and `reviewer`, each `{pros: string[], cons: string[]}` (objects also closed and fully required); `recommendation`, a string enum `implementer`, `reviewer`, `undecided`; `reason`, a string. **Assumption** (no spike yet): Codex accepts this schema and the `-o` file holds the JSON answer. Task 1 Step 1 verifies it
- Result check: on an `ok` run the `-o` text must parse as a JSON object with those four keys, otherwise `skipped error` with the reason on stderr. The printed text after the status line is Codex's text unchanged
- Timing: like `review`, a `compare` call can take up to about 115 minutes, and the controller runs it in the background and waits
- The skill rules (Task 2): when to compare (a finding that proposes another approach rather than a defect, which spec, ADR and manual can't settle, per spec 〈review 點的整合〉); files `<workspace>/compare-<N>-<k>.md` and `.txt` (task N's k-th comparison; `final` for N at the final review), and `.superpowers/codex/spec-<spec issue>-compare-<k>.md`/`.txt` at the spec layer; `unavailable` handled per 〈狀態〉 while this comparison goes to a subagent at once; any `skipped`, or `Codex off for this session`, goes to a subagent; the subagent gets the same description file and the schema path and answers in the same shape; the answer is a reference for classifying that finding and never changes code by itself; a ledger line `Task <N>: compare <k> — <finding> — <recommendation> — <採用或不採用，為什麼>`
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-18` ending `(#31)`
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A description file whose sections are present but whose `## spec` names no path: the shape check passes and Codex compares against the code alone. Acceptable, because the controller wrote the file; the rule text must tell it to list paths
- Codex answers prose, or JSON missing a key, in spite of the schema: `skipped error`, then the subagent, never a half answer read as `ok`
- A comparison asked at the final review or spec layer after compaction: the files have fixed names, and the ledger line (or, at the spec layer, the file pair) says what was decided
- `inside-codex`: the comparison still happens, through a subagent
- The schema path is resolved beside the script, so a controller running from another directory still finds it

---

### Task 1: `compare` in the script

**Files:**
- Create: `plugins/problem-router/skills/problem-router/compare-schema.json`
- Modify: `plugins/problem-router/skills/problem-router/codex-review.py` (the module docstring's usage and timing lines too)
- Modify: `tests/problem-router/problem-router/test_codex_review.py`, `tests/problem-router/problem-router/fakes/codex` (the fake must tell `exec` from `exec review` and write a scripted `-o` answer for it)

**Interfaces:**
- Consumes: `detect`, `in_container`, `run_review`, `wait_for_reset`, `existing_file`, `stopping_codex_on_termination` at the base of this branch
- Produces: `compare <file>`; `compare-schema.json`; the description-file headings, used by Task 2

- [ ] **Step 1: Verify the `--output-schema` assumption**

In Docker (`ubuntu:24.04` with `ca-certificates`, the Codex release at `~/.codex/packages/standalone/releases/0.169.0-x86_64-unknown-linux-musl` mounted read-only at `/codex`, `~/.codex/auth.json` mounted read-only and copied to `/root/.codex/`, `CODEX_HOME` not under `/tmp`), make a tiny git repo with a one-paragraph description file in the three-heading shape, and run one `codex exec` with the schema, `-c sandbox_mode="read-only"`, `-o`, and a short prompt. Record: the exit code; whether the `-o` file is the bare JSON object; whether the schema is accepted (or which constraint is rejected, then adjust the schema and say so). One run, no more; mask anything account-specific
Expected: exit 0 and an `-o` file that parses as the schema's object

- [ ] **Step 2: Write the failing tests, one behaviour at a time**

**行為**：`compare` 用 `codex exec` 加 schema 讓 Codex 比較兩種做法，跟 `review` 一樣的狀態、sandbox、時限與上限處理，答案形狀不對時略過，描述檔不完整時不跑
**測試位置**：wrapper 的命令列介面，假的 `codex` 在 `fakes/` (spec〈Testing Decisions〉)
**期望值來源**：Global Constraints 的參數、三個標題、prompt 開頭 `請比較兩種做法，`、schema 的四個鍵，Step 1 量到的 `-o` 內容形狀
**必須抓到的破綻**：
- 呼叫成 `codex exec review`，或少了 `--output-schema`、CLAUDE.md 備用檔名、host 上的 read-only
- 描述檔的內容出現在參數裡，或 prompt 沒有描述檔的路徑
- 描述檔少一個標題、某一節是空的或檔案不存在時照跑
- Codex 回的不是 JSON 或少一個鍵卻回 `ok`
- 撞到用量上限時不走等重置的路，或逾時不是 `skipped timeout` (證明重用而不是另寫一套就好，不必把 #29 的每個情況再測一遍)
- 沒裝、沒登入、跑在 Codex 裡時還呼叫 `codex exec`

- [ ] **Step 3: Run them and watch them fail**

Run: `python3 -m unittest discover -s tests -p 'test_codex_review.py' -v`
Expected: the new tests FAIL or ERROR, the existing ones pass

- [ ] **Step 4: Implement, one test at a time**
- [ ] **Step 5: Run the full suite**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK with 197 + the new tests (state the number), validate OK

- [ ] **Step 6: Commit**

```bash
git add plugins/problem-router/skills/problem-router/codex-review.py plugins/problem-router/skills/problem-router/compare-schema.json tests/problem-router/problem-router
git commit -m "feat(problem-router): let Codex compare two approaches against the spec"
```

### Task 2: The 比較做法 rules

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/codex-review.md` (〈呼叫腳本〉 gains `compare`; a new 〈比較做法〉 section in the shape of 〈task review〉: when, the description file and its headings, the command and output files, the fallback, how the answer is read and recorded, a completion criterion)
- Modify: `plugins/problem-router/skills/problem-router/findings.md` (〈分類與處理〉: one line pointing to `codex-review.md`〈比較做法〉 for a finding that proposes another approach which spec, ADR and manual can't settle)
- Modify: `plugins/problem-router/skills/problem-router/ticket-layer.md` only if the ledger `Override:` text needs a pointer so the rule survives compaction (keep its single closed code span)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: Task 1's `compare <file>`, headings, schema keys and Step 1's findings, at HEAD

Every value in Global Constraints for the skill rules (trigger, file names, fallback cases, the ledger line) goes in verbatim.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`
Expected: OK, OK

- [ ] **Step 3: Commit**

```bash
git add plugins/problem-router/skills/problem-router CHANGELOG.md
git commit -m "docs(problem-router): compare two approaches with Codex or a subagent"
```

### Task 3: Manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, and any other page under `docs/manual/` the change makes false

**Interfaces:**
- Consumes: Tasks 1–2 at HEAD

**要寫的主題**：
- `problem-router.md` 講 findings 分類與 Codex 的段落：比較做法什麼時候發生、誰來比 (Codex，不能跑時 subagent)、結果怎麼用 (只當參考，不自動改程式碼)
- 〈升級注意〉：`compare` 靠的 `codex exec` 參數 (`--output-schema`、positional prompt、`-o`) 與 `compare-schema.json`，CLI 改了要照 Step 1 的做法在 Docker 重測

**對照來源**：`codex-review.md`〈比較做法〉、`findings.md`、`codex-review.py` 的 `compare` 與 `compare-schema.json` at HEAD，Task 1 Step 1 的實測紀錄 (task-1-report)

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and the `check-links.py` command from `page-rules.md` 〈連結的方向與斷連結〉 with the flag values from `docs/agents/manual.md`, scoped to `docs/manual`
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(problem-router): describe comparing approaches in the manual"
```

## 執行紀錄

- **實測**：Task 1 Step 1 在 Docker 跑了一次 `codex exec` 加 `--output-schema`，schema 原樣被接受，`-o` 檔案就是那個 JSON 物件。那次在 container 裡用 read-only，sandbox 起不來，所以答案是空的 `undecided`。controller 另外跑了一次 spike，確認兩件事。第一，`codex exec` 在 sandbox 起不來時 stderr 也有 `bwrap:` 開頭的行，所以 `sandbox_failed` 也擋得住 `compare` 的空答案。第二，腳本的 `compare` 在 container 裡 (關掉 sandbox) 回 `ok`，給出讀過說明檔的完整比較。兩次實測寫成 `docs/spikes/2026-11-18-codex-compare-cli.md` (`8632718`)
- **Task 1**：`9d726d6`，`compare` 子命令、`compare-schema.json` 與 30 支測試。task review (opus) 沒有 Critical 或 Important
- **Task 2**：`a999295`，`codex-review.md`〈比較做法〉與 `findings.md` 的指標。task review (opus) 抓到一個 Important，第 1 輪在 `8d47164` 修掉：比較還在跑時壓縮，controller 看不出比較還沒做完，現在沒有對應 ledger 行的說明檔就代表還沒做完，`Override:` 也寫明 fix round 1 要等比較
- **Task 3**：`75117e6`，manual 與 `dependencies.md`。task review 抓到一個 Important，第 1 輪在 `8632718` 修掉：manual 寫了測過的 Codex 版本與實測結果，唯一的紀錄卻在不進版控的報告裡，現在證據寫成 spike，manual 只指過去
- **最終 review** (opus)：2 個 Important，在 `1c60432` 修掉。第一個是比較之後不採用的替代做法不屬於九類的任何一類，也沒有 `Ruling:` 行，所以 SDD 的完成條件放不過它，`problem-router:closing-a-plan` 也收不到這個決定。第二個是 Minor 等級的替代做法也會觸發比較並擋住 fix round，而 Minor 在那一輪本來就不修。同一次 (`1c60432`、`e5ed577`) 也修了挑出的 Minor 與所有外觀 Minor，scoped re-review 沒有新的問題
- **裁決**：
  - 說明檔的三個標題有缺或空的時候以結束碼 2 拒收，因為 Codex 比較半個問題會給出有把握卻錯的答案
  - `ok` 的答案不是含四個鍵的 JSON 物件時算 `skipped error`，然後改派 subagent
  - `recommendation` 多一個 `undecided`，兩邊相當時不硬選一邊
  - Task 1 Step 1 只跑一次 read-only，沒有再跑，因為要驗證的是 schema 與 `-o` 的形狀。真正的比較品質由 controller 的 spike 補上
  - 只比較這一輪會修的 finding (Critical、Important，或最終 reviewer 挑進 fix wave 的 Minor)。spec 的觸發條件沒有寫等級，照字面每條都比的話，Minor 會讓 fix round 等最久約 115 分鐘卻改不了任何事
  - 不採用的替代做法算處理過，另外寫一行三段的 `Ruling:`。記成誤報會扭曲「哪個 reviewer 常誤報」，而 `Ruling:` 行讓 SDD 的〈Rulings I made〉與 `problem-router:closing-a-plan` 不用改就收得到
  - 比較用的 subagent 一律用最強的模型，因為它判斷的是設計
- **誤報**：Task 3 re-review 說 spike 寫的「stderr 是空的」、理由內容與完整的 `bwrap:` 句沒有紀錄，但這些 controller 在那次的完整輸出裡都看到了
- **留著的 Minor**：
  - 說明檔裡 code fence 的處理沒有測試，fence 沒關好時後面的標題會被藏起來 (以結束碼 2 拒收，方向是安全的)
  - `compare()` 與 `review()` 的派送與輸出各寫了一份，約 8 行，狀態先印的約定兩邊都有測試釘住
  - 結果檢查不看 `recommendation` 的值與型別，Codex 照 schema 輸出，manual 也寫明了
  - 大約 3 支測試重複 #29 的情況或只測 fixture
  - subagent 的答案不是單純的 JSON 時沒有規則，controller 自己改寫答案檔
  - Codex off 時不經過腳本，說明檔的形狀檢查不會跑
  - 〈比較做法〉沒有像〈task review〉那樣寫 harness 會通知結束，結束碼 2 留下的空答案檔看起來像還在跑
  - manual 的重測那條不再列出要檢查什麼，spike 的第一個指令把 prompt 省略成 `...`
  - manual 完成條件的摘要沒列不採用的替代做法
  - 步驟 6 先寫 Ruling 再寫 compare 行，兩次寫入之間壓縮會讓 Ruling 寫兩次
  - spec 層沒有 fix dispatch 時，壓縮之後已完成的比較會被當成還沒做完而重讀一次答案

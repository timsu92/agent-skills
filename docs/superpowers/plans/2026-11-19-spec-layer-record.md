# Keep the Spec Layer's Review Record on the Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** What the spec layer's `mattpocock-skills:code-review` leaves unfixed (誤報, 建議不修, 不採用的替代做法, 沒修的其他 Minor) is kept on the spec issue and summarised in the PR, and the user is told once per spec when Codex ran without its sandbox.

**Architecture:** Skill text only. `findings.md` and `spec-layer.md` 〈收尾〉 gain a spec-issue comment written before the PR and a PR-body rule that draws from it; `codex-review.md` sends the wrapper's stderr into the same output file and adds the one-line bypass notice.

**Tech Stack:** Markdown.

**Spec:** `docs/specs/23-codex-review-and-ticket-pause.md#findings-的分類` and `#review-點的整合`, as extended by the user's decisions recorded in #33 (body and its 2026-11-19 comment `https://github.com/timsu92/agent-skills/issues/33#issuecomment-7001097414`).

**Ticket:** #33
**Base:** spec/23-codex-review-and-ticket-pause

## Acceptance criteria (copied verbatim from #33, plus its comment)

- [ ] `findings.md` 寫明 spec 層 code-review 的誤報、建議不修、不採用的替代做法與沒修的其他 Minor，在開 PR 之前寫成 spec issue 上的一則 comment
- [ ] `spec-layer.md`〈收尾〉的 PR body 規則從那則 comment 彙總：裁決進〈偏離〉，誤報與沒修的 Minor 另成一節
- [ ] 只有一張 ticket、兩層疊成一層時的寫法一致 (那時 ledger 還在，ticket 就是 spec issue)
- [ ] `validate.py` 與完整測試套件是綠的
- [ ] `CHANGELOG.md` 的 0.4.0 段落補一行
- [ ] 改到的行為，manual 對應的章節照 `docs/agents/manual.md` 一起更新
- [ ] (comment) controller 讀到 Codex 輸出檔裡的 bypass 說明時，在這份 spec (或小變更) 給使用者的回報裡寫一句「Codex 在這台機器上沒有 sandbox」，一份 spec 只提一次，不打斷 session，也不附怎麼讓 sandbox 起得來
- [ ] (comment) 規則寫在 `codex-review.md`，manual 對應的章節一起更新

## Global Constraints

- **The spec-layer record** (multi-ticket only): after 〈收尾〉 step 1's `findings 一次處理` is done (fix dispatch, scoped re-review, residual rulings) and before step 3 opens the PR, the controller leaves one comment on the spec issue titled `## spec 層 review 的紀錄`. It holds, one item per line: rulings (`建議不修` and `保留實作者的做法` in `pausing.md` 〈不暫停的裁決〉's three parts, plus each comparison's line in `codex-review.md` 〈比較做法〉 step 6's shape without `Task <N>: `), 誤報 (finding and why it doesn't hold), and 沒修的其他 Minor. An empty category says 「無」. It is written once, so a compacted controller finds it by that heading
- **One ticket**: the ledger still exists through the merged review, so those items are ledger lines (`Task final: …`) and `problem-router:closing-a-plan` item 5 puts them into the resolution comment on the spec issue (which is the ticket). No separate `## spec 層 review 的紀錄` comment
- **PR body** (`spec-layer.md` 〈收尾〉 step 3): 〈偏離〉's rulings also take the spec-layer rulings from that comment (one ticket: from the resolution comment). A new section `## 沒有修的 findings` right after 〈偏離〉 lists the spec layer's 誤報 and 沒修的其他 Minor, one per line, pointing to the comment; 「無」 when empty. Ticket-level 誤報 and Minors stay in each ticket's resolution comment and are not repeated
- `findings.md` ~:56 and `codex-review.md` 〈比較做法〉's spec-layer sentences (~:221 "寫進給使用者的回報", ~:230 "記錄只在最後給使用者的回報 … 已經記進回報的就不再做") switch from "the report to the user" to that comment; the report to the user may still mention them, but the comment is the record
- **stderr into the output file**: every background command in `codex-review.md` (task review ~:106, final review and code-review ~:145, re-review ~:171, compare ~:204) redirects with `> <file> 2>&1`, so the wrapper's diagnostics (including the bypass note) land in the file after Codex's text. The first line stays the status: the wrapper flushes it before writing stderr, and `test_the_status_is_the_first_line_when_stderr_is_merged_into_stdout` (and compare's equivalent) pin that. For `compare`, the controller reads the JSON between the status line and any trailing `codex-review.py:` diagnostic lines; say so where the answer is read
- **Bypass notice**: when any Codex output file holds the line beginning `codex-review.py: codex ran without its sandbox` (`SANDBOX_NOTE` in `codex-review.py`), the controller's report to the user for this spec (or small change) says once 「Codex 在這台機器上沒有 sandbox」, nothing more, without stopping the session. Because workspaces are deleted at each ticket's `problem-router:closing-a-plan`, the controller checks the output files (workspace `codex-*.txt` and `compare-*.txt`) there and, if one had the note, adds that sentence to the ticket's resolution comment; at the spec layer it checks `.superpowers/codex/*.txt` and adds it to the `## spec 層 review 的紀錄` comment. The report that ends the spec (or small change) says it once if any of those comments (or, for a small change, its own output files) has it
- The manual (`docs/manual/problem-router/problem-router.md`) says where the spec layer's record lives and the PR's new section, and its bypass paragraph (from #32) says the note is in the output files, which this ticket makes true, and that the controller mentions it once in its report
- Version: problem-router is already `0.4.0`; add one line to `CHANGELOG.md` `## 2026-11-19` ending `(#33)`
- Chinese prose rules: half-width `()` and `/`; connectives instead of dashes and semicolons; a colon only before a list or after a bold title; `**標題**：內文` with no spaces; no ending punctuation on list items
- Commit messages: Conventional Commits, English, no issue number, no attribution lines

## Review Focus

- A spec with every ticket closed and a code-review that found nothing: the comment still exists, saying 「無」 in each category, so "no record" can't be mistaken for "not done"
- Compaction during step 1 at the spec layer: the comparison done-marker and the record still have one fixed place to look
- One ticket: no second record, nothing listed twice in the PR
- `compare`'s answer file now ends with diagnostic lines when there are any: the controller still reads the JSON correctly
- The bypass notice: said once per spec, survives the workspace being deleted, never stops the session

---

### Task 1: Skill text and CHANGELOG

**Files:**
- Modify: `plugins/problem-router/skills/problem-router/findings.md`, `spec-layer.md`, `codex-review.md`
- Modify: `plugins/problem-router/skills/problem-router/SKILL.md` 〈小變更〉 only if the bypass notice needs a pointer there (the small change ends with `superpowers:finishing-a-development-branch`, with no closing-a-plan)
- Modify: `plugins/problem-router/skills/closing-a-plan/SKILL.md` item 5 (one pointer: check the workspace's Codex output files for the bypass note before the workspace is deleted, per `codex-review.md`)
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: `SANDBOX_NOTE`'s exact opening in `codex-review.py` at HEAD; the merged-stream tests in `tests/problem-router/problem-router/test_codex_review.py`

Every value in Global Constraints (the comment heading, the PR section name, the categories, the redirection, the notice sentence) goes in verbatim. Each rule lives in one file; the others point to it.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, then `grep -n '給使用者的回報' plugins/problem-router/skills/problem-router/*.md` and `grep -n 'codex-review.py \(review\|compare\).*>' plugins/problem-router/skills/problem-router/*.md`
Expected: OK, OK; every remaining 「給使用者的回報」 is either about the chat report alongside the record or not about the spec layer; every background command has `2>&1`

- [ ] **Step 3: Commit**

```bash
git add plugins/problem-router/skills/problem-router CHANGELOG.md
git commit -m "docs(problem-router): keep the spec layer's review record on the spec issue"
```

### Task 2: Manual

**Files:**
- Modify: `docs/manual/problem-router/problem-router.md`, and any other page under `docs/manual/` the change makes false

**Interfaces:**
- Consumes: Task 1 at HEAD

**要寫的主題**：
- spec 層 code-review 沒修的 findings 留在哪 (spec issue 的那則 comment，一張 ticket 時是 resolution comment)，PR 的新一節
- 沒有 sandbox 時：說明現在真的在輸出檔裡，controller 在回報裡提一句
- 有寫到「給使用者的回報」是唯一記錄的句子都改掉 (`grep -n '給使用者的回報' docs/manual -r`)

**對照來源**：`findings.md`、`spec-layer.md`〈收尾〉、`codex-review.md` at HEAD

Write per `docs/agents/manual.md`, `plugins/problem-router/skills/linting-a-manual/page-rules.md`, `readability.md`.

- [ ] **Step 1: Write the changes**
- [ ] **Step 2: Check**

Run: `python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`, and `check-links.py` scoped to `docs/manual` (`--orphan-exempt docs/manual/index.md --orphan-exempt docs/manual/dependencies.md`, `--no-link-to` for `docs/specs/`, `docs/superpowers/plans/`, `docs/spikes/`)
Expected: OK, OK, no findings

- [ ] **Step 3: Commit**

```bash
git add docs/manual
git commit -m "docs(problem-router): describe where the spec layer's review record lives"
```

## 執行紀錄

- **來源**：使用者在 #33 的內文與 2026-11-19 的 comment 決定兩件事。第一件是 spec 層 code-review 沒修的 findings 寫成 spec issue 上的一則 comment，PR body 也彙總。第二件是 Codex 不用 sandbox 時，controller 在結束這份 spec 的回報裡提一句，不附讓 sandbox 起得來的做法。spec 23 原本 (與 #23 上 #30 的說明 comment) 寫的是「多張 ticket 時，spec 層的誤報與不修建議寫進給使用者的回報」，這次改成 spec issue 上的 `## spec 層 review 的紀錄`，是人裁決過的功能變更
- **Task 1 與計畫不同的地方**：
  - 一張 ticket 時，那些項目在 ledger 裡保留 `Task final:` 前綴 (`findings.md` 新增 `Task final: minor (unfixed): <一句話>`)，`problem-router:closing-a-plan` 第 5 項照樣帶進 resolution comment，PR 的那一節靠這個前綴找出 spec 層的項目
  - `codex-review.py` 印 Codex 的原文時，原文最後沒有換行而後面還有診斷，就先補一個換行 (`print_result`)。否則 `2>&1` 會讓診斷接在原文最後一行，`compare` 的 JSON 讀不乾淨
  - spec 層多了一份本機草稿 `.superpowers/codex/spec-<spec issue 編號>-record.md`，當作這一層的 ledger，貼出時原樣變成那則 comment。理由是 re-review 可能跑很久，壓縮之後分類與裁決不能只放在 context 裡
- **最終 review 之後的修正** (3f70d46、c894ada)：
  - review 什麼都沒報的話，原本的寫法可能永遠不建草稿也不貼 comment。現在報告一回來就先建全部是「無」的草稿，不派 fix dispatch 的話分類完就貼
  - spec 層檢查 bypass 說明的範圍原本是 `.superpowers/codex/*.txt`，會讀到別份 spec 的輸出檔，現在縮成 `spec-<n>.txt` 與 `spec-<n>-*.txt`
  - 〈偏離〉只取紀錄裡的 `Ruling:` 行，不取比較的那一行。bypass 那一句放在三類之後，不放進〈裁決〉
- **裁決**：
  - Ruling: 背景指令一律 `> <檔案> 2>&1` — 另一種是每個輸出另開 `.err` 檔，但 #32 的 manual 已經說說明在輸出檔裡，而且狀態先行的契約在合併的串流下已有測試 — 之後新增的診斷都要以 `codex-review.py:` 開頭，`compare` 才讀得出 JSON
  - Ruling: bypass 那一句在刪 workspace 之前帶進每張 ticket 的 resolution comment 與 spec 層的紀錄 — 只在最後的報告查輸出檔的話，workspace 早就刪了 — 有些 resolution comment 會多一行
  - Ruling: 一張 ticket 時保留 `Task final:` 前綴 — 不加標記的話寫 PR 的人得猜哪些行是 spec 層的 — 兩個檔案各一條前綴規則
  - Ruling: 修掉 wrapper 的 `end=""` 接行問題，而不是在文件裡繞過它 — 那是 `2>&1` 暴露出的 wrapper 缺陷 — 一個 print 與兩條測試
  - Ruling: spec 層用本機草稿當 ledger — 只放在 context 裡的話壓縮就丟了 — 多一個本機檔案，tracker 仍只有一則 comment
  - Ruling: Task 2 的兩行修正由 controller 做 scoped re-review — 派 subagent 也只是跑同一個 grep — 最終 review 讀過整條 branch
  - Ruling: 最終修正的 glob 由 controller 改 — 修正者指出 n=1 會配到 spec 12 的檔案，那個值是我給的，另派一次修正比 scoped re-review 一起看還貴 — 三個檔案各一個 glob
- **沒修的 Minor**：
  - grep `^codex-review.py: codex ran without its sandbox` 在 Codex 的原文剛好在行首引用那一行時也會配到，機率低
  - 草稿那一段沒有明寫只適用多張 ticket，前後文已經限定
  - 一張 ticket 時 `Task final: compare <k>` 不會進 resolution comment，不採用的比較由它的 `Ruling:` 那一行帶進去
  - `compare` 步驟 4 用 subagent 的 JSON 覆寫答案檔時會蓋掉 bypass 說明，同一個 review 點的 review 輸出檔仍保有它
- **既有問題**：#35 (小變更沒有讓 Codex 加入的 review 點，所以 SKILL.md〈小變更〉那一句目前查不到檔案)、#36 (`test_the_leftover_files_are_not_kept` 平行跑時會失敗)

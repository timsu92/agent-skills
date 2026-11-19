# Codex review：第二個模型一起 review

Codex (OpenAI 的 CLI) 在 review 點與 subagent reviewer 同時跑，當第二意見，因為同一個模型家族的盲點會一起漏掉。所有關於 Codex review 的規則只寫在這份檔案，`ticket-layer.md`、`spec-layer.md` 與 SKILL.md 在各自的位置用一行連過來。唯一刻意的副本是 `ticket-layer.md` 裡 ledger 的 `Override:` 那一行，它抄了等級對應、`codex-task-<N>.txt` 與 `codex-final.txt` 的檔名、re-review 什麼時候讓 Codex 加入，以及 `Codex off for this session`，因為壓縮之後 controller 只讀 ledger。所以改這份檔案的檔名、等級對應或 re-review 規則時，也要一起改那一行。Codex 不能用的時候 review 點照樣運作，只是少一個 reviewer。

## 呼叫腳本

腳本 `codex-review.py` 和這份檔案放在同一個資料夾，用這支 skill 自己的資料夾找它，寫法如下。

```bash
python3 <這支 skill 的資料夾>/codex-review.py check
python3 <這支 skill 的資料夾>/codex-review.py review --base <ref> --spec <spec 路徑[#錨點]> --plan <plan 路徑> [--findings <路徑> [--brief <路徑>]]
python3 <這支 skill 的資料夾>/codex-review.py compare <說明檔>
```

- `check`：Codex 能不能用
- `review`：先做同一個檢查，通過了才跑 Codex review。範圍是 `--base <ref>` 或 `--commit <sha>` 擇一，`--spec` 必填，`--spec` 與 `--plan` 都可以重複
- `--findings`：修正之後的 re-review 用，指到上一輪交給修正者的清單。腳本把它的路徑列給 Codex，要 Codex 對清單裡的每一條回報修好了沒有，再回報這一輪的修正有沒有弄壞新的東西
- `--brief`：只能和 `--findings` 一起用，指到修正者拿到的任務說明
- `compare`：同一個檢查通過之後，請 Codex 比較兩種做法。只收一個參數，是已經存在的說明檔，格式與用法見〈比較做法〉

`--findings` 與 `--brief` 各只能給一次，而且都要是已經存在的檔案，不然腳本以結束碼 2 停下來，因為 Codex 讀不到清單的話，re-review 會悄悄變成一般的 review。

輸出的第一行是狀態，`review` 與 `compare` 在後面接 Codex 的原文，腳本不解析 `review` 的原文，只檢查 `compare` 的原文是不是 JSON 物件而且有四個欄位。每一種狀態的結束碼都是 0，所以讀第一行，不看結束碼。結束碼不是 0 的時候不是狀態，而是呼叫錯了 (參數不對是 2，讀不到 `findings.md` 的回報欄位是 1)，照 stderr (背景執行時在輸出檔裡) 的訊息改正呼叫。

**背景執行的指令一律把 stderr 一起導進輸出檔** (`> <檔案> 2>&1`)，因為腳本把診斷寫在 stderr，只導 stdout 的話它們不會留在任何檔案裡，包括〈Codex 的 sandbox〉的那一行說明。腳本先送出狀態才寫 stderr，所以檔案的第一行仍是狀態，後面接 Codex 的原文，原文後面可能再接 `codex-review.py:` 開頭的診斷行。

給 Codex 的是 spec、plan、findings 與 brief 的**路徑** (spec 帶錨點)，不貼全文。plan 的 **Spec:** 那一行常常有好幾個路徑與錨點，有幾個就重複幾次 `--spec`，只給一個的話其他的 Codex 看不到。回報欄位、`CLAUDE.md` 與 sandbox 腳本自己處理，所以 controller 不另外加參數，也不在別處貼回報欄位。

## 狀態

| 狀態 | 意思 | controller 做什麼 |
|---|---|---|
| `ok` | `check` 是 Codex 能用，`review` 與 `compare` 是後面接 Codex 的原文 | 往下做，原文照〈Codex 的等級〉處理 |
| `unavailable not-installed` | 沒有裝 Codex | 停下整個 session，照〈開工檢查〉問使用者 |
| `unavailable not-logged-in` | 沒有登入 Codex | 停下整個 session，照〈開工檢查〉問使用者 |
| `skipped inside-codex` | 這條 pipeline 本身跑在 Codex 裡 | 整個 session 都不再呼叫 Codex，也不問，不告訴使用者 |
| `skipped error` | Codex 跑失敗 (網路、當掉、沒有輸出，或 sandbox 在這一次跑裡起不來，見〈Codex 的 sandbox〉) | 略過這一次，這個 review 點只用 subagent reviewer，不告訴使用者 |
| `skipped rate-limited` | Codex 撞到用量上限，而且重置太晚、查不到重置時間，或等過之後重跑還是撞到 | 同 `skipped error`，詳見〈用量上限與逾時〉 |
| `skipped timeout` | Codex 太久沒回，`review` 或 `compare` 的第一次跑超過 30 分鐘、整個 50 分鐘用完，或登入檢查超過 60 秒 | 同 `skipped error`，詳見〈用量上限與逾時〉 |

`unavailable` 開工時與中途都一樣處理，因為中途才登入過期或被移除，使用者也要知道之後的 review 少了 Codex。停下來的是整個 session，不是 [pausing.md](pausing.md) 的暫停那張 ticket，所以不寫問題 comment。使用者回答之後，手上已經回來的 reviewer 報告照常往下處理。

`skipped` 靜默略過，因為暫時性的失敗不該打斷使用者。其中只有 `skipped inside-codex` 是整個 session 都不再呼叫 Codex，其他的 `skipped` 只管這一次，下一個 review 點照常呼叫。

上表的「controller 做什麼」寫的是 `review`。`compare` 的 `unavailable` 與 `skipped` 不是少一個 reviewer，而是改派 subagent，見〈比較做法〉。`compare` 回 `unavailable` 時仍然照上表停下整個 session，順序是先問使用者，同一個回合派〈比較做法〉步驟 4 的 subagent，不等使用者的回答。

## Codex 的 sandbox

sandbox 是 Codex 限制自己能讀寫什麼的隔離機制，腳本自己決定要不要用它，controller 不傳參數，也不處理結果，只在報告裡轉述一件事，見〈沒有 sandbox 時的通知〉。

- **container (含 Docker、Podman、LXC)**：不用 sandbox。sandbox 在 container 裡通常起不來，而 container 本身就是隔離，所以不依賴它，也不試
- **其他環境的 `review` 與 `compare`**：開跑前先用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試一次，最多 60 秒，不跑模型也不花用量。結束碼不是 0 而且 stderr 有 `bwrap:` 開頭的行，就是 sandbox 在這台機器上起不來，腳本改成不用 sandbox 跑，並在 stderr 說明原因與讓它起得來的做法 (給 bwrap 一份 AppArmor profile，Ubuntu 24.04 以後適用，或在整台機器開放 unprivileged user namespaces)。其他結果都維持唯讀，照常執行，包括結束碼 0 (就算有 `bwrap:` 的行)、別種失敗、試超過 60 秒、`codex` 跑不起來。每次呼叫只試一次，用量上限之後的重跑沿用同一組參數
- **`check`**：不試

試通過而真正跑的時候 sandbox 還是起不來 (stderr 有 `bwrap:` 開頭的行) 時，仍然是 `skipped error`。

起不來就不用 sandbox 是使用者決定的，理由見 agent-skills repo 的 ADR 0002，不要改回唯讀。狀態照 Codex 這一次的結果給，成功就是 `ok`，所以狀態看不出有沒有用 sandbox，要看輸出檔裡有沒有那一行說明。

### 沒有 sandbox 時的通知

腳本不用 sandbox 時，在 stderr 寫一行 `codex-review.py: codex ran without its sandbox` 開頭的說明，背景指令的 `2>&1` 讓它落在輸出檔裡 Codex 的原文後面，自己占一行。這不是狀態，也不讓 session 停下來，controller 只做兩件事：

- **留在 comment 裡**：workspace 在每張 ticket 的 `problem-router:closing-a-plan` 之後就刪了，所以在它的第 5 項、刪 workspace 之前，檢查 workspace 的 `codex-*.txt` 與 `compare-*.txt`，有一個有那一行，就在 ticket 的 resolution comment 加「Codex 在這台機器上沒有 sandbox」。spec 層檢查 `.superpowers/codex/spec-<spec issue 編號>.txt` 與 `spec-<spec issue 編號>-*.txt`，小變更檢查 `.superpowers/codex/issue-<n>.txt` 與 `issue-<n>-*.txt` (那個資料夾不清，別份 spec 或別張 issue 留下的說明不算，而 `-*` 只比對到修正與比較的輸出檔，不會比對到 `issue-<n>0.txt`)，有就在貼出之前加進紀錄的草稿，放在三類之後的最後一行 (見 [spec-layer.md](spec-layer.md)〈收尾〉)。這些 comment 是留得住的紀錄，結束的報告讀它們
- **只說一次**：只在結束這份 spec (或小變更) 的報告說「Codex 在這台機器上沒有 sandbox」，`problem-router:closing-a-plan` 的回報與中途的報告都不提。那些 comment 有那一句，結束的報告就說，小變更讀的是它的 `## 小變更 review 的紀錄`

檢查用 `grep -l '^codex-review.py: codex ran without its sandbox' <檔案>...`。

## 用量上限與逾時

這兩件事腳本自己處理，controller 不查用量也不自己計時，只讀第一行的狀態：

- **用量上限**：Codex 的 review 或比較失敗，而且 stderr 或 Codex 寫進 `-o` 的文字含 `usage limit` (不分大小寫)，腳本就向 Codex 查用量什麼時候重置，等完再把同一個 review 或比較跑一次。只有等完重置時間再加 30 秒 (重置時間已經過了就不用等) 之後，整個 50 分鐘還剩至少 10 分鐘才等，因為時間比這少的重跑很少跑得完一次 review，為它等不值得。剩不到 10 分鐘、查不到或查超過 60 秒的不等，馬上回 `skipped rate-limited`，再跑一次還是撞到上限的也是。腳本不在開跑前預查用量，所以撞到上限最多損失一次 review 或比較
- **逾時**：第一次跑超過 30 分鐘就被停掉，登入檢查 (`check` 和 `review` 開頭都有) 超過 60 秒，或整個 50 分鐘用完，狀態都是 `skipped timeout`。重跑沒有自己的 30 分鐘，它的上限是 50 分鐘剩下的時間，逾時回的是 `skipped timeout`，不是 `skipped rate-limited`。sandbox 試跑 (見〈Codex 的 sandbox〉) 超過 60 秒不是逾時，腳本當作 sandbox 沒問題而照常跑

**一次 `review` 或 `compare` 最久 50 分鐘**，從呼叫開始算，登入檢查、sandbox 試跑 (只有 container 外的 `review` 與 `compare`)、第一次跑、查用量重置時間、等重置與重跑都在裡面。`check` 沒有這個總上限，它只有 60 秒的登入檢查。每一步的上限是它自己的上限與 50 分鐘剩下的時間裡比較小的那個，自己的上限是登入檢查 60 秒、sandbox 試跑 60 秒、第一次跑 30 分鐘、查用量重置時間 60 秒。

沒撞到上限的話最久約 32 分鐘 (登入檢查 60 秒、sandbox 試跑 60 秒，加上 30 分鐘的第一次跑)。`review` 與 `compare` 在背景執行，所以指令沒結束就繼續等，不要因為超過 30 分鐘就當作卡住，也不要停掉它。腳本每一種情況都會給出狀態並在 50 分鐘內結束 (再加一兩秒停掉 Codex)，結束時檔案的第一行就是狀態。

## 開工檢查

跑一次 `check`，位置在：

- spec 層開 integration branch 之前。只有一張 ticket 時不開 integration branch，檢查照跑，位置是第一張 ticket 開 worktree 之前
- 小變更開 worktree 之前

**每個 session 在這份 spec 上做第一件事之前跑一次**，因為「不用 Codex」只管選了它的那個 session。新開的 spec 在開 integration branch 之前跑，接手已經開工的 spec 或 ticket 迴圈的新 session (例如隔天接著做) 在做第一件事之前跑，小變更每個 session 也跑。同一個 session 已經跑過就不再跑，壓縮不算新 session，因為壓縮之後靠下面的 comment 與 ledger 接著做。

`check` 回 `ok` 或 `skipped` 就開工。回 `ok` 或 `skipped inside-codex` 以外的 `skipped` (例如登入檢查逾時的 `skipped timeout`) 時，這個 session 的 Codex 是開著的，所以 spec issue (小變更是它的 issue) 上最新那則 Codex 的 comment 如果寫的是「不用 Codex」，就補一則寫上日期與「Codex 恢復使用」的新 comment，ledger 照最新那則寫 (見下面)。這幾種 `skipped` 也補，因為這個 session 沒有選不用，之後每個 review 點照常呼叫，失敗就照〈狀態〉略過，不補的話 ledger 會照前一個 session 的「不用 Codex」關掉整個 session 的 Codex。只有 `skipped inside-codex` 不補，因為那種 session 本來就不呼叫 Codex。

回 `unavailable` 時，停下整個 session，問使用者要哪一個：

- 安裝 Codex，裝好之後重跑 `check`
- 登入 Codex，登好之後重跑 `check`
- 不用 Codex 繼續

**不用 Codex 繼續**：這個 session 之後的每個 review 點都不呼叫 Codex，也不再問，包括中途才變成 `unavailable` 的情況。這個選擇記在兩個地方，因為壓縮之後 controller 只讀得到寫下來的東西，讀不到這個選擇就會在下一個 task review 再問一次：

- spec 層：在 spec issue 留一則 comment，寫明日期與「這個 session 不用 Codex」，放在 [spec-layer.md](spec-layer.md)〈授權〉那則 comment 旁邊。開工檢查到第一份 ledger 之間隔著 `superpowers:writing-plans`，一張做完到下一張開始之間 `problem-router:closing-a-plan` 又刪掉前一張的 ledger，這兩段只有 spec issue 留得住。小變更沒有 spec issue，所以留在 SKILL.md〈小變更〉步驟 1 開的那張 issue 上
- ledger：`Override:` 那一行結尾寫 `Codex off for this session`，見 [ticket-layer.md](ticket-layer.md)〈`superpowers:subagent-driven-development`〉。每份新的 ledger 開出來時，照 spec issue 上**最新**那則 Codex 的 comment 抄，它寫不用就寫，寫恢復使用就不寫。選的當下已經開著一份 ledger (中途才變成 `unavailable`) 時，馬上把這一句補在那份 ledger 的 `Override:` 那一行。接手一份前一個 session 留下的 ledger 時，開工檢查之後也照最新那則 comment 改它。並行時每張 ticket 的 controller 各自照做

**完成判準**：`check` 的狀態已經讀到，回 `unavailable` 的話使用者已經回答，選了不用 Codex 的已經寫成 spec issue 或小變更 issue 上的 comment 與手上那份 ledger 的 `Override:`，`ok` 或 `skipped inside-codex` 以外的 `skipped`，而最新的 comment 寫不用的，已經補上恢復使用的 comment。

## task review

每個 task 的 review 都跑 Codex，與 SDD 派 task reviewer 同時開始，兩邊都回來才進 fix round 1。ledger 的 `Override:` 那一行帶 `Codex off for this session` 的話例外，不呼叫也不問，只等 task reviewer。

1. 派 task reviewer 的同一個回合，把 Codex 放到背景執行，輸出導到這張 plan 的 workspace 裡的 `codex-task-<N>.txt`，檔名固定，壓縮之後靠它找回結果。背景的做法用 harness 提供的，指令結束時 harness 會通知，那時檔案才寫完整

   ```bash
   python3 <這支 skill 的資料夾>/codex-review.py review --base <這個 task 的 BASE> --spec <plan 的 **Spec:** 那一行的第一個路徑，帶錨點> [--spec <其他的>]... --plan <這份 plan 的檔案> > <workspace>/codex-task-<N>.txt 2>&1
   ```

   這個指令最久 50 分鐘 (見〈用量上限與逾時〉)，所以 task reviewer 先回來也繼續等，不要中途放棄

2. 等 task reviewer 與 Codex 都回來。Codex 回來的意思是背景指令結束了，讀檔案的第一行，`ok` 就讀後面的原文，`unavailable` 照〈狀態〉，`skipped` 就只等 task reviewer
3. 兩邊的 findings 合在一起，照〈Codex 的等級〉與 [findings.md](findings.md)〈分類與處理〉分類，才進 fix round 1。Codex 先回來也不先修，因為一輪修正要帶齊所有 findings，不要多一輪

**完成判準**：task reviewer 的報告到了，而且 Codex 的檔案第一行是 `ok` 並且原文讀過，或第一行是 `skipped`。第一行是 `unavailable` 的，使用者回答之後也算。

## Codex 的等級

Codex 的原文是一份 review 報告，沒有現成的 finding 清單，controller 自己讀。它的等級對應到 [findings.md](findings.md) 的等級：

- P0、P1：Critical
- P2：Important
- P3：Minor

對應之後，Codex 的 findings 與該 review 點 subagent reviewer 的 findings 一起照 [findings.md](findings.md)〈分類與處理〉分類。兩邊指到同一處、同一個問題的算重複，合併成一條並註明兩邊都提了。腳本已經要求 Codex 對每條 Critical 與 Important 附上觸發條件、可能性與修正成本，所以 [findings.md](findings.md)〈分類與處理〉裡很難發生又很難修的那一類，照同樣的欄位判斷。

## 最終 review 與 code-review

ticket 層的最終 review、spec 層的 `mattpocock-skills:code-review`、只有一張 ticket 時兩者合成的 review，以及小變更的 `mattpocock-skills:code-review` (`/mattpocock-skills:implement` 最後跑的那一次) 都跑 Codex，與派 subagent reviewer 同時開始，兩邊都回來才進修正。這個 session 不用 Codex 的話就不呼叫也不問，只等 subagent reviewer。ticket 層看 ledger 的 `Override:` 那一行有沒有 `Codex off for this session`，spec 層看 spec issue 上最新那則 Codex 的 comment 寫的是不是不用，小變更沒有 ledger，所以也看它自己的 issue 上最新那則。

| review 點 | `--base` | `--spec` / `--plan` | 輸出檔 |
|---|---|---|---|
| ticket 層最終 review | plan 的 **Base:**，也就是 integration branch | plan 的 **Spec:** 那一行的每個路徑 (帶錨點)，各一個 `--spec`，另外加這份 plan | `<workspace>/codex-final.txt` |
| spec 層 code-review | 長期主線 | 這份 spec，另外 **Spec:** 指到這份 spec 的每一份 plan 各一個 `--plan` | `.superpowers/codex/spec-<spec issue 編號>.txt` |
| 只有一張 ticket 時合成的 review | 長期主線，這時 **Base:** 寫的就是它 | 同 ticket 層最終 review | `<workspace>/codex-final.txt` |
| 小變更 code-review | 長期主線 | 下面的 issue 檔，小變更沒有 plan，所以不給 `--plan` | `.superpowers/codex/issue-<n>.txt` |

`<workspace>` 是這張 plan 的 SDD workspace，task review 的 `codex-task-<N>.txt` 也在那裡。spec 層沒有 workspace，所以它的檔案放在 integration branch 那個 checkout 的根目錄下的 `.superpowers/codex/`。小變更也沒有，它的檔案放在它的 worktree 的根目錄下的 `.superpowers/codex/`，檔名裡的 `<n>` 是小變更那張 issue 的編號。這個資料夾不存在就建起來，並放一個內容是 `*` 的 `.gitignore`，因為這些檔案是 controller 的工作檔，不該出現在 `git status`。

```bash
mkdir -p .superpowers/codex && { [ -e .superpowers/codex/.gitignore ] || echo '*' > .superpowers/codex/.gitignore; }
```

**小變更的 issue 檔**：Codex 與比較做法的 subagent 都讀不到 tracker，所以小變更一進 code-review，不論這個 session 用不用 Codex，controller 都照 `docs/agents/issue-tracker.md` 讀出小變更那張 issue 的本文與每一則 comment，原樣存成 `.superpowers/codex/issue-<n>-body.md`。comment 也要存，因為小變更的補充與暫停的回答都留在 comment，補充與回答不寫進本文。之後每次用到它之前 (每次呼叫 Codex、每寫一份說明檔) 都重寫一次，因為分類時暫停的問題是在 issue 的 comment 回答的，re-review 與比較要看得到那個回答。

1. 派 reviewer 的同一個回合，把 Codex 放到背景執行，輸出導到上表的檔案，檔名固定，壓縮之後靠它找回結果。spec 層與小變更先照上面建好 `.superpowers/codex/`，小變更也先寫好 issue 檔 (不用 Codex 時也寫)。這個指令一樣最久 50 分鐘 (見〈用量上限與逾時〉)，所以 reviewer 先回來也繼續等

   ```bash
   python3 <這支 skill 的資料夾>/codex-review.py review --base <上表> --spec <上表> [--spec <其他的>]... [--plan <上表>]... > <上表的輸出檔> 2>&1
   ```

2. 等每一個 reviewer 與 Codex 都回來。Codex 回來的意思是背景指令結束了，讀檔案的第一行，`ok` 就讀後面的原文，`unavailable` 照〈狀態〉，`skipped` 就只等 subagent reviewer
3. 所有 reviewer 的 findings 與 Codex 的 findings 合在一起，照〈Codex 的等級〉與 [findings.md](findings.md)〈分類與處理〉分類，才進修正。Codex 先回來也不先修，因為一次 fix dispatch 要帶齊完整的清單。`mattpocock-skills:code-review` 的 Standards 與 Spec 報告照舊分開呈現，Codex 是第三份，不併進任何一軸

**完成判準**：每一個 subagent reviewer 的報告到了，而且 Codex 的檔案第一行是 `ok` 並且原文讀過，或第一行是 `skipped`。第一行是 `unavailable` 的，使用者回答之後也算。

## re-review

修正之後的 scoped re-review，只在**那一輪修的 finding 裡有 Codex 提的**時才讓 Codex 加入，Codex 與 subagent 都提的重複 finding 也算。判斷靠 findings 檔裡每一條的 `(Codex)` 標記 (見下面的步驟 1)。那一輪修的 finding 都沒有這個標記，也就是都是 subagent 提的時候，不呼叫 Codex，因為它沒有東西要確認。Codex 是加入 scoped re-review，不取代它，也不單獨跑。這個 session 不用 Codex 時一樣不呼叫。

四處都適用：task review 的每一輪 fix round、最終 review 的 fix wave (只有一張 ticket 時是合成的 review 的 fix dispatch)、spec 層 code-review 的 fix dispatch、小變更 code-review 的 fix dispatch。

| 修正的是 | findings 檔 | `--brief` | 輸出檔 |
|---|---|---|---|
| task 的第 k 輪 fix round | `<workspace>/fix-<N>-<k>.md` | `<workspace>/task-<N>-brief.md` | `<workspace>/codex-task-<N>-fix<k>.txt` |
| 最終 review 的 fix wave | `<workspace>/final-fixes.md` | 不給 | `<workspace>/codex-final-fix.txt` |
| spec 層 code-review 的 fix dispatch | `.superpowers/codex/spec-<spec issue 編號>-fixes.md` | 不給 | `.superpowers/codex/spec-<spec issue 編號>-fix.txt` |
| 小變更 code-review 的 fix dispatch | `.superpowers/codex/issue-<n>-fixes.md` | 不給 | `.superpowers/codex/issue-<n>-fix.txt` |

`--base` 是 `FIX_BASE`，也就是上一次 review 看到的那個 head，跟 scoped re-reviewer 看的範圍一樣。`--spec` 與 `--plan` 照它重新 review 的那個點：task review 照〈task review〉，另外三處照上一節的表，其中小變更先照上一節重寫 issue 檔再交給 `--spec`。task 以外的修正者沒有另外的任務說明，findings 檔就是它唯一拿到的東西，所以不給 `--brief`。

1. fix dispatch 派出去之前，把要交給修正者的清單原樣寫進上表的 findings 檔，也就是分類之後的清單，不是 reviewer 的原始回報，Codex 提的與 subagent 提的都在裡面。每一條都寫出提它的 reviewer，Codex 提的 (包含 Codex 與 subagent 都提的) 標 `(Codex)`，上一次 re-review 時 Codex 回報的 (沒修好的或新弄壞的) 也標 `(Codex)`，因為壓縮之後 controller 只讀得到這份檔案。先寫檔再派，因為 Codex 讀的要跟修正者拿到的是同一份
2. 修正者回報、controller 照該 review 點的做法備好 scoped re-review 之後，派 scoped re-reviewer 的同一個回合，把 Codex 放到背景執行

   ```bash
   python3 <這支 skill 的資料夾>/codex-review.py review --base <FIX_BASE> --spec <同這個點的 review> [--spec <其他的>]... [--plan <同這個點的 review>]... --findings <上表的 findings 檔> [--brief <上表的 brief>] > <上表的輸出檔> 2>&1
   ```

3. 等 scoped re-reviewer 與 Codex 都回來，讀法同上一節的步驟 2。Codex 的原文有兩部分，findings 檔裡每一條修好了沒有 (沒修好的寫出還差什麼)，以及這一輪的修正新弄壞了什麼。沒修好的與新弄壞的，跟 scoped re-reviewer 的 NOT ADDRESSED 與 fix diff 裡的新問題一起帶進後續處理，task 的 fix round 照 SDD 的 fix loop，最終 review 與 code-review 裁決殘留，都不重新分類，等級照〈Codex 的等級〉
4. 只有 task 的 fix round 會有下一輪。下一輪的 findings 檔照步驟 1 重寫，沒修好的與新弄壞的照它們原本的標記帶過去，Codex 在這一輪回報的也標 `(Codex)`。檔裡有 `(Codex)` 標記的，就照這四步再來一次，k 加一

**完成判準**：scoped re-reviewer 的報告到了，而且 Codex 的檔案第一行是 `ok` 並且原文讀過，或第一行是 `skipped`。那一輪沒有呼叫 Codex 的，只要 scoped re-reviewer 的報告到了。

## 比較做法

一條 finding 提的不是缺陷，而是「換一種做法比較好」，而且 controller 讀完 spec、ADR 與 manual 還是判斷不了誰對時，才跑比較。這三份文件已經分得出對錯的，直接照它們分類，不比較，因為一次比較最久 50 分鐘。提這條 finding 的是 subagent reviewer 還是 Codex 都一樣。比較發生在 [findings.md](findings.md)〈分類與處理〉的時候，所以 task review、最終 review、spec 層與小變更的 code-review 都用得到。只比較這一輪會修的 finding，也就是 Critical、Important，以及最終 reviewer 挑進 fix wave 的 Minor。task review 的 Minor 先照 [findings.md](findings.md) 記成其他 Minor 延後，到最終 review 時最終 reviewer 挑了它才比較。spec 層與小變更 code-review 報的、只會列進紀錄 (見 [spec-layer.md](spec-layer.md)〈收尾〉與 [SKILL.md](SKILL.md)〈小變更〉) 的 Minor 不比較，因為不管比較的結果是什麼，它這一輪都不修。

比較的結果只是 controller 分類這一條 finding 時的參考。它不改程式碼，要不要改仍照 [findings.md](findings.md) 分類之後的處理。

1. 寫說明檔。controller 寫，每一次比較一份，檔名固定，壓縮之後靠它找回來。k 是同一個 review 點的第幾次比較，從 1 開始

   | 比較發生在 | 說明檔 | 答案檔 |
   |---|---|---|
   | task N 的 review | `<workspace>/compare-<N>-<k>.md` | `<workspace>/compare-<N>-<k>.txt` |
   | ticket 層最終 review (含只有一張 ticket 時合成的 review) | `<workspace>/compare-final-<k>.md` | `<workspace>/compare-final-<k>.txt` |
   | spec 層 code-review | `.superpowers/codex/spec-<spec issue 編號>-compare-<k>.md` | `.superpowers/codex/spec-<spec issue 編號>-compare-<k>.txt` |
   | 小變更 code-review | `.superpowers/codex/issue-<n>-compare-<k>.md` | `.superpowers/codex/issue-<n>-compare-<k>.txt` |

   spec 層與小變更的資料夾與它的 `.gitignore` 照〈最終 review 與 code-review〉建。說明檔是 Markdown，正好這三個二級標題，每個標題底下都要有內容

   - `## spec`：這條 finding 牽涉的 spec 段落，寫路徑加錨點，有相關的 ADR 或 manual 也寫路徑。小變更沒有 spec，寫它的 issue 檔 `.superpowers/codex/issue-<n>-body.md`，寫說明檔之前先照〈最終 review 與 code-review〉重寫它
   - `## 實作者的做法`：實作者怎麼做，以及為什麼
   - `## reviewer 的替代做法`：reviewer 提的替代做法，以及為什麼

   spec、ADR 與 manual 寫**路徑**，不貼全文，Codex 與 subagent 自己去讀。缺一個標題或有一節是空的，腳本以結束碼 2 停下來，訊息會說是哪一個，這不是狀態，照訊息補好說明檔再呼叫

2. 判斷這一次交給誰。ledger 的 `Override:` 那一行帶 `Codex off for this session` (spec 層看 spec issue、小變更看它自己的 issue 上最新那則 Codex 的 comment 寫的是不是不用) 就不呼叫 Codex，直接進步驟 4。否則把 Codex 放到背景執行，輸出導到答案檔

   ```bash
   python3 <這支 skill 的資料夾>/codex-review.py compare <說明檔> > <答案檔> 2>&1
   ```

   這個指令與 `review` 一樣最久 50 分鐘 (見〈用量上限與逾時〉)，所以指令沒結束就繼續等。其他 finding 可以先照 [findings.md](findings.md) 分類，但是進 fix loop 或 fix dispatch 之前要等到這一條比較有結果，因為一次修正要帶齊分類之後的清單

3. 指令結束之後讀答案檔的第一行。`ok` 就讀後面的 JSON，往下進步驟 5。JSON 後面可能接 `codex-review.py:` 開頭的診斷行，那些不是 JSON 的一部分，讀 JSON 時略過。`unavailable` 時先照〈狀態〉停下整個 session 問使用者，同一個回合進步驟 4 派 subagent，不等使用者的回答。`skipped` (任何一種原因，包括跑的時候 sandbox 還是起不來而回的 `skipped error`) 也進步驟 4，而且不告訴使用者

4. 改派一個 subagent 比較。給它同一份說明檔的路徑和 `compare-schema.json` 的路徑 (和 `codex-review.py` 在同一個資料夾)，要它讀說明檔、檔裡列的路徑與相關的程式碼，比較兩種做法，再照 `compare-schema.json` 的形狀只回一個 JSON 物件。模型一律用最強的，不論是哪個 review 點，因為這是在判斷設計而不是機械地檢查，降級的話比較就沒有價值。subagent 回來之後，把答案檔改寫成第一行 `ok`，後面接它的 JSON 原文，這樣步驟 5 以後不用管是誰回答的

5. 讀 JSON。`implementer` 與 `reviewer` 各有 `pros` 與 `cons`，`recommendation` 是 `implementer`、`reviewer` 或 `undecided`，`reason` 說明理由。controller 把它當分類這條 finding 的參考，自己決定採不採用 reviewer 的做法。採用的照 [findings.md](findings.md)〈分類與處理〉分類 (直接修等)。不採用的算處理過，不用再分類，形狀與計數見 [findings.md](findings.md)〈分類與處理〉的比較做法那一段。`undecided` 不是答案，它只表示兩邊都有道理，controller 照分類判準處理。不論採用、不採用或 `undecided`，決定符合 [pausing.md](pausing.md)〈什麼會暫停〉的就交人，照那份檔案暫停

6. 記錄。task review 與最終 review 在 ledger 寫一行，`<N>` 在最終 review 寫 `final`，`<採用或不採用，為什麼>` 寫出 controller 的決定和理由。不採用的另外寫一行 `Ruling:`，形狀照 [findings.md](findings.md)〈分類與處理〉的比較做法那一段，因為 SDD 收尾的〈Rulings I made〉與 `problem-router:closing-a-plan` 只讀 `Ruling:` 行。不採用的先寫 `Ruling:` 行再寫下面這一行，因為下面這一行是這次比較做完的標記

   ```
   Task <N>: compare <k> — <finding> — <recommendation> — <採用或不採用，為什麼>
   ```

   spec 層與小變更沒有 ledger，所以寫進紀錄的草稿，spec 層是 `.superpowers/codex/spec-<spec issue 編號>-record.md`，小變更是 `.superpowers/codex/issue-<n>-record.md`，一次比較一行，形狀照上面但是不寫 `Task <N>: `，不採用的 `Ruling:` 行也一樣。草稿之後原樣貼成 comment，spec 層貼在 spec issue 上，標題是 `## spec 層 review 的紀錄`，小變更貼在它的 issue 上，標題是 `## 小變更 review 的紀錄`，做法見 [spec-layer.md](spec-layer.md)〈收尾〉與 [SKILL.md](SKILL.md)〈小變更〉。給使用者的回報可以再提它們，但紀錄是那則 comment

**壓縮之後**：比較要跑很久，壓縮可能發生在 Codex 還在背景跑或 subagent 還沒回來的時候，而答案檔直到步驟 3 或 4 才有內容，ledger 也到步驟 6 才有那一行。所以 workspace 裡有 `compare-<N>-<k>.md` (最終 review 是 `compare-final-<k>.md`)，而 ledger 沒有對應的 `Task <N>: compare <k>` 那一行，就是這次比較還沒做完，不要重開一次 (k 加一會留下沒用的檔案，同一個 k 會讓兩邊寫同一個答案檔)，也不要不等它就進 fix round 1 或 fix wave。照答案檔接著做：

- 步驟 4 的 subagent 已經派出去而還沒回來，就繼續等，不論答案檔寫什麼，因為 Codex 回的 `skipped` 或 `unavailable` 在 subagent 回來改寫之前還留在檔案裡，照它做會再派一個 subagent
- 答案檔是空的或還不存在，而背景指令還沒結束，就繼續等
- 第一行是 `ok`，從步驟 5 接著做
- 第一行是 `skipped` 或 `unavailable`，或背景指令已經結束而答案檔不存在、是空的，而且沒有 subagent 在跑，從步驟 4 接著做

spec 層與小變更沒有 ledger，紀錄的草稿是它的替身 (見 [spec-layer.md](spec-layer.md)〈收尾〉)，spec 層是 `.superpowers/codex/spec-<spec issue 編號>-record.md`，小變更是 `.superpowers/codex/issue-<n>-record.md`。草稿裡的 `compare <k>` 那一行，就是 ledger 的 `Task <N>: compare <k>` 那一行。`.superpowers/codex/` 裡有說明檔 (`spec-<spec issue 編號>-compare-<k>.md` 或 `issue-<n>-compare-<k>.md`)，而草稿沒有對應的 `compare <k>` 那一行，就是這次比較還沒做完，照上面同一張清單判斷從哪一步接著做。findings 檔 (`spec-<spec issue 編號>-fixes.md` 或 `issue-<n>-fixes.md`) 已經存在，表示在它之前的比較都已經用掉了，fix dispatch 帶著分類之後的清單派出去了。草稿已經貼成紀錄那則 comment (`## spec 層 review 的紀錄` 或 `## 小變更 review 的紀錄`) 的話，每一次比較都做完了，不再做任何一次。

**完成判準**：答案檔的第一行是 `ok` 而且 JSON 讀過，不論是 Codex 還是 subagent 答的，並且上面那一行已經記下來。`unavailable` 的使用者回答不影響這次比較，只影響之後的 review 點。

## 只有一張 ticket 時

最終 review 與 code-review 合成一次，SDD 的最終 reviewer、Standards、Spec 與 Codex 四路平行，之後一次 fix dispatch、一次 re-review，流程寫在 [spec-layer.md](spec-layer.md)〈收尾〉，這份檔案只管 Codex 這一路。review 用〈最終 review 與 code-review〉表的第三列，修正之後的 re-review 用〈re-review〉表的第二列。

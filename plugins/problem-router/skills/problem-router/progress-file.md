# 進度檔：做到哪裡只看這一份

一組 ticket 一份進度檔，一列一件事，只往後加，不改也不刪舊的列。session 被壓縮、或換一個 session 接手時，靠它知道哪些做完了、接著做哪一個，不靠記憶，也不靠摘要。

每一份只由負責的人寫。一組的由它的 owner 與派出去的 subagent 寫同一份，小變更也算一組。總機 (見 [main-session.md](main-session.md)) 寫自己的 `<spec 編號>-acceptance.tsv`，第一次要寫時就建，記它正在替哪一組做什麼、叫了哪一組、哪一組在等空位、叫停期間叫停了哪幾組，以及整份 spec 的驗收。別人當 owner 的組它只讀不寫，owner 不在時也一樣，因為使用者的 hook 可能把一個 session 最後寫的那一份當成它自己的進度，總機就會因為別組的進度被叫停。

## 檔案都在主 checkout 的 `.problem-router/`，不進版控

放在主 checkout 而不是 worktree，因為 worktree 刪掉時裡面的檔案會跟著消失。

```
<主 checkout>/.problem-router/
├── .gitignore               內容只有一行 *，所以不用改 repo 自己的 .gitignore
├── progress/<組名>.tsv      進度檔
├── reviews/<組名>/          存給 Codex 讀的 ticket 與 spec、每一輪 review 與驗收的報告、findings、改決定的評估
├── owners/<組名>.md         好幾組時，主 session 給那一組 owner 的第一則指示，最後一行記它現在的名字
└── prototypes/              實測與 demo 用的 prototype，整份 spec 結束才刪
```

**組名**是這一組的 integration branch 名稱最後一個 `/` 之後的部分，例如 `spec/75-main-flow` 的進度檔是 `75-main-flow.tsv`。一組只有一張 ticket 或小變更時沒有另開 integration branch，用 ticket branch 的名稱，例如 `ticket/12-csv-export` 是 `12-csv-export.tsv`。branch 還沒開就要寫第一列時，先照 `docs/agents/workflow.md` 決定 branch 的名稱。

在 repo 的任何一個 worktree 或 submodule 裡都可以這樣找到主 checkout，並建好資料夾：

```bash
main=$(git worktree list --porcelain | sed -n '1{s/^worktree //;s#/\.git/.*##;p;}')
mkdir -p "$main/.problem-router/progress" "$main/.problem-router/owners" "$main/.problem-router/reviews/<組名>"
[ -e "$main/.problem-router/.gitignore" ] || echo '*' > "$main/.problem-router/.gitignore"
echo "$main"
```

## 用 pstack 的 `log.sh` 寫，先找出它裝在哪裡

`log.sh` 屬於 `pstack:show-me-your-work`，在 pstack 安裝路徑的 `skills/show-me-your-work/scripts/log.sh`。安裝路徑帶版本號，所以每個 session 查一次：

```bash
# Claude Code
claude plugin list --json | python3 -c 'import json,sys; print(next(p["installPath"] for p in json.load(sys.stdin) if p["id"].startswith("pstack@")))'
# Codex，有好幾個版本時它用最大的
ls -d "${CODEX_HOME:-$HOME/.codex}"/plugins/cache/*/pstack/*/ | sort -V | tail -1
```

找不到就是沒有裝，請使用者執行 `claude plugin install pstack@timsu92` 或 `codex plugin add pstack@timsu92`。

## 寫一列：六個參數，路徑都寫完整

```bash
bash <pstack>/skills/show-me-your-work/scripts/log.sh <主 checkout>/.problem-router/progress/<組名>.tsv '<phase>' '<decision>' '<why>' '<evidence>' '<result>'
```

- **兩個路徑都直接寫出來**：同一個指令的文字裡要看得到 `log.sh` 這個檔名與進度檔的完整路徑，所以路徑不放進變數，`log.sh` 也不包進別的腳本或函式。使用者可能有 hook 在讀這份檔案 (例如看用量還夠做幾個單位，決定什麼時候換帳號)，它靠指令的文字分辨這一次是不是寫入、寫的是哪一份
- **六個參數都要給，直接寫出值**：先查好 commit 再寫進去，不用 `$(...)`，因為 Claude Code 看不出它會執行什麼，每一列都會停下來問權限。時間由 `log.sh` 自己加，沒有證據可指時寫 `none`
- **證據是指標**：commit、檔案路徑或連結，不貼內容

## 單位的列：開工時列出，做完並驗證過才標 `done`

**單位**是做完、驗證過、能單獨 commit 的一小步，一張 ticket 通常有好幾個。

| 參數 | 寫什麼 |
|---|---|
| phase | 編號 `<ticket>.<第幾個>`，例如 `#73.2`。第一個字不能是 `=`、`+`、`-`、`@`，因為 `log.sh` 會在它前面加單引號，編號就對不上了 |
| decision | 這個單位做什麼 |
| why | 這個單位對到哪一條驗收條件，或為什麼需要這個單位 |
| evidence | `done` 時寫 commit |
| result | 第一個詞是狀態，後面接 `: ` 與說明 |

狀態只有三種：

- **`todo`**：還沒做，包括做完又被退回重做的
- **`done`**：做完、驗證過、commit 了，說明寫怎麼驗證的，例如 `done: 完整測試綠，用真的檔案匯出過一次`
- **`dropped`**：決定不做，說明寫理由

同一個編號有好幾列時，以最後一列為準。做到一半多出來的工作先補一列 `todo`，編號接著往下數。

## 其他的列：接手、步驟與裁決

phase 寫一個詞，例如 `premise`、`review`，不寫編號，所以這些列不算單位。下面五種一定要記，其他的事會改變後面怎麼做才記。

- **`start`**：每次接手寫一列，也就是壓縮之後，以及新的 session 開始做這一組時。decision 寫從哪個單位或哪一步接著做，evidence 寫 worktree 與現在的 commit，result 寫 `open`
- **`worktree`**：每開好一個 worktree 寫一列，decision 寫 `git worktree list` 印的完整路徑，evidence 寫 branch，result 寫 `open`。之後收拾時靠它認出哪些是這條流程開的
- **`step`**：[ticket-layer.md](ticket-layer.md) 的七步與 [spec-layer.md](spec-layer.md)〈收尾〉的五步，加上主 session 做整份 spec 的驗收時的四點，每做完或跳過一步先寫一列，才開始下一步，不把好幾步合成一列，因為單位都 `done` 之後，接手的人只能從這裡知道做到哪一步，漏記的那一步會重做。decision 寫哪一步，例如 `#73 第 5 步做完`、`收尾第 1 步做完`，result 寫接下來是哪一步，例如 `next: 第 6 步`。退回前面的步驟重做時也先記一列，例如 `收尾退回第 2 步：使用者要求修改`，做法見 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉
- **`waiting`**：請別的 session 做事、等到結果才能往下時，傳出去的當下就寫一列，等到了再寫一列同樣的 decision，以最後一列為準。decision 寫哪張 ticket 或〈收尾〉哪一步在等什麼，例如 `#73 等總機決定匯出的日期格式`、`收尾第 3 步等驗收結果`，why 寫傳過去的內容，之後才重傳得出來，result 先寫 `open: 等到之後接 <哪一步>`，等到了寫 `closed: <結果>`，總機要你寫成待決問題也算等到了。還沒 `closed` 的 ticket 跟暫停的一樣不在 frontier 裡。停下整組時記的 `<組名> 停著` 也是這一種，見 [owners.md](owners.md)。另開的既有問題 issue 也用這一種記，decision 寫 `既有問題 <issue>`，它不讓任何 ticket 離開 frontier，寫法見 [acceptance.md](acceptance.md)〈這次另開的既有問題 issue，PR 開好時連同建議問使用者〉
- **`ruling`**：裁決，也就是不問人、自己做的決定。decision 寫採用的做法，why 寫考慮過的其他做法與不選的理由，result 寫後續要注意的事

## 壓縮之後或換 session 接手：先讀進度檔，再動手

下面的「使用者這次說的就是繼續」不包括哪些話，見 [main-session.md](main-session.md)〈使用者叫停：都停好了才回報，他說繼續之前不派新的工作〉。

1. 照上面找到主 checkout。`owners/` 裡有這份 spec 的指示時，先照 [main-session.md](main-session.md)〈壓縮之後或換 session：先認出自己是總機還是 owner〉認出角色，是總機就改照那一節做。是 owner 就照 [owners.md](owners.md)〈壓縮之後或換 session 接手：owner 從進度檔接著做〉，讀那一組的指示，裡面有使用者同意過的事與總機的名字。再列出 `progress/`，挑出這一組的那一份，整份讀過。一個 session 依序帶好幾組時，在這份 spec 的進度檔裡挑，由上往下，第一個符合的就用：
   1. 有 `停著` 還沒 `closed` 的那一份，`<spec 編號>-acceptance.tsv` 也算。使用者這次說的就是繼續時，記 `closed` 再從頭挑一次
   2. 有 `改法` 列還沒 `closed` 的那一份
   3. 照分組順序第一組還有事可做的，還沒開工、沒有進度檔的也算。收尾或重做收尾還沒走到第 5 步的 (看最後一列 `step`)，以及 tracker 上 PR 已經 merge 而還沒收拾的都算。`既有問題` 列最後是 `open: 收尾第 5 步…` 或 `open: 要修…` 的也算，`closed: 要修` 而它寫的那份進度檔還沒走到第 5 步，或 PR 已經 merge 而還沒收拾的也算。只剩等使用者 merge 或回答的不算
   4. 整份 spec 的驗收還有事可做的，依下面的順序看 `<spec 編號>-acceptance.tsv`，只剩等使用者 merge 或回答的不算：
      - `<組名> 另開小變更` (見 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉) 還沒 `closed` 的，照它寫的進度檔接著做，PR 已經 merge 的收拾
      - 整份 spec 的驗收做到一半的接著做
      - 沒有 `worktree` 那一列，而每一組最新的一則驗收留言都是「驗收過」的，照 [spec-layer.md](spec-layer.md)〈整份 spec 的驗收：每一組都驗收過之後，使用者 merge 之前〉開始
   5. 都沒有：沒有能做的，等使用者 merge 或回答
2. 用下面的指令看每個單位最後的狀態：

   ```bash
   awk -F'\t' '$2 ~ /\.[0-9]+$/ && $6 ~ /^(todo|done|dropped)/ {last[$2]=$2 "\t" $6 "\t" $3} END {for (u in last) print last[u]}' <進度檔> | sort -V
   ```

3. 對照 worktree 的 `git status` 與 `git log`。有 commit 而沒有 `done` 的單位，驗證過就補一列 `done`，不重做。還沒 commit 的改動先辨認是誰的，看過內容再接著做：
   - `git status` 說 merge 做到一半：HEAD 不在任何 branch 上，或在另開的 integration branch 上，就是 [spec-layer.md](spec-layer.md)〈收尾〉第 1 步那一段指令的，解完從停下的下一行接著做。其他看最後一列 `step`，是〈收尾〉第 1 步或 ticket 的第 6 步
   - 那個 worktree 的 ticket 還有 `todo`：最前面那個 `todo` 的
   - 沒有 `todo`：最後一列 `step` 的下一步留下的，例如第 4 步的註解清理
4. 壓縮之前派出去的 subagent 與背景的 Codex 可能還在跑。先確認它們結束了沒有，還在跑就等，不要另派一個做同樣的事。Codex 的輸出檔是空的就是沒跑完，已經停掉的重跑一次
5. 寫一列 `start`，再當這一組的 owner，程式由派出去的實作者寫。還有沒 `closed` 的 `<組名> 停著` 時，使用者這次說的就是繼續就先記 `closed` (依序帶好幾組的在第 1 點已經記了)，不然整組都停著：是 `stopping` 的照 [pausing.md](pausing.md) 停完再回報，好幾組的 owner 照第 1 點的 owners.md 那一節，只有一組或自己帶組時等使用者說繼續。有還沒 `closed` 的 `改法` 列 (`等改法 <k>` 也算) 時，照 [changing-decisions.md](changing-decisions.md)〈壓縮之後，從進度檔的 `改法` 列接〉。整組沒停著時先看每一張 ticket 是哪一種：
   - **暫停的** (〈待決問題〉還有沒打勾的)：使用者回答之前不動它，只有停在收尾、最後一列 `step` 還不是 `next: 有回答之後…` 的，照 `problem-router:closing-a-ticket` 先做完等回答時能做、還沒做的，〈待決問題〉裡已經問過的不再問一次
   - **還在等的** (`waiting` 還沒有 `closed`，〈收尾〉的步驟也算)：也先不動它。壓縮過的先看那一列寫的報告在不在，在就請主 session 再傳一次結論，因為結果可能在壓縮前就送到了，不在才繼續等。新的 session 向主 session 重問一次 (不用再寫一列)，因為回覆可能送到已經關掉的 session
   - **其他已經開工的**：從最後一列 `step` 的 `next:` 接著做，一列都沒有就從第 1 步

   `既有問題` 列不算上面的「還在等的」。每一張看最後一列，照 [acceptance.md](acceptance.md)〈這次另開的既有問題 issue，PR 開好時連同建議問使用者〉接著做：問了還沒回答的不重問，告訴使用者還在等他的事時列進去

   接著做時：
   - **那一步在哪裡**：七步的照 [ticket-layer.md](ticket-layer.md)，好幾張 ticket 時每一張看它自己的最後一列。〈收尾〉的照 [spec-layer.md](spec-layer.md)
   - **那一步還有 `todo`**：從第一個 `todo` 做起，再做那一步剩下的，例如修完 findings 接 re-review 或 owner 的檢查。停在半路的實作者照 [ticket-layer.md](ticket-layer.md) 第 3 步先叫回來
   - **那一步是 review**：`reviews/<組名>/` 裡同一張 ticket (整個 PR 的是 `final`)、同一輪、已經寫完的報告才不重跑。第 `<k>` 輪的 findings 修完之後，要的是第 `<k>` 加一輪的報告，re-review 只剩 Minor 而修正只有幾行的那一輪除外，照 [ticket-layer.md](ticket-layer.md) 第 5 步第 4 小步做完

**完成判準**：每個單位都知道最後的狀態，`done` 的沒有重做，暫停的與還在 `waiting` 的 ticket 除了上面的例外都沒有動，`start` 那一列已經寫了。

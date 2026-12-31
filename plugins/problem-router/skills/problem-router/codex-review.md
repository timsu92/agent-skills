# Codex review：review 點的第二個 reviewer

Codex (OpenAI 的 CLI) 跟 subagent reviewer 同時看同一份改動，因為同一家模型的盲點會一起漏掉。它是選用的，不能用的時候略過那一次，review 照樣做完。

## 每張 ticket 與每個 PR 各跑一次，re-review 只在有它要確認的才跑

- **每張 ticket 的 review**，包括小變更：一定跑
- **每個 PR 的 final review**：照 [acceptance.md](acceptance.md)〈審整個 PR：該跑的同時派出去，一次修完〉要跑時才跑，參數跟 ticket 的差在哪裡也見那裡
- **修正之後的 re-review**：上一輪 findings 檔的「要修」有來源是 Codex 或 `使用者` 的才跑，因為別人提的它沒有東西要確認，而使用者新要求的行為還沒有人看過

上一次不能用不影響下一次，該跑的時候都照樣呼叫。

## 在要 review 的 worktree 裡背景執行，沒結束就繼續等

`<skill-dir>` 是 `problem-router:problem-router` 的 `SKILL.md` 所在的目錄：

```bash
cd <這次 review 看的 worktree> && python3 <skill-dir>/codex-review.py review --base <base> --spec <ticket 檔> [--spec <spec 檔>] > <reviews 資料夾>/<ticket>-codex-<k>.txt 2>&1
```

- **`--base`**：第 1 輪跟給 reviewer 的 `<base>` 一樣。re-review 換成修正前的 commit，也就是上一輪 findings 檔寫的 HEAD
- **`--spec`**：存成檔案的 ticket 與 spec，存了幾份就給幾個，因為 Codex 讀不到 tracker。寫完整路徑，因為指令在 worktree 裡跑，而這些檔案存在主 checkout
- **`--findings <上一輪的 findings 檔>`**：re-review 才加，Codex 逐條回報那份「要修」的修好了沒有
- **`2>&1`**：呼叫錯在哪裡、有沒有 sandbox 都寫在 stderr，少了它就看不到。沒有 sandbox 時結果照用，收尾時才告訴使用者
- **最久 50 分鐘**：登入檢查、等額度重置與逾時都由腳本處理。斷網時 Codex 不會自己結束，要等腳本在 30 分鐘時停掉它，所以等很久不代表卡住

回報欄位、`CLAUDE.md` 與 sandbox 也由腳本處理，不用另外加參數。

## 先看結束碼，再看第一行

| 結束碼 | 第一行 | 意思 | 做什麼 |
|---|---|---|---|
| 不是 0 | 不是 `ok`，也不是 `skipped …` | 呼叫錯了：參數不對，或讀不到 [findings.md](findings.md) 的回報欄位 | 照檔案裡的訊息改正，再跑一次 |
| 0 | `ok` | 後面是 Codex 的報告 | 跟 reviewer 的報告一起照 [findings.md](findings.md) 分類 |
| 0 | `skipped …` | 這一次不能用：沒裝、沒登入、額度用完、逾時或跑失敗 | 當作這一輪沒有 Codex，只看 reviewer 的報告。不停下來問，也不寫進進度檔、留言或給使用者的話 |

壓縮之後不知道結束碼時，看第一行就分得出是哪一列。檔案是空的不算在表裡，照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手：先讀進度檔，再動手〉第 4 點處理。

Codex 的等級對應到 findings 的等級：P0、P1 是 Critical，P2 是 Important，P3 是 Minor。Codex 在 sandbox 裡常常跑不了需要 Docker 或網路的測試，所以它說修好了多半只是讀過程式碼，實際跑過的證據看 reviewer 與 owner 自己跑的測試。

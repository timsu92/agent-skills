# `codex exec` 帶 `--output-schema` 比較兩種做法的實測

日期：2026-11-18。環境：Docker `ubuntu:24.04` 加裝 `ca-certificates` (第二次實測另外裝了 `git` 與 `python3`)，Codex CLI 0.169.0 (把 host 上的 release 目錄唯讀掛進去)，`auth.json` 唯讀掛載後複製進 container 裡的 `~/.codex`。接續 [2026-11-18 的 Codex review CLI 實測](2026-11-18-codex-review-cli.md)，驗證 `codex-review.py compare` 靠的參數。

## 結論

| 問題 | 結果 | 對設計的影響 |
|---|---|---|
| `compare-schema.json` 會不會被 `--output-schema` 拒絕 | 原樣被接受，不必調整限制 | schema 維持物件不允許多餘欄位、四個欄位全必填、`recommendation` 限三個值 |
| `-o` 檔案的內容 | 就是那個 JSON 物件，第一個位元組是 `{`，沒有程式碼框也沒有說明文字，能解析，剛好四個欄位 | 腳本直接把 `-o` 檔案當答案，只檢查它是不是 JSON 物件而且有四個欄位 |
| `codex exec` 帶位置參數 (positional prompt) 與 `--output-schema`、`-o` | 結束碼 0 | `compare` 用 `codex exec`，不用 `codex exec review`，請求只放說明檔的路徑 |
| container 裡用 `sandbox_mode="read-only"` 跑 | 結束碼仍是 0，stderr 有一行 `bwrap: No permissions to create a new namespace, likely because the kernel does not allow non-privileged user namespaces.`，答案是 `undecided`、`pros` 與 `cons` 都空，`reason` 說讀不到檔案 | 跟 `review` 一樣，stderr 的 `bwrap:` 行判成 `skipped error`，`compare` 因此改派 subagent，不會把空的 `undecided` 當答案 |
| container 裡用腳本的 `compare` (關掉 sandbox) | 第一行 `ok`，結束碼 0，stderr 是空的，答案是照 schema 形狀的完整比較，引用了說明檔，兩邊都有優缺點，`recommendation` 是 `reviewer`，理由指出 spec 只要總和 | 在 container 裡 `compare` 靠關掉 sandbox 才讀得到說明檔 |

## 做法

兩次實測是兩次分開的 container，各自建一個形狀相同的小 git repo，裡面有 `calc.py` (用 for 迴圈累加的 `total`) 與三節的說明檔 `desc.md`。`## spec` 寫 `total` 要回傳 items 的總和，`## 實作者的做法` 寫 for 迴圈，`## reviewer 的替代做法` 寫 `sum(items)`。

第一次是 `--output-schema` 與 `-o` 的形狀 (只確認 schema 與輸出，不看內容品質)：

```bash
codex exec "請比較兩種做法，..." --output-schema compare-schema.json -c 'project_doc_fallback_filenames=["CLAUDE.md"]' -c 'sandbox_mode="read-only"' -o answer.json </dev/null
```

第二次分兩段，A 是不經腳本直接跑 read-only，B 是跑腳本的 `compare`：

```bash
# A
codex exec "請比較兩種做法，描述檔在 /work/desc.md" --output-schema <compare-schema.json 的路徑> -c 'project_doc_fallback_filenames=["CLAUDE.md"]' -c 'sandbox_mode="read-only"' -o /tmp/a.json </dev/null >/dev/null 2>/tmp/a.err
# B
python3 <codex-review.py 的路徑> compare /work/desc.md
```

## 還沒驗證的

- host 上 sandbox 能正常起來時的 read-only 跑法。沒在 host 上跑，因為那會動到真的 `~/.codex`。container 裡的第一次實測 sandbox 起不來，讀不到說明檔，所以內容品質是在 B 的關掉 sandbox 時才看到的
- 撞到用量上限時 `codex exec` 真正的結束碼與輸出

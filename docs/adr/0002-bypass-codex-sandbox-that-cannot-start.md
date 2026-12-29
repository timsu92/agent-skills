# Codex 的 sandbox 起不來時不用 sandbox 跑

`codex-review.py` 在 container 裡本來就不用 Codex 的 sandbox，因為 sandbox 在裡面起不來，而 container 本身就是隔離。現在把同樣的處理延伸到 sandbox 起不來的 host，也就是 container 外的 `review` 與 `compare` 開跑前，先用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試一次。它以非 0 結束而且 stderr 有 `bwrap:` 開頭的行時，就改用 `--dangerously-bypass-approvals-and-sandbox` 跑 Codex，並在 stderr 說明原因與讓 sandbox 起得來的做法。LXC 也算 container，判斷依據是 `/run/systemd/container` 有內容。這個決定是使用者在 [#23 的 Q1](https://github.com/timsu92/agent-skills/issues/23#issuecomment-6991402108) 做的。

## Considered Options

- **維持唯讀，回 `skipped error` 並靜默略過 (spec 原本的選擇)**：不放寬任何限制，但沒設定過 sandbox 的機器上，每一次 Codex review 都白跑一次模型、回空的結果，整份 spec 安靜地少了第二意見
- **照舊略過，但回報 Codex 被略過了幾次**：不打斷使用者，使用者事後知道少了什麼，但 review 本身還是沒做
- **當成 `unavailable`，停下整個 session 問使用者**：使用者一定知道，但這種機器上每個 session 都會被打斷，而且使用者能做的只有去設定 sandbox 或放棄 Codex
- **不用 sandbox 跑**：選這個。使用者的理由是這種情況會出現在沒有給 bwrap 設定 AppArmor profile 的機器上，而公開發行的 skill 一定會遇到這些機器，他寧可 Codex 在沒有 sandbox 的情況下跑，也不要整份 spec 安靜地少了第二意見

判斷 sandbox 起不來的時機，選的是開跑前先試，而不是跑失敗再重試。失敗的 review 要花一次完整的模型執行，而 `codex sandbox ... -- true` 約 18 到 35 毫秒，不跑模型也不需要登入 (這是 2026-11-19 在 Docker 裡做 spike 量到的，`codex sandbox` 的行為現在由 [`real_codex.py`](../../tests/problem-router/problem-router/real_codex.py) 重測，見 manual 的[〈維護注意〉](../manual/problem-router/problem-router.md#維護注意))。

## Consequences

- host 上的 Codex 可能在沒有讀寫限制的情況下跑，只要那台機器的 sandbox 起不來
- 這推翻 [spec 23](../specs/23-codex-review-and-ticket-pause.md) 的第 11、12 則 user story，以及同樣寫著 host 上永遠不加 bypass 的實作決定 (約第 109 行) 與測試決定 (約第 201 行)，它們的原文凍結不改
- 腳本依賴 `codex sandbox` 的輸出 (非 0 結束碼加 `bwrap:` 行) 與 `/run/systemd/container`，兩者一變就要照 spike 重測
- sandbox 起得來的機器不受影響，仍然是唯讀
- spike 沒有驗證 Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 上 `bwrap:` 那一行的輸出，只在一般的 Docker container 裡看過

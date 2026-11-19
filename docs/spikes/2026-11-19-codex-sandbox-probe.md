# 在跑 review 之前測出 Codex 的 sandbox 起不起得來

日期：2026-11-19。環境：Docker `ubuntu:24.04`，Codex CLI 0.169.0 (把 host 上的 release 目錄唯讀掛進去)，沒有登入，也不需要登入。接續 [2026-11-18 的 Codex review CLI 實測](2026-11-18-codex-review-cli.md) 與 [2026-11-18 的 `compare` 實測](2026-11-18-codex-compare-cli.md)，那兩次看到 sandbox 起不來時 `codex exec` 仍以結束碼 0 結束、白跑一次並只在 stderr 留一行 `bwrap:`。

## 結論

| 問題 | 結果 | 對設計的影響 |
|---|---|---|
| 有沒有不必跑模型就能試 sandbox 的指令 | 有，`codex sandbox [-c ...] -- <指令>` 在 Codex 的 Linux sandbox 裡跑一個指令 | wrapper 在 review 或比較之前先跑 `codex sandbox -c 'sandbox_mode="read-only"' -- true` |
| sandbox 起不來時 (一般的 Docker container) | stderr 印 `bwrap: No permissions to create a new namespace, ...`，結束碼 1，約 18 ms | 看到 `bwrap:` 開頭的行就知道這台機器上 sandbox 起不來 |
| sandbox 起得來時 (`docker run --privileged`) | `true` 結束碼 0，約 35 ms | 不用改 bypass |
| 起得來時 read-only 有沒有生效 | `sh -c "echo hi > /w/x"` 回 `Read-only file system`，結束碼 2 | 試的是之後 review 用的同一種 sandbox |
| 需不需要登入 | 不需要，沒有 `auth.json` 也能跑 | 試 sandbox 不花用量 |

## 做法

```bash
docker run --rm [--privileged] -v <release 目錄>:/codex:ro ubuntu:24.04 bash -c '
  export PATH=/codex/bin:$PATH; mkdir -p /w && cd /w
  codex sandbox -c "sandbox_mode=\"read-only\"" -- true; echo "exit=$?"
  codex sandbox -c "sandbox_mode=\"read-only\"" -- sh -c "echo hi > /w/x"; echo "exit=$?"'
```

不加 `--privileged` 是 sandbox 起不來的情況，加了是起得來的情況。

## 還沒驗證的

- Proxmox LXC 與沒有 bwrap AppArmor profile 的 Ubuntu 24.04 host 上，`codex sandbox` 是不是印同一行 `bwrap:`。兩者失敗的原因都是建不了 user namespace，所以推測相同
- `codex sandbox` 起得來而真正的 review 卻起不來的情況，目前沒有看過

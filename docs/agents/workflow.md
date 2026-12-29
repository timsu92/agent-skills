# Workflow

**初始化或升級 docs/agents/ 時的 problem-router 版本**：0.5.0

這份檔案只記錄 repo 專屬的事實,流程本身留在 `problem-router:problem-router`。

## 測試指令

- **完整測試套件**：`python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`。少了 `--base` 就不會檢查改了 plugin 有沒有調版本，CI 會擋下來
- **條件式**：要真的 `bwrap` 的測試 (`test_external_model_gemini_real_sandbox.py`) 在 `bwrap` 起不來或沒有 `/usr/bin/python3` 的機器上會略過，設了 `REQUIRE_BWRAP=1` 時改成失敗，在哪裡跑見 manual 的 `docs/manual/problem-router/problem-router.md`〈維護注意〉。以 root 跑時另有幾條靠檔案權限擋讀寫的測試會略過，所以也要用一般使用者跑一次。`tests/tools/tmux/` 在沒有 `tmux` 的機器上整個略過。`tests/problem-router/problem-router/real_codex.py` 對真的 Codex 檢查，不在 `unittest discover` 裡，要手動跑
- **不算數的子專案**：無

## 測試檔的位置

- **對應規則**：`plugins/<plugin>/skills/<skill>/` 的測試放 `tests/<plugin>/<skill>/`，`scripts/` 的測試放 `tests/scripts/`
- **共用的檔案**：測試共用的檔案 (例如假的 `codex`) 放在用到它的測試的最近共同上層。只有一支測試用就放在它旁邊，隔壁資料夾的測試也要用就往上移，只剩某個子資料夾的測試用就往下移
- **`__init__.py`**：每個放測試的資料夾都要有一個空的 `__init__.py`，因為 `unittest discover` 會跳過沒有它的資料夾，而且測試套件照樣全綠，只是測試變少了

## 分支

- **長期主線**：以 `git symbolic-ref refs/remotes/origin/HEAD` 指向的分支為準,不寫死分支名
- **integration branch**：一組 ticket 一條，`spec/<spec issue 編號>-<組的 slug>`，從長期主線分出來。一份 spec 有好幾組時靠 slug 分，例如 `spec/75-main-flow`
- **ticket branch**：`ticket/<issue 編號>-<slug>`，從所屬那一組的 integration branch 分出來，一組只有一張 ticket 時從長期主線
- **worktree**：放在主 checkout 旁邊的 `agent-skills-worktrees/`，資料夾名稱是 branch 最後一個 `/` 之後的部分

## 展示輸出前要遮蔽

- GitHub token (`gho_`、`ghp_` 開頭的字串,以及 `~/.config/gh/hosts.yml` 的內容)
- plugin 與 marketplace 的憑證,包含 API key、registry token 與 `.env` 的內容
- 家目錄絕對路徑

另外要遵守一條不同性質的規則：發布出去的 skill、plugin 等檔案不可以把絕對路徑 commit 進去,要改成「某個 skill 下的哪個檔案」這種相對寫法,而指令輸出給使用者看時可以保留絕對路徑

## 檔名慣例

| 文件 | 路徑 | 帶日期 | 帶序號 |
| ---- | ---- | ------ | ------ |
| ADR | `docs/adr/NNNN-slug.md` | 否 | 是 |
| manual | `docs/manual/` 下依 `docs/agents/manual.md` 的結構,內文檔名不帶日期或序號 | 否 | 否 |

## commit 與 PR

- **commit 訊息**：Conventional Commits (例如 `feat: ...`),不帶 issue 編號,也不加 attribution 行
- **PR 本文**：寫 `Closes #<n>`,讓 GitHub 在合併時自動關閉 issue,`code-review` 的 Spec 軸也靠這一行回溯到原 issue

## 既有文件政策

- **凍結、不再新增**：`docs/specs/`、`docs/superpowers/plans/`、`docs/spikes/`，是 problem-router 0.5.0 以前留下的
- **ADR**：內文凍結，被取代時寫新的、刪掉舊的
- **不凍結**：manual、README 隨現況更新

## 改 plugin、marketplace 或第三方項目之前

改某支 skill 之前，先讀它的 manual 頁 `docs/manual/<plugin>/<skill>.md` 的〈維護注意〉，那裡記著改它時要一起改的地方與上游變了要看什麼。

另外先讀 README 的「開發」一節，那裡記著這些規則：每項資訊只記在一個檔案、Codex 共用 Claude Code 格式的檔案、第三方項目寫 `ref` 或 `sha` 其中一個、新增第三方項目用 `--track`、改了 plugin 要調版本。`validate.py` 會擋下違反的情況，但先讀可以少繞一圈

## 排查 CI

- **跟改動無關的紅燈**：CI 裝最新版的 Claude Code 和 Codex，不釘版本，所以先比對 log 印出的版本跟上次綠燈時差在哪
- **每週檢查**：`check-third-party` 只在 `main` 上執行，本機用 `python3 scripts/check_third_party.py --dry-run` 試跑，不會開 PR

## 唯讀目錄

目前沒有。之後如果放入從其他來源複製的 skill (vendored) 或規範原文,再補在這裡

## 整份 spec 只跑一次的測試

- **指令**：`bash scripts/docker_test.sh`
- **內容**：在乾淨環境裡從 apt 裝套件開始,到安裝 Claude Code、加入 marketplace、安裝 plugins,把整條路徑完整跑過一次。加上 `--codex` 則改成裝進 Codex，確認 Codex 讀得到 Claude Code 格式的 marketplace 和 manifest (CI 也會跑)。這兩者都不問模型，所以確認 skill 真的被載入、行為正確時，還是要在 Docker 裡掛上 Codex 憑證、問它的 skill 清單，做法見 `docs/spikes/`
- **ticket 也要先跑的情況**：新增、刪除或改名 skill 時，因為 `scripts/install_test.sh` 寫死了每個 plugin 應該裝出哪些 skill，要一起改那份清單。改動 marketplace manifest 這類重要檔案時也建議跑一次

## Codex CLI 改版時的重測

`problem-router` 的 `codex-review.py` 與 `external-model.py` 的測試用假的 `codex` 跑，所以 Codex CLI 改了參數或行為時測試不會紅，要另外跑 `python3 tests/problem-router/problem-router/real_codex.py`，它對真的 Codex 逐項檢查。什麼時候跑、怎麼看結果，以及腳本靠的是哪幾項行為，見 manual 的 `docs/manual/problem-router/problem-router.md`〈維護注意〉。那些行為最早是在下面四份 spike 裡量到的，不用再照著重做：

- **`docs/spikes/2026-11-18-codex-review-cli.md`**：`codex exec review` 的 `--base`、`--commit`，用 `-c developer_instructions=...` 傳指示，`project_doc_fallback_filenames` 讓 Codex 讀 `CLAUDE.md`，以及撞到用量上限時的訊息與 `codex app-server` 的 `account/rateLimits/read`
- **`docs/spikes/2026-11-18-inside-codex-env.md`**：判斷跑在 Codex 裡的環境變數 (`CODEX_THREAD_ID`、`CODEX_SESSION_ID`)，以及 `codex login status` 的結束碼
- **`docs/spikes/2026-11-18-codex-compare-cli.md`**：`compare` 用的 `codex exec` 帶位置參數、`--output-schema` 與 `-o`，以及 container 裡要關掉 sandbox 才讀得到說明檔
- **`docs/spikes/2026-11-19-codex-sandbox-probe.md`**：開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox 起不起得來，以及 `codex exec` 的 stdout、stderr 與 `-o` 各寫什麼。只在 Docker 裡測過

## 會搶固定名稱外部資源的測試

目前沒有,所以好幾組 ticket 或好幾份 spec 可以平行進行。`docker_test.sh` 之後如果用了固定的 container 名稱或 port,要回來補在這裡並改成排隊執行

## 每個 owner 最多同時做 3 張 ticket，要確認 agent 行為的一張算兩張

從派實作者算到 merge，暫停的不算。要確認 agent 行為的，包括請 agent 照文字演練，一張算兩張，因為測試的 agent 是在實作者與 reviewer 之外多出來的用量

## skill 可用性

`problem-router:problem-router` 點名的 skill 在這台機器上都裝得到,所以不需要替代方案

## `.problem-router/` 是工作紀錄，還有沒做完的工作時不要刪

`problem-router:problem-router` 把每一組 ticket 做到哪裡、review 與驗收的報告、談需求時的筆記與 prototype 放在主 checkout 的 `.problem-router/`，不進版控。session 壓縮或換人接手時靠它接著做，刪掉就接不回來，而 `git clean -x` 也會刪到它。裡面有哪些東西見那支 skill 的 `progress-file.md`。

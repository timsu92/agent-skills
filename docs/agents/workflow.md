# Workflow

**初始化或升級 docs/agents/ 時的 problem-router 版本**：0.4.5

這份檔案只記錄 repo 專屬的事實,流程本身留在 `problem-router:problem-router`。

## 測試指令

- **完整測試套件**：`python3 -m unittest discover -s tests && python3 scripts/validate.py --base origin/HEAD`。少了 `--base` 就不會檢查改了 plugin 有沒有調版本，CI 會擋下來
- **條件式**：要真的 `bwrap` 的測試 (`test_external_model_gemini.py` 裡名稱是 `RealSandbox` 開頭的) 在 `bwrap` 起不來或沒有 `/usr/bin/python3` 的機器上會略過，設了 `REQUIRE_BWRAP=1` 時改成失敗，在哪裡跑見 manual 的 `docs/manual/problem-router/problem-router.md`〈維護注意〉。以 root 跑時另有幾條靠檔案權限擋讀寫的測試會略過，所以也要用一般使用者跑一次。`tests/tools/tmux/` 在沒有 `tmux` 的機器上整個略過。`tests/problem-router/problem-router/real_codex.py` 對真的 Codex 檢查，不在 `unittest discover` 裡，要手動跑
- **不算數的子專案**：無

## 測試檔的位置

- **對應規則**：`plugins/<plugin>/skills/<skill>/` 的測試放 `tests/<plugin>/<skill>/`，`scripts/` 的測試放 `tests/scripts/`
- **共用的檔案**：測試共用的檔案 (例如假的 `codex`) 放在用到它的測試的最近共同上層。只有一支測試用就放在它旁邊，隔壁資料夾的測試也要用就往上移，只剩某個子資料夾的測試用就往下移
- **`__init__.py`**：每個放測試的資料夾都要有一個空的 `__init__.py`，因為 `unittest discover` 會跳過沒有它的資料夾，而且測試套件照樣全綠，只是測試變少了

## 分支

- **長期主線**：以 `git symbolic-ref refs/remotes/origin/HEAD` 指向的分支為準,不寫死分支名
- **spec 的 integration branch**：`spec/<issue編號>-<slug>`,從長期主線分出來
- **ticket 分支**：`ticket/<issue編號>-<slug>`,從所屬 spec 的 integration branch 分出來

## 展示輸出前要遮蔽

- GitHub token (`gho_`、`ghp_` 開頭的字串,以及 `~/.config/gh/hosts.yml` 的內容)
- plugin 與 marketplace 的憑證,包含 API key、registry token 與 `.env` 的內容
- 家目錄絕對路徑

另外要遵守一條不同性質的規則：發布出去的 skill、plugin 等檔案不可以把絕對路徑 commit 進去,要改成「某個 skill 下的哪個檔案」這種相對寫法,而指令輸出給使用者看時可以保留絕對路徑

## 檔名慣例

spec 由 `to-spec` 寫入,`problem-router:problem-router` 會要它照這份檔案的路徑,所以用自訂路徑。plan 則沿用 superpowers 的預設路徑,不另外覆寫,因為 `superpowers:writing-plans` 原文寫死 `docs/superpowers/plans/`,而 `problem-router:problem-router` 沒有覆寫位置。plan 檔名不帶 issue 編號,與 issue 的對應靠 plan header 的 `**Ticket:**`

| 文件 | 路徑 | 帶日期 | 帶序號 |
| ---- | ---- | ------ | ------ |
| ADR | `docs/adr/NNNN-slug.md` | 否 | 是 |
| spec | `docs/specs/<issue編號>-slug.md` | 否 | 以 issue 編號代替 |
| plan | `docs/superpowers/plans/YYYY-MM-DD-<feature-name>.md` | 是 | 否 |
| spike | `docs/spikes/YYYY-MM-DD-slug.md` | 是 | 否 |
| manual | `docs/manual/` 下依 `docs/agents/manual.md` 的結構,內文檔名不帶日期或序號 | 否 | 否 |

## commit 與 PR

- **commit 訊息**：Conventional Commits (例如 `feat: ...`),不帶 issue 編號,也不加 attribution 行
- **PR 本文**：寫 `Closes #<n>`,讓 GitHub 在合併時自動關閉 issue,`code-review` 的 Spec 軸也靠這一行回溯到原 issue

## 既有文件政策

spec、plan、spike 合併進主線後就凍結，不再改寫，有變動就開新文件，例如 `docs/spikes/` 裡 2026-11-17 的兩份都是接續 2026-11-16 那份的新實測。manual、README 不凍結，隨現況更新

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
- **跑的時機**：放在 spec 層的 `superpowers:finishing-a-development-branch`,平常 ticket 層不跑,而新增、刪除或改名 skill 時 ticket 層要跑,因為 `scripts/install_test.sh` 寫死了每個 plugin 應該裝出哪些 skill,要一起改那份清單。改動 marketplace manifest 這類重要檔案時也建議跑一次

## Codex CLI 改版時的重測

`problem-router` 的 `codex-review.py` 與 `external-model.py` 的測試用假的 `codex` 跑，所以 Codex CLI 改了參數或行為時測試不會紅，要另外跑 `python3 tests/problem-router/problem-router/real_codex.py`，它對真的 Codex 逐項檢查。什麼時候跑、怎麼看結果，以及腳本靠的是哪幾項行為，見 manual 的 `docs/manual/problem-router/problem-router.md`〈維護注意〉。那些行為最早是在下面四份 spike 裡量到的，不用再照著重做：

- **`docs/spikes/2026-11-18-codex-review-cli.md`**：`codex exec review` 的 `--base`、`--commit`，用 `-c developer_instructions=...` 傳指示，`project_doc_fallback_filenames` 讓 Codex 讀 `CLAUDE.md`，以及撞到用量上限時的訊息與 `codex app-server` 的 `account/rateLimits/read`
- **`docs/spikes/2026-11-18-inside-codex-env.md`**：判斷跑在 Codex 裡的環境變數 (`CODEX_THREAD_ID`、`CODEX_SESSION_ID`)，以及 `codex login status` 的結束碼
- **`docs/spikes/2026-11-18-codex-compare-cli.md`**：`compare` 用的 `codex exec` 帶位置參數、`--output-schema` 與 `-o`，以及 container 裡要關掉 sandbox 才讀得到說明檔
- **`docs/spikes/2026-11-19-codex-sandbox-probe.md`**：開跑前用 `codex sandbox -c 'sandbox_mode="read-only"' -- true` 試 sandbox 起不起得來，以及 `codex exec` 的 stdout、stderr 與 `-o` 各寫什麼。只在 Docker 裡測過

## 會搶固定名稱外部資源的測試

目前沒有,所以兩份 spec 可以平行進行。`docker_test.sh` 之後如果用了固定的 container 名稱或 port,要回來補在這裡並改成排隊執行

## skill 可用性

`problem-router:problem-router` 點名的 skill 在這台機器上都裝得到,所以不需要替代方案

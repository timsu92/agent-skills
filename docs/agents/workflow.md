# Workflow

這份檔案只記錄 repo 專屬的事實,流程本身留在 `problem-router`。

## 測試指令

- **完整測試套件**：`python3 -m unittest discover -s tests && python3 scripts/validate.py`
- **條件式**：無
- **不算數的子專案**：無
- **備註**：`tests/` 與 `scripts/validate.py` 之後才會建立,在它們出現之前這個指令會失敗,所以那段期間不把它當作通過的證據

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

spec 由 `to-spec` 寫入,`problem-router` 會要它照這份檔案的路徑,所以用自訂路徑。plan 則沿用 superpowers 的預設路徑,不另外覆寫,因為 `superpowers:writing-plans` 原文寫死 `docs/superpowers/plans/`,而 `problem-router` 沒有覆寫位置。plan 檔名不帶 issue 編號,與 issue 的對應靠 plan header 的 `**Ticket:**`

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

目前沒有舊文件。之後凍結的 spec、plan、spike 不再改寫,有變動就開新文件

## 唯讀目錄

目前沒有。之後如果放入從其他來源複製的 skill (vendored) 或規範原文,再補在這裡

## 整份 spec 只跑一次的測試

- **指令**：`bash scripts/docker_test.sh`
- **內容**：在乾淨環境裡從 apt 裝套件開始,到安裝 Claude Code、加入 marketplace、安裝 plugins,把整條路徑完整跑過一次
- **跑的時機**：放在 spec 層的 `superpowers:finishing-a-development-branch`,ticket 層不跑,而改動 marketplace manifest 這類重要檔案時也建議跑一次

## 會搶固定名稱外部資源的測試

目前沒有,所以兩份 spec 可以平行進行。`docker_test.sh` 之後如果用了固定的 container 名稱或 port,要回來補在這裡並改成排隊執行

## skill 可用性

`problem-router` 點名的 skill 在這台機器上都裝得到,所以不需要替代方案

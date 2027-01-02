# pstack

第三方 plugin，來源是 [cursor/plugins 的 pstack](https://github.com/cursor/plugins/tree/main/pstack) (MIT，作者 Lauren Tan)，是一組研究、設計、實作與驗證用的工作流程 skill。這個 repo 不複製它的內容，只在 `.claude-plugin/marketplace.json` 指向它的某個 commit，內容以上游為準，所以這一頁兼當它每一支 skill 的 skill 頁。

## 什麼時候用

安裝 `problem-router` 就會一起裝上，流程走到哪一步用哪一支由 `problem-router` 的 skill 決定，兩邊的對照見[升級矩陣](../dependencies.md#升級矩陣)。除了 `setup-pstack`，它的 skill 都鎖成只有人能叫用，所以不會自己觸發，也不會跟別的 plugin 裡同名的 skill (例如 `mattpocock-skills:tdd`) 互搶。想單獨用某一支時打 `/pstack:<名稱>`。

## 會動到什麼

- 每支 skill 的行為寫在上游，這個 repo 不記
- `setup-pstack` 把每個角色用哪個模型寫進 `~/.claude/rules/pstack-models.md`，每次都覆寫整個檔案，所以別的設定不要放在那裡

## 需要什麼

這個 repo 沒有額外需求。Codex 不會自動帶上它，要指名安裝，指令見 [README 的 Codex](../../../README.md#Codex)。

## 維護注意

- **釘在哪裡**：看 `.claude-plugin/marketplace.json` 裡 pstack 的 `source.sha` 與 `source.path`。上游的 `harness/pstack/claude-code` 是替 Claude Code 產生的那一份，不要改成 `pstack/`，因為那是 Cursor 版，skill 裡少了「先讀 Claude Code 對照檔」那一行
- **升級 PR 的對照表只算點名**：每週檢查怎麼開 PR 見[發佈與驗證](../index.md#發佈與驗證)。〈用到它的 skill〉只列我們寫成 `pstack:<名稱>` 的，而 `log.sh`、Claude Code 對照檔與 `skills/poteto-mode/playbooks/prototype.md` 是用路徑找的，所以要在 PR 的〈變更的檔案〉裡另外找這三個，前兩個要看什麼見下面兩條，第三個見 [`problem-router` 的維護注意](../problem-router/problem-router.md#維護注意)
- **進度檔靠 `skills/show-me-your-work/scripts/log.sh`**：env_setup 的 smart compact 讀它寫出的六欄，也從指令的文字裡認 `log.sh` 這個檔名，所以欄位、檔名或位置改了，兩個 repo 要一起改。它會在 `=`、`+`、`-`、`@` 開頭的格子前面加單引號，所以單位的編號不能用這些字開頭。安裝的內容跟釘選的 commit 一樣時，`scripts/check_pstack.py` 會用它寫一列編號 `#1.1` 的紀錄，確認六欄都原樣留著，但每週檢查的環境有可以寫入這個 repo 的 token，所以它開升級 PR 時只比對檔案，不執行 `log.sh`。合併前要在本機跑 PR 裡寫的那行指令，才知道六欄有沒有變
- **Claude Code 對照檔是 `docs/harness/claude-code.md`**：它把 skill 裡 Cursor 的工具、subagent 與模型名稱對到 Claude Code，改了就會影響每一支 skill 怎麼被照著做，所以升級時要看它的差異。`scripts/check_pstack.py` 只檢查檔案還在原位，看不出內容對不對
- **鎖住的 skill 不能用 Skill 工具叫**：frontmatter 有 `disable-model-invocation: true` 的都會被拒絕，所以我們的 skill 要 agent 找出安裝路徑，直接讀 `skills/<名稱>/SKILL.md`。上游換了資料夾的排法時這條路會斷，點名到的每一支由 `scripts/check_pstack.py` 檢查還在不在
- **版本號沒變就送不到**：Claude Code 比對上游 `.claude-plugin/plugin.json` 的 `version` 決定要不要更新，所以上游改了內容卻沒調版本號時，合併升級 PR 之後只有第一次安裝的機器會拿到新內容。PR 會警告這種情況，等上游調了版本號再合併，各台機器才會一致
- **只更新 `problem-router` 不會換掉已經裝好的 pstack**：合併升級 PR 之後，沒開 `timsu92` 自動更新的機器要依序執行 `claude plugin marketplace update timsu92` 與 `claude plugin update pstack@timsu92`，少了前一個指令時 Claude Code 讀的是本機的舊清單，會說已經是最新版。第三方 marketplace 的自動更新預設是關的，而沒更新到的機器會留在舊版，所以我們的 skill 點名新版才有的 skill 時，那些機器會找不到它。開了自動更新的機器不用做事，Claude Code 會在 session 送出第一則訊息後的十分鐘內自己更新
- **Codex 不會自己更新**：跟 [anatomy](../anatomy/index.md#維護注意) 一樣，marketplace 換了釘選之後要重新執行 `codex plugin add pstack@timsu92`

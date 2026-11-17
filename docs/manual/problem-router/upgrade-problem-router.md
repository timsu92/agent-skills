# upgrade-problem-router

## 觸發條件

一個已經用 [`setup-problem-router`](setup-problem-router.md) 設定過的 repo，在 problem-router 更新之後要跟上新版時。它設了 `disable-model-invocation`，在 Claude Code 裡要由人打 `/problem-router:upgrade-problem-router`。[`problem-router`](problem-router.md) 發現 repo 記的版本比現在舊，或沒有版本記錄時，會提醒人來跑它。

## 做什麼

它比對兩個版本，再逐項偵測要改什麼，repo 記的版本比 plugin 新時會請使用者先更新 plugin，不會把版本記錄改低：

1. **查版本**：現在的版本讀 plugin 自己的 `.claude-plugin/plugin.json`，repo 的版本讀 `docs/agents/workflow.md` 裡 `**problem-router 版本**` 那一行。沒有這一行代表是有版本記錄之前設定的，所有遷移項目都要偵測
2. **偵測**：對兩個版本之間的每個遷移項目，照它寫的方式檢查，結果列成表，需要使用者決定的在這裡問。偵測時可以讀 manual 本身，但要改的只有 `docs/agents/`、`CLAUDE.md`、`AGENTS.md`，spec、plan、spike、ADR 是凍結的文件，不改
3. **修改**：使用者同意後改掉命中的項目，再把版本記錄更新成現在的版本
4. **回報**：列出改了哪些檔案、哪些項目沒命中而跳過

每個遷移項目都寫成「怎麼偵測」加上「要改什麼」。版本記錄決定要看哪幾項，偵測決定那一項要不要改，因為 repo 可能被人手改過，版本記錄只代表上次設定或升級時的狀態。

## 依賴

- **plugin 的 `.claude-plugin/plugin.json`**：用來知道現在的版本
- **`docs/agents/workflow.md` 的版本記錄**：格式由 [`setup-problem-router`](setup-problem-router.md) 的第 4 步定義

## 升級注意

problem-router 的變更需要已經設定過的 repo 配合時，例如 `docs/agents/` 裡的指令要換寫法，就在這支 skill 的遷移項目最後加一項，同時改 `setup-problem-router`，讓新設定的 repo 直接是新的樣子。plugin 這邊改了什麼寫在 `CHANGELOG.md`，遷移項目只寫 repo 那邊要做什麼，兩邊不重複。

## 與其他 skill、plugin 的關係

- 跟 [`setup-problem-router`](setup-problem-router.md) 互補：setup 從零設定到當時的版本，這支把舊的 repo 帶到現在的版本
- 遷移項目會提到 [`linting-a-manual`](linting-a-manual.md) 的 `check-links.py` 與單頁規則，因為這些是 repo 的 `docs/agents/manual.md` 最常寫到的東西

# upgrade-problem-router

## 觸發條件

一個已經用 [`setup-problem-router`](setup-problem-router.md) 設定過的 repo，在 problem-router 更新之後要跟上新版時。它設了 `disable-model-invocation`，在 Claude Code 裡要由人打 `/problem-router:upgrade-problem-router`。[`problem-router`](problem-router.md) 發現 repo 記的版本比現在舊，或沒有版本記錄時，會提醒人來跑它。

## 做什麼

它比對兩個版本，再逐項偵測要改什麼，repo 記的版本比 plugin 新時會請使用者先更新 plugin，不會把版本記錄改低：

1. **查版本**：現在的版本讀 plugin 自己的 `.claude-plugin/plugin.json`，repo 的版本讀 `docs/agents/workflow.md` 標題下方的版本記錄。沒有版本記錄代表是有版本記錄之前設定的，所有遷移項目都要偵測
2. **偵測**：對兩個版本之間的每個遷移項目，照它寫的方式檢查，命中的與拿不準的列成表給使用者看，連同要在 tracker 上做的寫入，再請使用者確認整張表，需要使用者決定的一起問。確定沒命中的不列，因為使用者要確認的是會改什麼，也因此只改版本記錄時不列表。拿不準的照使用者的決定改或不改。問題本身寫出會改什麼，因為確認的對話框會蓋住前面的表，只寫「上表」時看不出在同意什麼。沒列在表上的改動不做，因為使用者同意的就是那張表。偵測時可以讀 repo 裡的任何檔案，包括 manual 本身，但要改的只有 `docs/agents/`、`CLAUDE.md`、`AGENTS.md` 與 tracker 上的標籤，spec、plan、spike、ADR 是凍結的文件，不改
3. **修改**：使用者確認整張表之後改掉命中的項目，格式照 repo 自己的規則，例如要求表格經過格式化工具的 repo，照範本貼上的段落也跑一次，再把版本記錄更新成現在的版本
4. **回報**：列出改了哪些檔案與標籤，沒命中而跳過的項目與 tracker repo 一句帶過

每個遷移項目都寫成「怎麼偵測」加上「要改什麼」。版本記錄決定要看哪幾項，偵測決定那一項要不要改，因為 repo 可能被人手改過，版本記錄只代表上次設定或升級時的狀態。

遷移項目的完整清單在這支 skill 的 `migrations.md`。其中一項處理〈待決問題的操作〉，在 `docs/agents/issue-tracker.md` 沒有 `## 待決問題的操作` 這一節時命中，改法是照 [`setup-problem-router`](setup-problem-router.md) 的第 2 步，依 `issue-tracker.md` 第一行的 tracker 種類附上 `pending-questions.md` 的那一版。偵測只看標題在不在，所以手寫的或先前補的都不算命中，也就不會被重寫。另外兩項只補指令上的 repo：0.4.1 替 GitHub 版的指令補上 `-R`，0.4.2 替 GitLab 版的指令補上 `-R`、`--hostname` 與 `--placeholder`，這一節其他的文字都不動。0.4.3 則不同，它把本地 markdown 的整份 `issue-tracker.md` 換成 problem-router 的本地版，所以這一節沒被改過才換新版，改過的、以及使用者自己加的其他小節，都先列在表上問要不要保留。0.4.4 有兩項。一項改 `issue-tracker.md` 以外的地方，也就是 `## Agent skills` 區塊與 `docs/agents/` 的其他檔案裡還照 mattpocock 本地版描述 tracker 的句子，改法同 setup 的第 2 步。另一項只換 `issue-tracker.md` 第一段的覆寫句，讓它也涵蓋 skill 到 `.scratch/` 找 spec 的情況，同一段的其他文字不動。`issue-tracker.md` 本身不存在時，先請人跑 `/mattpocock-skills:setup-matt-pocock-skills` 補齊 stock 三份。

最費判斷的是 `docs/agents/manual.md` 那一項，也就是把跟 [`linting-a-manual`](linting-a-manual.md) 單頁規則重複的通用寫法拿掉。它逐句比對，而不是用關鍵字搜尋，因為換了說法的重複搜不到，而比通用規則更嚴、更具體或刻意放寬的 repo 規則，用搜尋看起來跟重複沒有兩樣。只有說得一樣的句子才刪，其他的都是 repo 的規則或值，留著。

tracker 分在好幾個 repo 時 (例如每份作業各自一個 repo)，種類標籤逐一偵測。tracker 是哪些 repo 以 `issue-tracker.md` 為準，不從 git remote 推，因為 submodule 沒初始化或有好幾個 remote 時推出來的是別的 repo。連 triage 標籤都沒有的 repo 當成沒採用這套流程，跳過它，並在升級完的回報裡註明。

## 依賴

- **plugin 的 `.claude-plugin/plugin.json`**：用來知道現在的版本
- **`docs/agents/workflow.md` 的版本記錄**：格式寫在這支 skill 的 `version-record.md`，[`setup-problem-router`](setup-problem-router.md) 也照它寫入

## 升級注意

problem-router 的變更需要已經設定過的 repo 配合時怎麼維護遷移項目，見 [README 的開發](../../../README.md#開發)。

0.4.4 的遷移項目以 `mattpocock-skills:code-review` 會到 `.scratch/` 找 spec 為理由，改寫本地 tracker 的覆寫句。`code-review` 找 spec 的地方改了，那一項的理由就不成立，要重看覆寫句還需不需要涵蓋那種情況。

## 與其他 skill、plugin 的關係

- 跟 [`setup-problem-router`](setup-problem-router.md) 互補：setup 從零設定到當時的版本，這支把舊的 repo 帶到現在的版本
- 遷移項目會提到 [`linting-a-manual`](linting-a-manual.md) 的單頁規則，因為 repo 的 `docs/agents/manual.md` 最常重複寫到它

---
name: upgrade-problem-router
disable-model-invocation: true
description: problem-router 更新之後，把 repo 裡照舊版設定的 docs/agents/ 與 tracker 標籤更新到目前安裝的版本。
---

# Upgrade Problem Router

`problem-router:setup-problem-router` 從零把 repo 設定到它當時的版本。problem-router 之後的變更有些需要 repo 這邊配合，例如 `docs/agents/manual.md` 裡的指令要換寫法。這支把一個已經設定過的 repo 帶到現在的版本。

[migrations.md](migrations.md) 依版本分節，每節底下的每個 `###` 小節是一個遷移項目，寫成兩條，也就是怎麼偵測，以及偵測到之後要改什麼。版本記錄決定要看哪幾節，偵測決定每一項要不要改，因為 repo 可能已經被人手改過，版本記錄只代表上次設定或升級時的狀態。

## Step 1：查版本

照 [version-record.md](version-record.md) 讀兩個版本：plugin 現在的版本，以及 repo 的版本記錄。

- **兩個版本相同**：告訴使用者不用升級，到此結束
- **repo 記的版本比較新**：這台機器裝的 problem-router 比較舊，請使用者先更新 plugin，到此結束，版本記錄維持原樣
- **`docs/agents/workflow.md` 不存在**：這個 repo 還沒設定過，請使用者改跑 `/problem-router:setup-problem-router`，到此結束

**Step 1 完成的判準**：兩個版本都確定了，或已經告訴使用者為什麼到此結束。

## Step 2：偵測

要偵測的是 [migrations.md](migrations.md) 裡版本號比 repo 的版本新的每一節，節裡的每個遷移項目都照它的「偵測」檢查。偵測時可以讀 repo 裡的任何檔案，包括 manual 本身，而要改的只有 `docs/agents/`、`CLAUDE.md`、`AGENTS.md` 這些會持續修訂的檔案，以及 tracker 上的標籤 (spec、plan、spike、ADR 是凍結的文件，保留原樣)。偵測條件提到的指令或段落在 repo 裡根本不存在時，算沒命中，因為沒有東西要改。偵測條件本身是「缺少某個段落」的遷移項目除外，照那一項寫的判斷。

把偵測結果列成一張表給使用者看，寫在呼叫 AskUserQuestion 之前的回覆文字裡。每個遷移項目一列，沒命中的也各占一列，全部沒命中、只剩版本記錄要改時也一樣，因為使用者要看到每一項沒命中的理由才能確認。遷移項目自己寫了怎麼列時照它寫的，例如併進別的項目。tracker 上的寫入 (建標籤、改名、貼標籤) 也列在表上，寫明是哪個 repo 的哪個標籤。Step 3 會改的版本記錄也列一列，寫出舊值與新值。表長這樣：

```markdown
| 版本 | 遷移項目 | 結果 | 命中的檔案與行號，或沒命中的理由 | 打算怎麼改 |
| --- | --- | --- | --- | --- |
| 0.4.2 | 〈待決問題的操作〉的 GitLab 指令帶上 project | 沒命中 | `docs/agents/issue-tracker.md:1` 是 GitHub，不是 GitLab | 不改 |
| 0.4.3 | 本地 tracker 換成 problem-router 的本地版 | 命中 | `docs/agents/issue-tracker.md` 是 mattpocock 的本地版 | 換成 `local-tracker.md` |
| 版本記錄 | | 要改 | `docs/agents/workflow.md:3` | `0.4.1` 改成 `0.4.5` |
```

接著用 AskUserQuestion 請使用者確認整張表。需要使用者決定的事 (例如還開著的 issue 要不要補貼種類標籤) 跟這個確認一起問，使用者的同意涵蓋表上的每一列，沒列在表上的改動不做。問題本身要寫出會改哪幾項、各改成什麼，全部沒命中時寫明只改版本記錄，因為使用者在對話框裡不一定看得到前面的表，只寫「上表」或「這張表」就不知道自己在同意什麼。表不放進問題裡，因為問題會被截短。

**Step 2 完成的判準**：要偵測的每個遷移項目都有命中或沒命中的結論，而且出現在使用者看得到的表上，這張表在呼叫 AskUserQuestion 之前就寫在回覆文字裡。問題本身寫出了會改什麼。使用者確認了整張表，需要決定的都有答案。

## Step 3：修改

使用者確認整張表之後，照表修改命中的遷移項目，再照 [version-record.md](version-record.md) 把版本記錄改成現在的版本，沒有版本記錄就補上。

改出來的格式照這個 repo 自己的規則，例如 `CLAUDE.md` 要求表格經過格式化工具，照範本貼上的段落也要跑一次。

**Step 3 完成的判準**：表上每個命中的遷移項目都改了，版本記錄是現在的版本。

## Step 4：回報

列出改了哪些檔案與標籤、哪些遷移項目沒命中而跳過，以及更新後的版本記錄。改動要不要 commit、怎麼 commit，照 `docs/agents/workflow.md` 的慣例，由使用者決定。

**Step 4 完成的判準**：使用者看得到每個改動、每個跳過的遷移項目與新的版本記錄。

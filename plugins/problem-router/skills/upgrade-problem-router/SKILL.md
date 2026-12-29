---
name: upgrade-problem-router
disable-model-invocation: true
description: problem-router 更新之後，把 repo 裡照舊版設定的 docs/agents/ 與 tracker 標籤更新到目前安裝的版本。
---

# Upgrade Problem Router

`problem-router:setup-problem-router` 從零把 repo 設定到它當時的版本。problem-router 之後的變更有些需要 repo 這邊配合，例如 `docs/agents/manual.md` 裡的指令要換寫法。這支把一個已經設定過的 repo 帶到現在的版本。

[migrations.md](migrations.md) 依版本分節，每節底下的每個 `###` 小節是一個遷移項目，寫成兩條，也就是怎麼偵測，以及偵測到之後要改什麼。版本記錄決定要看哪幾節，偵測決定每一項要不要改，因為 repo 可能已經被人手改過，版本記錄只代表上次設定或升級時的狀態。也因為這樣，版本記錄已經是新的時候還要看段落有沒有不見，見 Step 1。

## Step 1：查版本

照 [version-record.md](version-record.md) 讀兩個版本：plugin 現在的版本，以及 repo 的版本記錄。

- **兩個版本相同**：版本上沒有要升級的，但是段落可能在設定之後被蓋掉，例如重跑 `mattpocock-skills:setup-matt-pocock-skills` 會重寫 `docs/agents/issue-tracker.md`。打開那份檔案，看下面兩節在不在 (檔案不存在就是兩節都缺)：
  - `## 待決問題的操作`
  - `## PR 的操作`，第一行是 `# Issue tracker: Local Markdown` 的不需要這一節

  需要的節都在，就告訴使用者不用升級，到此結束。缺任何一節就接著做 Step 2 到 4，但只補缺的段落，下面稱為「只補段落」
- **repo 記的版本比較新**：這台機器裝的 problem-router 比較舊，請使用者先更新 plugin，到此結束，版本記錄維持原樣
- **`docs/agents/workflow.md` 不存在**：這個 repo 還沒設定過，請使用者改跑 `/problem-router:setup-problem-router`，到此結束

只補段落時，Step 2 要偵測的只有缺的那幾節在 [migrations.md](migrations.md) 裡對應的遷移項目：

| 缺的節 | 遷移項目 |
| --- | --- |
| `## 待決問題的操作` | 0.4.0〈`issue-tracker.md` 的〈待決問題的操作〉〉 |
| `## PR 的操作` | 0.5.0〈`issue-tracker.md` 的〈PR 的操作〉〉 |

缺節而 `issue-tracker.md` 第一行是 `# Issue tracker: Local Markdown`、又沒有 `## 檔案的位置與編號` 一節時，代表整份檔案被 mattpocock 的本地版蓋掉了。只附上缺的節的話，檔案其他部分寫的位置跟 issue 實際的位置對不起來，所以另外偵測 0.4.3〈本地 tracker 換成 problem-router 的本地版〉與 0.4.4〈`## Agent skills` 區塊與 `docs/agents/` 照 problem-router 的本地版描述 tracker〉兩項。

**Step 1 完成的判準**：兩個版本都確定了，版本相同時也確定了缺哪幾節，或已經告訴使用者為什麼到此結束。

## Step 2：偵測

要偵測的是 [migrations.md](migrations.md) 裡版本號比 repo 的版本新的每一節，節裡的每個遷移項目都照它的「偵測」檢查。只補段落時改成只檢查 Step 1 指定的那幾項，不管它們在哪一版的節。偵測時可以讀 repo 裡的任何檔案，包括 manual 本身，而要改的只有 `docs/agents/`、`CLAUDE.md`、`AGENTS.md` 這些會持續修訂的檔案，以及 tracker 上的標籤 (spec、plan、spike、ADR 是凍結的文件，保留原樣)。偵測條件提到的指令或段落在 repo 裡根本不存在時，算沒命中，因為沒有東西要改。偵測條件本身是「缺少某個段落」的遷移項目除外，照那一項寫的判斷。

除了版本記錄沒有別的要改時不必列表，直接提問，問題寫明只改版本記錄就好。其他情況把命中的遷移項目列成一張表給使用者看，寫在提問之前的回覆文字裡，每一項一列，寫命中的檔案與行號、打算怎麼改。拿不準算不算命中的也列，寫明拿不準的地方，確定沒命中的不列。遷移項目自己寫了怎麼列時照它寫的，例如併進別的項目。同一處被好幾個版本的項目改到時只列一列，寫依版本順序全部改完的樣子。改法寫著由使用者做的也列一列，寫出他要執行什麼。tracker 上的寫入 (建標籤、改名、貼標籤) 也列在表上，寫明是哪個 repo 的哪個標籤。Step 3 會改的版本記錄也列一列，寫出舊值與新值，只補段落時版本記錄不改，沒有這一列。表直接輸出成表格，不包在程式碼區塊裡，例如：

| 版本 | 遷移項目 | 結果 | 檔案與行號 | 打算怎麼改 |
| --- | --- | --- | --- | --- |
| 0.4.4 | `## Agent skills` 區塊照本地版描述 tracker | 命中 | `CLAUDE.md:12` 寫 issue 放在 `.scratch/` | 照 setup Step 2 改成 `docs/issues/` |
| 0.4.4 | 同上 | 拿不準 | `docs/agents/domain.md:8` 提到 `.scratch/`，看不出指的是 tracker 還是暫存檔 | 請使用者決定 |
| 版本記錄 | | 要改 | `docs/agents/workflow.md:3` | `<舊版本>` 改成 `<現在的版本>` |

接著請使用者確認整張表，用 AskUserQuestion 或寫完問題就結束這一回合等回覆都可以。需要使用者決定的事 (例如拿不準的項目、還開著的 issue 要不要補貼種類標籤) 跟這個確認一起問，使用者的同意涵蓋表上的每一列，沒列在表上的改動不做。問題本身要寫出會改哪幾項、各改成什麼，因為 AskUserQuestion 的對話框蓋住前面的表，而只寫「上表」或「這張表」時，使用者看不出自己在同意什麼。表不放進問題裡，因為問題會被截短。

**Step 2 完成的判準**：要偵測的每個遷移項目都有命中、拿不準或沒命中的結論，命中與拿不準的都列在提問之前的表上 (只改版本記錄時沒有表)，問題本身寫出了會改什麼。使用者確認了要改的內容，需要決定的都有答案。

## Step 3：修改

使用者確認整張表之後，照表修改命中的遷移項目，拿不準的照使用者的決定，再照 [version-record.md](version-record.md) 把版本記錄改成現在的版本，沒有版本記錄就補上。只補段落時版本記錄本來就是現在的版本，不用動。

改出來的格式照這個 repo 自己的規則，例如 `CLAUDE.md` 要求表格經過格式化工具，照範本貼上的段落也要跑一次。

**Step 3 完成的判準**：每個命中的遷移項目都改了，拿不準的照使用者的決定處理了，版本記錄是現在的版本。

## Step 4：回報

先寫還要使用者自己做的事 (要執行的指令、要他決定刪不刪的東西、做到一半的工作接著做時會先轉換)，再列出改了哪些檔案與標籤、哪些遷移項目沒命中而跳過、哪些 tracker repo 因為沒採用這套流程而跳過 (一句帶過就好，確認時沒列出來的也在這裡讓使用者知道)，以及更新後的版本記錄 (只補段落時寫它沒有變)。改動要不要 commit、怎麼 commit，照 `docs/agents/workflow.md` 的慣例，由使用者決定。

**Step 4 完成的判準**：使用者看得到每件要自己做的事、每個改動、每個跳過的遷移項目與 tracker repo，以及版本記錄現在的值。

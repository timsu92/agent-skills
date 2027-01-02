---
name: closing-a-ticket
description: Closes out a finished ticket - checks whether the work made its spec, the manual or any other open ticket of the same spec untrue, records the decisions, and leaves a handover comment. Use when a ticket's work is reviewed, merged into its integration branch and tested but the ticket is still open; also when finished work turns out different from what its spec or the manual says.
---

# Closing a Ticket

Review 問的是「程式碼有沒有做到說好的事」。這支問相反方向：**說好的事需不需要改。**

owner 在 [ticket-layer.md](../problem-router/ticket-layer.md) 第 7 步跑它，四步都自己做，包括改 manual 與寫 ADR，只有改程式才派實作者。照順序做，因為前兩步會改檔案，後兩步的留言要指得到改完的 commit。每做完一步先在進度檔記一列 `step`，寫成 `#73 closing-a-ticket 第 3 步做完`。

## 先讀齊

- **這張 ticket 與 spec issue**：從 tracker 重讀本文與每一則留言，讀法見 `docs/agents/issue-tracker.md`。小變更沒有 spec，下面跟 spec 有關的都跳過
- **進度檔裡這張的每一列**：位置與裁決那種列見 [progress-file.md](../problem-router/progress-file.md)
- **review 留下的檔案**：`.problem-router/reviews/<組名>/` 裡這張每一輪的 `<ticket>-findings-<k>.md` 與 `<ticket>-codex-<k>.txt`
- **這張的改動**：`git diff <merge commit>^1 <merge commit>`，第 6 步做過好幾次就每個 merge commit 都看。ticket 的 branch 兼當 integration branch 時還沒 merge，看 `git diff <base>...HEAD`

## 1. 對照 spec 與 manual，不一致的先判斷該改哪一邊

整份 spec 逐段對照做出來的東西，包括別張 ticket 才用得到的段落。manual 用這次改到的名稱與行為去搜，沒改到的頁也要看，搜到的每一頁先用 `doc-formats:reading-obsidian-markdown` 印出目錄，再讀那一節。

每一處不一致是下面其中一種：

- **改程式**：spec 寫的比較對，或程式漏了一種情況。寫成下一輪的 findings 檔 (來源寫 `owner`)，從 [ticket-layer.md](../problem-router/ticket-layer.md) 第 5 步的第 4 小步接著做，修好並 re-review 過才往下
- **改文字**：做出來的比較好或兩邊差不多，而且不屬於下面的暫停問人，或是 spec 寫偏了而做出來的才是他說過的。還沒有裁決的補一列，要直接告訴他而還沒說的小事照 [pausing.md](../problem-router/pausing.md)〈什麼會暫停〉說，再改這兩處：
  - **manual**：照做出來的改
  - **spec issue**，最常要改的是架構一節：只有主 session 能改，做法見 [spec-layer.md](../problem-router/spec-layer.md)〈只有主 session 改 spec issue，每次修改留一則留言〉。你不是主 session 時，把哪一句要改成什麼傳給它，請它改好之後回覆，不用等就往下做
- **暫停問人**：你覺得該改的是 spec 或兩邊差不多，而要解決的問題會變、或屬於 [pausing.md](../problem-router/pausing.md)〈什麼會暫停〉要問的 (spec 寫偏的除外)。照 [pausing.md](../problem-router/pausing.md) 暫停這張 ticket，問題裡並列「spec 這樣寫、實作那樣做」，說明哪一邊比較對、為什麼。等回答時，跟這一題無關的不一致照樣改好，有改到檔案就做第 6 步，再先做第 3 步，因為別張 ticket 可能這時開工，要有回答才知道的就寫在等哪一題，進度檔那一列的 result 寫 `next: 有回答之後接第 1 步`。有回答之後照它改程式或文字，再做第 2 到第 4 步，第 3 步每一張都重看，補上答案

**完成判準**：spec 的每一段都對照過，每一處不一致都改好了、傳給主 session 了，或寫成待決問題了。

## 2. 難以逆轉的決定寫成 ADR

這張的每個裁決，以及〈待決問題〉裡使用者回答過的，都對照三個條件，全中才寫：**難以逆轉、不解釋會被誤讀、有真實取捨**。格式照 `mattpocock-skills:domain-modeling`。推翻現有 ADR 的，照 [clarify.md](../problem-router/clarify.md) 寫新的取代它。spec 指定由這張寫、還沒寫的 ADR 與詞彙也在這一步補上。

前兩步有改到檔案時 (tracker 的不算)，commit 在這張 ticket 的 branch，再做一次 [ticket-layer.md](../problem-router/ticket-layer.md) 第 6 步，才往下。

## 3. 同一份 spec 每一張還開著的 ticket 都看過，會照著做錯的就留言

從 tracker 列出同一份 spec 底下還開著的**每一張**，不管是不是被這張擋住、是不是同一組、是不是暫停中。逐張讀本文與每一則留言，問：「照它現在寫的做，會不會做錯、找不到它點名的東西，或重做這張已經做掉的事？」

- **會**：在那張留言，寫什麼變了、在哪個 commit 與 branch、影響它的哪一條、現在該照什麼做，本文不動。已經有留言講清楚同一件事時不重複留。那張已經開工時，另外告訴它的實作者，因為開工之後不會再讀留言，在別組的請主 session 轉告
- **不會**：這一步不留言

**完成判準**：tracker 上列出的每一張，在進度檔的那一列都有結論，例如 `#78 不受影響，#80 已留言並告訴實作者：<什麼變了>，#81 已有留言`。

## 4. 在這張 ticket 留交接留言

之後接手、寫 PR 的人只看這一則，因為進度檔與 review 的檔案不進版控，沒抄進來的就沒了。一條一行，沒有的寫「無」：

- **做到什麼程度**：現在能做什麼、怎麼驗證的、哪些還沒驗證，加上 commit 範圍與所在的 branch
- **跟 ticket 或 spec 不一樣的地方**：包括開工時就發現不成立的前提，改了 spec issue 的也寫。請主 session 改的先從 tracker 讀回來，還沒改好就寫「spec 還沒改：<哪一句>」，照樣關 ticket
- **裁決**：進度檔裡這張的每一條，做法、不選其他做法的理由、後續要注意的事三段都寫，有 ADR 的連到 ADR
- **使用者的決定**：〈待決問題〉裡回答過的每一題，連到那則留言
- **誤報與沒修的 Minor**：每一輪 findings 檔〈不修〉的每一條，連同理由。開頭寫著「要使用者決定」的保留那幾個字，因為開 PR 時靠它挑出要決定的事
- **Codex 沒有 sandbox**：Codex 的輸出檔裡有 `codex-review.py: codex ran without its sandbox` 開頭的那一行時，寫「Codex 在這台機器上沒有 sandbox」。沒有那一行就不寫

第 3 步與這一步的留言，貼出去之前都遮掉本機的絕對路徑與 `docs/agents/workflow.md` 列的機敏欄位。

**完成判準**：從 tracker 讀回這則留言，每一條裁決、使用者的決定與〈不修〉都在裡面。

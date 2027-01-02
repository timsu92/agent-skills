# 使用者做到一半想改決定：先讓他知道影響，確認了才動手

spec 發出去之後，要推翻它、ADR 或已經回答過的決定時走這份，只有一組時也一樣。這幾種不走：

- **spec 還沒發出去**：說一句影響就直接改記下它的地方：`NOTES.md`，用 wayfinder 時是 map 的 branch 與那張票
- **小變更** (沒有 spec 的 ticket)：說一句影響就直接改，在它的 issue 留言，還在做的實作者也要轉告。推翻 ADR 的才走這份
- **三樣都沒推翻**：小的照原本的做法改，例如他要開好的 PR 多一個範例，照 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉，大的照 [SKILL.md](SKILL.md)〈尺寸〉往上換一級
- **他不同意告訴過他的小事**：不用評估，也不用再等他確認，直接照第 4 步改。做那件事的 owner 沒停著也要通知，把他的原話傳過去，請它轉告還在做的實作者。沒記過 `改法` 的列，所以記 `closed` 的步驟跳過
- **整份 spec 的 PR 都 merge 了**：是新的需求，從 [SKILL.md](SKILL.md)〈Step 1：分岔〉走

下面的**主 session** 是跟使用者對話、走這四步的那一個。只有一組，或它自己一組接一組帶時，它也是 owner，好幾組各開 window 時是總機。新開的 session 先照 [progress-file.md](progress-file.md)〈壓縮之後或換 session 接手〉認出角色、讀進度檔。使用者在某個 owner 的 window 說想改時，那個 owner 把原話傳給總機，跟他說接下來由總機討論，再照 [owners.md](owners.md)〈要等主 session 做完才能往下時，不默默停著〉等總機的評估請求，這段期間不派新的工作。他在這裡說確認時也傳原話，等總機的通知才動手。

**使用者確認之前，程式、文件、spec 與 ticket 都維持原樣**，tracker 上也不留言，只寫進度檔與 `.problem-router/reviews/` 裡的檔案。

## 1. 重讀 spec，找出跟原本決定的衝突

從 tracker 重讀 spec issue 的本文與每一則留言、相關的 ADR 與回答過的待決問題。列出新的想法推翻哪幾項、各寫在哪裡。一項都沒有就不走這份，原話是 owner 傳來的就回它一聲。

有衝突就在自己的進度檔 (自己帶組時是手上這一組的) 記一列 `waiting`：decision 寫 `改法 <k> 等確認` (`<k>` 從 1 往上數)，why 寫使用者的原話與牽涉的組與 ticket，evidence 寫 `change-<k>.md` 的路徑，result 寫 `open`。原話與衝突寫進那個檔案，它放在 `.problem-router/reviews/<組名>/`，總機的組名用 `<spec 編號>-acceptance`。還沒確認時他又多想改一處，寫進同一份，被這一處碰到的組都再問一次。

## 2. 請相關的 owner 只評估，不動手改

相關的是分組裡會被碰到的每一組，拿不準的也問，問法照〈要問 owner 的事牽涉好幾組時〉。PR 開著而會被改到的，請使用者先不要按 merge。只有一組或自己帶組時，手上這一組自己做下面〈owner 收到之後〉的第 2、3 點，其他組自己讀，接第 3 步。

好幾組時，總機傳給每一組 owner 的訊息照這個寫：

```markdown
使用者想改已經決定的事，編號改法 <k>：<原話，從什麼改成什麼>。跟原本決定的衝突：<第 1 步列的>。請照 problem-router 的 changing-decisions.md〈owner 收到之後〉做：

- **先不要改**：使用者確認之前，程式、文件、spec 與 ticket 都維持原樣
- **會被改到的 ticket 先暫停，其他照做**：可能是 <#…>。已經派出去而正在做其中一張的，請它做完手上這個單位就回報
- **回報這幾項**：每一項怎麼改、改哪些檔案、放進哪張 ticket 或要開新的。做完的要重做什麼。還沒做的受什麼影響。跟原本決定的衝突。風險與大約的工作量。要使用者決定的，寫成他用起來會有什麼不同

寫成 <主 checkout>/.problem-router/reviews/<組名>/change-<k>.md，再把路徑傳給我。這不是叫你接著做，停著的照樣停著。
```

自己讀的那幾組也寫成同一種回報。定案之前開或重開那一組時，等改法確認的 ticket 先不做，總機寫進它的指示。

### owner 收到之後

1. **記下欠的回報**：記一列 `waiting`，decision 寫 `改法 <k> 等確認`，why 寫訊息內容，result 寫 `open: 還沒回報`
2. **暫停會被改到的 ticket，其他照做**：每張記一列 `waiting`，decision 寫 `<#ticket> 等改法 <k>`，result 寫 `open: 之後接 <哪一步>`，照 [pausing.md](pausing.md)〈使用者叫停或要改決定時〉停。ticket 都做完、正在收尾的改動會被改到時，收尾也停，decision 寫 `收尾第 <n> 步等改法 <k>`
3. **評估**上面訊息列的那幾項，加上暫停了哪幾張。只有下一節的情況派 subagent
4. **回報**：把路徑傳給總機，再記一列 `改法 <k> 等確認`，result 寫 `closed: 已回報 <路徑>`。還沒記停著而這時沒有別的能做，照 [owners.md](owners.md) 記停著

### 要改共用的程式時，派 subagent 照 `pstack:blast-radius` 查

共用的程式是別的功能也會經過的函式、資料格式或設定。同一份好幾組會碰到時，總機在訊息裡指定一組查。這時通常還沒有 diff，所以派工時給它：

- `pstack:blast-radius` 的 `SKILL.md` 路徑，要它照著做。它第 1 步原本讀 diff 與 PR，這裡改讀下面的清單
- 打算改哪個函式、格式或行為，從什麼變成什麼，一條一行
- 做到一半的 commit
- 它問好幾個模型的那一步不做
- 報告寫到 `.problem-router/reviews/<組名>/change-<k>-blast-radius.md`。worktree 只讀，要動手試就複製到暫存資料夾

它的結論分兩種寫進回報：跟現有程式有關的前提，實際跑現在的程式證明。要等新程式寫好才跑得了的，標成還沒證明。

## 3. 彙整了跟使用者討論，他確認了才往下

把各組的回報彙整起來，照 [SKILL.md](SKILL.md)〈回答使用者：講用起來的差別，直接說同不同意〉說：改了之後他用起來差在哪裡、要重做什麼、大約多久、有什麼風險。有幾個做法時各講差別，建議一個。談出的每一件事補進 `change-<k>.md`。

**他看過影響之後明確說要改，才走第 4 步**，那句話也記進 `change-<k>.md`。一開始那句「我想改…」、追問與「我想想」都不算。

## 4. 確認之後：先改 spec 與 ticket，最後才通知 owner

1. **spec issue**：照 [spec-layer.md](spec-layer.md)〈只有主 session 改 spec issue，每次修改留一則留言〉改本文，分組有變也改。那一節說的通知 owner 留到第 3 點。要改到的組 PR 還沒 merge，而最新的驗收留言是「驗收過」時，照 [acceptance.md](acceptance.md)〈進了收尾又要改時〉第 1 點補「還沒驗收過」
2. **ticket**：
   - 還開著的：留言寫改成什麼，本文不動 (它就是 spec issue 時第 1 點已經改好)。整張不需要了就關掉並寫原因
   - 要改的東西屬於已經關掉的 ticket：開新的，不重開，貼 `ticket` 並寫進分組
   - 回答過的待決問題被推翻：在那則 comment 下寫新的決定
   - `pstack:blast-radius` 還沒證明的前提：寫進那張 ticket 的留言當成一條驗收條件，改完照真的 diff 證明一次
   - ADR 被推翻：寫成某張 ticket 的一條驗收條件，照 [clarify.md](clarify.md)〈ADR 被取代時，寫新的、刪掉舊的〉
3. **通知停了 ticket 或多了工作的 owner**：寫改了哪幾則留言、開了哪幾張。停著的照 [main-session.md](main-session.md) 第 3 節寫明接著做或先等，window 關掉的照那一節重開，沒空位記 `等空位`。指示裡「先不做」的那幾句拿掉。改到介面時，其他開著 window 的組也通知，只請它轉告實作者，停著的照樣停著
4. **記 `closed`**：自己的 `改法 <k> 等確認` 記 `closed: 改了`

owner 收到通知 (只有一組或自己帶組時是改完之後)，把 `等改法 <k>` 的列記 `closed: 改了`，整張關掉的 ticket 剩下的單位記 `dropped`。接著做被改到的 ticket 之前重做 [ticket-layer.md](ticket-layer.md) 第 1 步，要重做與多出來的單位補 `todo`。

已經到收尾的那一組照它 PR 的狀態：

- **還沒開或開著**：owner 收到通知就照 [acceptance.md](acceptance.md)〈進了收尾又要改時〉先記收尾退回那一列，改動做完 merge 回 integration branch 之後從第 2 步重走。要改的已經在 ticket 裡，不用另寫 findings
- **已經 merge**：不回那一組。小的照 [SKILL.md](SKILL.md)〈小變更〉與 [acceptance.md](acceptance.md)〈進了收尾又要改時，退回前面的步驟重做碰到的部分〉開頭，其他的寫成新的一組

整份 spec 已經驗收過的，新的改動照 [spec-layer.md](spec-layer.md)〈整份 spec 的驗收〉第 3 點併進去重驗。

## 他決定不改時，暫停的從停的地方接著做

照第 4 步第 3 點通知停了 ticket 的 owner 不改了。請使用者先不要按 merge 的告訴他不改了，照原本說的按就好。都通知了才把自己的 `改法 <k> 等確認` 記 `closed: 不改`。owner 把 `等改法 <k>` 的列記 `closed: 不改`，停掉的那張照 [ticket-layer.md](ticket-layer.md) 第 3 步先叫原本的實作者接著做，叫不回來才派新的，因為別的原因暫停的照舊。只改一部分時，改的照第 4 步，其他的照這一節。

## 要問 owner 的事牽涉好幾組時，每一組都問到才回答

使用者問的事要好幾組才答得完整時也照這一節：

- **停著的也問**：訊息寫明只要回答
- **沒有 owner 可問的** (還沒開，或 window 關掉)：不為了問而開 window，總機自己讀那一組的 ticket、進度檔與 worktree，或派 subagent 讀
- **都回了才回答使用者**：正在開的那一組等它開好再問

## 壓縮之後，從進度檔的 `改法` 列接

主 session 的 `改法 <k> 等確認` 還沒 `closed` 就是還沒定案，owner 的那一列只記它欠不欠回報：

- **主 session**：讀 `change-<k>.md` 與各組的那一份，缺哪一步就從哪一步接，沒有回報的組再問一次。確認過的先看 tracker 上已經改好哪幾項，再做剩下的
- **owner**：result 是 `還沒回報` 的從〈owner 收到之後〉第 2 點接著做。`等改法 <k>` 還沒 `closed` 的那幾張不動，問總機定案了沒有

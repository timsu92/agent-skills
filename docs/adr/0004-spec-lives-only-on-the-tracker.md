# spec 只寫在 tracker 上，不另外寫檔案

一份 spec 的全文就是 tracker 上那張 spec issue 的本文，repo 裡不再有 spec 檔。以前的規則是檔案放全文，issue 只放 Problem Statement、Solution 與指向檔案的連結，但是實際用下來，有些 spec 在 issue 與檔案都放了全文，之後又各自修改。例如 [env_setup 的 #130](https://github.com/timsu92/env_setup/issues/130)，同一份 spec 在 issue 上說某個自動行為要保留，在檔案裡說要拿掉，只看其中一份的人不會知道另一份寫的相反。

## Considered Options

- **檔案放全文，issue 只放摘要 (以前的規則)**：修改歷史跟著 commit 走，Codex 也能直接讀檔案。但是在 tracker 上看的人要另外打開檔案才讀得到內容，而把全文也貼進 issue 就變成兩份
- **只寫在 tracker**：選這個。ticket、留言與待決問題本來就在 tracker 上，spec 放在一起就能從 issue 讀到全文，而且只有一份可以改

## Consequences

- 更新 issue 的本文會整份覆寫，兩個 session 同時改會蓋掉對方的，所以只有主 session 可以改，也就是現在跟使用者對話、負責這份 spec 的那一個，原本的不在時由接手的擔任
- git 的歷史看不到 spec 改過什麼，所以每次修改都在 spec issue 留一則留言，寫改了什麼、為什麼
- Codex 讀不到 tracker，所以呼叫它之前要先把 issue 的本文與留言存成檔案給它。存下來的是當下的副本，之後的修改要重新存才看得到
- tracker 是本地 markdown 時，issue 本身就是 repo 裡的檔案，全文寫在那個檔案，同樣不另外寫一份
- `docs/specs/` 裡以前的 spec 照舊凍結，不搬到 issue

# 需要人決定時暫停的是 ticket，好幾組時先問總機再問人

agent 做到一半遇到只有使用者能決定的事時，停下來的是那張 ticket，session 照樣做其他不受影響的 ticket，等到沒有任何工作可做時才停。問題寫在 issue tracker 上，ticket 本文的〈待決問題〉節列出 checklist，每個問題各一則 comment。一份 spec 分成好幾組、每一組各有一個 session 當 owner 時，owner 決定不了的事先問總機，也就是跟使用者討論出這份 spec 的那個 session，總機重讀 spec 之後也決定不了，才成為要使用者回答的問題。

會停下來的只有兩類：動手之前一定要有使用者同意的操作 (不可逆、安全敏感、在 worktree 外有副作用)，以及查過、試過還是只有使用者能決定的事。其他的由 owner 裁決並記下理由。

## Considered Options

遇到要人決定的事時停什麼：

- **整個 session 停下來等**：答案最快，但是人不在時整個 session 空轉，一小時後 prompt cache 冷掉，回來時要用原價重讀整段 context
- **先照自己的判斷做，事後再說**：session 不停，但是判斷錯了的話，後面的 ticket 已經建在錯的程式碼上。標準、第三方實作與 spec 互相衝突這類問題，正是 agent 最容易判斷錯的
- **暫停那張 ticket**：選這個。錯的方向不會被疊上去，session 也不空轉，代價是那張 ticket 要停到人回答為止

好幾組同時做時問誰：

- **每個 owner 直接問使用者 (以前的做法)**：少一道轉手，但是組開得越多，使用者被打斷越多次，其中有些是重讀 spec 或知道別組在做什麼就答得出來的
- **先問總機**：選這個。總機看得到整份 spec 與每一組，答得出來的就不打擾使用者。代價是真的要問使用者的那些會多轉一手，而且總機不能替使用者同意，因為 Claude Code 不把別的 session 傳來的訊息當成使用者的同意，所以要同意才能動手的操作，還是得由使用者在那個 owner 的視窗回答

## Consequences

- ticket 的本文凍結，〈待決問題〉節是例外，跟狀態、依賴一樣隨時更新
- 問題 comment 的格式一旦累積在 issue 上就不好改，各 tracker 的操作寫在每個 repo 的 `docs/agents/issue-tracker.md`
- 總機替 owner 決定的事要留言在那張 ticket 上，因為兩邊的對話都會被壓縮
- 使用者已經同意過的事 (merge 回 integration branch、關 ticket、開 PR) 要寫進開 owner 時的第一則指示，不能之後再用訊息告訴它

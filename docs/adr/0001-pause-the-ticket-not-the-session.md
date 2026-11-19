# 需要人決定時暫停 ticket，而不是 session

`superpowers:subagent-driven-development` 規定執行中的 plan 只在四種情況停下來 (不可逆或破壞性的操作、安全敏感的操作、worktree 外需要先問的副作用、plan 壞到每條路都是猜)，其餘一律由 controller 裁決後繼續做。problem-router 在這之上加一層：遇到這四種情況，或遇到真的要人決定的事，暫停的是那張 ticket，session 照樣去做其他不受影響的 ticket，等到沒有任何工作可做時才停下來。問題寫在 issue tracker 上，ticket 本文的〈待決問題〉節列出 checklist，每個問題各開一則 comment。

## Considered Options

- **session 停下來問**：答案最快，但人不在時整個 session 空轉，一小時後 prompt cache 冷掉，回來時要用原價重讀整段 context
- **暫定裁決後繼續做 (SDD 原本的做法)**：session 不停，但裁決錯了的話，後面的 task 與 ticket 已經建在錯的程式碼上，要回頭重工。spec 的規範衝突、第三方實作與標準不一致這類問題，正是 agent 最容易裁決錯的
- **暫停 ticket**：選這個。錯的方向不會被疊上去，session 也不空轉。代價是單張 ticket 的工作會停到人回答為止，而那時本來就沒有別的事可做

## Consequences

- ticket 本文原本凍結，〈待決問題〉節成為本文裡第三種活的內容，與狀態、依賴並列
- 問題 comment 的格式一旦開始累積在 issue 上就不好改，各 tracker 的操作寫在每個 repo 的 `docs/agents/issue-tracker.md`
- 不暫停的裁決仍照 SDD 記進 ledger，格式擴充成「做法、考慮過的其他做法與不選的理由、後續要注意的事」

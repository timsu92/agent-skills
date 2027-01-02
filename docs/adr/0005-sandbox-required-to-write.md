# Codex 在本機寫檔一定要有沙箱，Gemini 不用

`external-model.py --mode write` 讓 Codex 或 Gemini 在呼叫者指定的 worktree 裡改檔案。兩者的隔離不同：

- **Codex**：在本機一定在沙箱裡跑，只有那個 worktree 可寫，沙箱起不來就回報 `blocked no-sandbox`，不寫檔
- **Gemini**：兩種模式都不用沙箱，權限跟 Claude Code 的 subagent 差不多，能跑指令、上網，用使用者自己的 `~/.gemini`，使用者與專案的 hook 和 MCP server 也用得到

Codex 的做法跟 [ADR 0002](0002-bypass-codex-sandbox-that-cannot-start.md) 相反，那裡決定唯讀的 review 在沙箱起不來時改成不用沙箱跑。兩邊不同，是因為沙箱擋下的東西不一樣：

- **review 的工作本來就不需要寫檔**。模型被要求的是看 diff 與回報問題，所以少了沙箱時，要它自己不照要求做才會改到檔案。而不跑的代價是整份 spec 安靜地少了第二意見
- **寫檔的工作就是改檔案與跑指令**。模型照著要求做，只要弄錯一個路徑、跑到一支會動到別處的測試或清理腳本，就會改到主 checkout、別的 worktree 或家目錄，而使用者不一定會發現。而不跑的代價很小，因為呼叫者本來就能自己改那些檔案

在 container 裡，Codex 的沙箱起不來時可以不用沙箱寫檔，因為 container 本身就是隔離，弄錯了也動不到外面的機器。

Gemini 不套這個理由，是使用者的決定：使用者信任它，而沙箱讓它讀不到家目錄與呼叫者的 scratchpad、不能跑指令與測試、在一般的 container 裡起不來，跟 `agy` 自己的沙箱也不能疊。代價是它弄錯時改得到使用者改得到的任何檔案，也連得到網路，而只回答時擋不住它用指令改檔。所以不該動的東西寫在問題檔裡，由呼叫者看 diff 時確認。

## Considered Options

- **Codex 照 ADR 0002 的做法，沙箱起不來就不用沙箱跑**：沒設定過沙箱的機器也用得到寫檔，但「只改得到指定的 worktree」在那些機器上就不成立，而呼叫者從 `ok` 看不出差別
- **Codex 不用沙箱跑，跑完再檢查有沒有改到外面**：檢查的時候已經改了，而且沒有辦法列出整台機器哪些檔案被改過，更還原不了
- **container 裡 Codex 也一定要有沙箱**：規則比較簡單，但一般的 Docker container 裡沙箱起不來，所以整個在 container 裡工作的人就完全用不到寫檔
- **Gemini 也一定要有沙箱**：保證跟 Codex 一樣，但是上面那幾件事都做不到
- **Gemini 有沙箱就用，沒有就不用**：同一個問題在兩台機器上能做的事不一樣，呼叫者寫問題檔時不知道會是哪一種
- **Codex 本機一定要有沙箱 (container 例外)，Gemini 不用**：選這個

## Consequences

- 沒設定過 `bwrap` 的 Ubuntu 24.04 上不能派 Codex 寫檔，要先照 manual 的三行指令設定。review 與 Gemini 在同一台機器上照樣跑
- 在 container 裡不用沙箱時，Codex 改得到 container 裡的任何檔案，包括主 checkout 與它的 git 資料，也包括從本機掛進去的資料夾 (dev container 常這樣做)。腳本跑完會檢查 git 資料有沒有被改，但不檢查 worktree 以外的其他檔案
- toolbox 與 distrobox 這種跟本機共用家目錄的 container 不算隔離，所以當成本機處理
- Gemini 寫完之後腳本只檢查 worktree，不檢查主 checkout 的 git 資料，因為本機的其他 session 會同時在同一個 repo `push`、`rebase`、建 worktree，會被誤報成 `unsafe git`
- 沙箱只管這一次執行。模型寫出來的程式之後由呼叫者跑測試或跑 git 時，是在沙箱外面執行，所以呼叫者要先看它改了什麼。腳本幫忙找出看不到的部分：git 或系統指令會執行到的東西回報 `unsafe git`，被 git 忽略的改動逐項列出

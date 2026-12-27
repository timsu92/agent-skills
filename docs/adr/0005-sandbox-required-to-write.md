# 外部模型在本機寫檔一定要有沙箱

`external-model.py --mode write` 讓 Codex 或 Gemini 在呼叫者指定的 worktree 裡改檔案。在本機它一定在沙箱裡跑，只有那個 worktree 可寫，沙箱起不來就回報 `blocked no-sandbox`，不寫檔。這跟 [ADR 0002](0002-bypass-codex-sandbox-that-cannot-start.md) 相反，那裡決定唯讀的 review 在沙箱起不來時改成不用沙箱跑。

兩邊不同，是因為沙箱擋下的東西不一樣：

- **review 的工作本來就不需要寫檔**。模型被要求的是看 diff 與回報問題，所以少了沙箱時，要它自己不照要求做才會改到檔案。而不跑的代價是整份 spec 安靜地少了第二意見
- **寫檔的工作就是改檔案與跑指令**。模型照著要求做，只要弄錯一個路徑、跑到一支會動到別處的測試或清理腳本，就會改到主 checkout、別的 worktree 或家目錄，而使用者不一定會發現。而不跑的代價很小，因為呼叫者本來就能自己改那些檔案

在 container 裡，Codex 的沙箱起不來時可以不用沙箱寫檔，因為 container 本身就是隔離，弄錯了也動不到外面的機器。Gemini 沒有這個例外，它的沙箱起不來就一律不跑。`agy` 的網路關不掉，而沙箱同時擋住 repo 自帶的 hook 與 MCP server，少了它，這些程式能把登入檔與 repo 的內容送出去，container 擋不住這件事。

## Considered Options

- **照 ADR 0002 的做法，沙箱起不來就不用沙箱跑**：沒設定過沙箱的機器也用得到寫檔，但「只改得到指定的 worktree」在那些機器上就不成立，而呼叫者從 `ok` 看不出差別
- **不用沙箱跑，跑完再檢查有沒有改到外面**：檢查的時候已經改了，而且沒有辦法列出整台機器哪些檔案被改過，更還原不了
- **container 裡也一定要有沙箱**：規則比較簡單，但一般的 Docker container 裡沙箱起不來，所以整個在 container 裡工作的人就完全用不到寫檔
- **本機一定要有沙箱，container 裡的 Codex 例外**：選這個

## Consequences

- 沒設定過 `bwrap` 的 Ubuntu 24.04 上不能派外部模型寫檔，要先照 manual 的三行指令設定。review 在同一台機器上照樣跑
- 在 container 裡不用沙箱時，Codex 改得到 container 裡的任何檔案，包括主 checkout 與它的 git 資料，也包括從本機掛進去的資料夾 (dev container 常這樣做)。腳本跑完會檢查 git 資料有沒有被改，但不檢查 worktree 以外的其他檔案
- toolbox 與 distrobox 這種跟本機共用家目錄的 container 不算隔離，所以當成本機處理
- 沙箱只管這一次執行。模型寫出來的程式之後由呼叫者跑測試或跑 git 時，是在沙箱外面執行，所以呼叫者要先看它改了什麼。腳本幫忙找出看不到的部分：git 或系統指令會執行到的東西回報 `unsafe git`，被 git 忽略的改動逐項列出

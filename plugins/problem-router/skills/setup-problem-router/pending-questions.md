# 待決問題操作的範本

`problem-router:setup-problem-router` 的 Step 2 照這份檔案，把〈待決問題的操作〉一節補進 `docs/agents/issue-tracker.md`。下面每個 `# <tracker>` 標題底下，從 `## 待決問題的操作` 到下一個 `# ` 標題之前 (或檔案結尾，程式碼區塊裡的 `#` 不算) 是要寫進去的完整一節，原樣複製，不改寫，也不把 `# <tracker>` 那一行帶進去。

三種 tracker 都做同樣四件事，也就是 `problem-router:problem-router` 的 `pausing.md` 〈tracker 操作〉的四個抽象操作：開問題 comment 並取得連結、在 comment 後面寫答案、在本文的〈待決問題〉節加一行、把那一行打勾。格式是固定的：

- 〈待決問題〉節的每一行是 `- [ ] Q<k> [<問題標題>](<comment 連結>)`，放在 `## 待決問題` 標題底下。本地 markdown 用 Obsidian 的寫法時，連結換成 wikilink，見那一版
- 答案寫在同一則 comment 的 `---` 分隔線下面，問題本身保留

選哪一版看 `issue-tracker.md` 第一行的 `# Issue tracker: <種類>`，也就是 `GitHub`、`GitLab`、`Local Markdown` 對應下面的標題。這三種以外的 tracker，問使用者這四個操作各怎麼做，照下面同樣的結構寫成一節。

# GitHub

## 待決問題的操作

`problem-router:problem-router` 的 `pausing.md` 把待決問題寫在 tracker 上，這一節是它在 GitHub 上的做法。「本文」是 ticket 的本文，或 spec issue 的本文，`<n>` 是問題所在的那張 issue 的編號，`<owner>/<repo>` 是那張 issue 所在的 repo。每個指令都明確帶上 repo，不讓 `gh` 從目前所在的目錄推，因為 tracker 分在好幾個 repo、或在 submodule 外面執行時，推出來的是別的 repo。

comment 的連結是 `https://github.com/<owner>/<repo>/issues/<n>#issuecomment-<id>`，最後的 `<id>` 就是 comment id。

這一節的指令用到的暫存檔 (`question.md`、`body.md`、`body.new`、`comment.md`) 放在 `d=$(mktemp -d)` 建出來的資料夾，不放在目前所在的 worktree，因為留在那裡可能被之後的 `git add -A` 一起 commit。下面寫成 `$d/...`，每次執行指令時換成它的實際路徑，整件事做完用 `rm -rf` 刪掉那個資料夾。

**開問題 comment 並取得連結**：

```bash
gh issue comment <n> -R <owner>/<repo> --body-file $d/question.md
```

指令會印出新 comment 的連結，就是〈待決問題〉那一行要用的連結。

**在本文的〈待決問題〉節加一行**：

```bash
gh issue view <n> -R <owner>/<repo> --json body --jq .body > $d/body.md
# 編輯 $d/body.md，見下面的規則
gh issue edit <n> -R <owner>/<repo> --body-file $d/body.md
```

- `<k>` 是這張 issue 的〈待決問題〉裡最大的編號加一，還沒有任何一行時是 1
- 本文還沒有 `## 待決問題` 標題 (程式碼區塊裡的不算) 時，在本文最後加一個空行、`## 待決問題`、一個空行，再接新的一行
- 已經有標題時，把新的一行放在那一節最後一個 checklist 行的後面，不動其他任何字

**在 comment 後面寫答案**：編輯 comment 是整個 body 一起換，所以先讀回原本的問題，把答案接在後面，再整個寫回去。

```bash
id=<comment id>
gh api repos/<owner>/<repo>/issues/comments/$id --jq .body > $d/comment.md
cat >> $d/comment.md <<'EOF'

---

<決定與理由>
EOF
gh api --method PATCH repos/<owner>/<repo>/issues/comments/$id -F body=@$d/comment.md
```

`---` 前面要留一個空行，不然上一行文字會被當成標題。寫完讀回 `.body`，確認開頭還是原本的問題。

**把那一行打勾**：只換 `## 待決問題` 這一節裡那一個 `Q<k>` 的那一行，本文其他沒打勾的行維持原樣，包括程式碼區塊裡拿來示範格式的 `- [ ] Q<k> ` 行。

```bash
gh issue view <n> -R <owner>/<repo> --json body --jq .body > $d/body.md
awk '/^```/{f=!f} !f && /^## /{s=($0 ~ /^## 待決問題\r?$/)} s && !f && index($0,"- [ ] Q<k> ")==1{sub(/^- \[ \] /,"- [x] ")} 1' $d/body.md > $d/body.new
gh issue edit <n> -R <owner>/<repo> --body-file $d/body.new
```

由新的一題接手時，同一行還要註明，把大括號裡的 `sub(...)` 換成 `{sub(/^- \[ \] /,"- [x] "); sub(/\r?$/," (由 Q<m> 接手)&")}`。送出前用 `diff $d/body.md $d/body.new` 確認恰好差那一行，沒有差異代表沒找到那一行，不要送出。

# GitLab

## 待決問題的操作

`problem-router:problem-router` 的 `pausing.md` 把待決問題寫在 tracker 上，這一節是它在 GitLab 上的做法。「本文」是 ticket 的描述 (description)，或 spec issue 的描述，`<n>` 是問題所在的那張 issue 的編號。GitLab 把 comment 叫 note。

那張 issue 所在的 project 用三個值指定：`<project 網址>` 是 project 首頁的網址，例如 `https://gitlab.example.com/group/project`，`<host>` 是其中的主機名稱，`<path>` 是主機後面的 `group/project`。每個指令都明確帶上 project，不讓 `glab` 從目前所在的目錄推，因為 tracker 分在好幾個 project、或在 submodule 外面執行時，推出來的是別的 project。`glab api` 在 git 目錄外面還會預設打 `gitlab.com`，所以也帶上 `--hostname`。主機用路徑查 project 回 404 時，`--placeholder` 的 `<path>` 改成 project 的數字 id。

`glab issue note` 的說明沒有寫它會印出新 note 的連結，所以連結不靠指令的輸出，而是每次讀回 note id 自己組。連結是 `<issue 網址>#note_<id>`，issue 網址由 `glab issue view <n> -R <project 網址> -F json | jq -r .web_url` 取得。這一版用到 `jq`，沒有的話先裝。

這一節的指令用到的暫存檔 (`question.md`、`body.md`、`body.new`、`comment.md`) 放在 `d=$(mktemp -d)` 建出來的資料夾，不放在目前所在的 worktree，因為留在那裡可能被之後的 `git add -A` 一起 commit。下面寫成 `$d/...`，每次執行指令時換成它的實際路徑，整件事做完用 `rm -rf` 刪掉那個資料夾。

**開問題 comment 並取得連結**：

```bash
glab issue note <n> -R <project 網址> < $d/question.md
glab api --hostname <host> --placeholder project=<path> "projects/:project/issues/<n>/notes?sort=desc&order_by=created_at&activity_filter=only_comments&per_page=1" | jq '.[0] | {id, body}'
```

第二行取回最新的一則 note，確認 `body` 是剛寫的問題，`id` 就是 note id。問題文字裡以 `/` 開頭的行會被 GitLab 當成 quick action 執行並從 note 拿掉，所以問題不要這樣開頭。

**在本文的〈待決問題〉節加一行**：

```bash
glab issue view <n> -R <project 網址> -F json | jq -r '.description // ""' > $d/body.md
# 編輯 $d/body.md，見下面的規則
glab issue update <n> -R <project 網址> --description-file $d/body.md
```

- `<k>` 是這張 issue 的〈待決問題〉裡最大的編號加一，還沒有任何一行時是 1
- 本文還沒有 `## 待決問題` 標題 (程式碼區塊裡的不算) 時，在本文最後加一個空行、`## 待決問題`、一個空行，再接新的一行
- 已經有標題時，把新的一行放在那一節最後一個 checklist 行的後面，不動其他任何字

**在 comment 後面寫答案**：修改 note 是整個 body 一起換，所以先讀回原本的問題，把答案接在後面，再整個寫回去。

```bash
id=<note id>
glab api --hostname <host> --placeholder project=<path> projects/:project/issues/<n>/notes/$id | jq -r .body > $d/comment.md
cat >> $d/comment.md <<'EOF'

---

<決定與理由>
EOF
glab api --hostname <host> --placeholder project=<path> -X PUT projects/:project/issues/<n>/notes/$id -F body=@$d/comment.md
```

`---` 前面要留一個空行，不然上一行文字會被當成標題。寫完讀回 `.body`，確認開頭還是原本的問題。

**把那一行打勾**：只換 `## 待決問題` 這一節裡那一個 `Q<k>` 的那一行，本文其他沒打勾的行維持原樣，包括程式碼區塊裡拿來示範格式的 `- [ ] Q<k> ` 行。

```bash
glab issue view <n> -R <project 網址> -F json | jq -r '.description // ""' > $d/body.md
awk '/^```/{f=!f} !f && /^## /{s=($0 ~ /^## 待決問題\r?$/)} s && !f && index($0,"- [ ] Q<k> ")==1{sub(/^- \[ \] /,"- [x] ")} 1' $d/body.md > $d/body.new
glab issue update <n> -R <project 網址> --description-file $d/body.new
```

由新的一題接手時，同一行還要註明，把大括號裡的 `sub(...)` 換成 `{sub(/^- \[ \] /,"- [x] "); sub(/\r?$/," (由 Q<m> 接手)&")}`。送出前用 `diff $d/body.md $d/body.new` 確認恰好差那一行，沒有差異代表沒找到那一行，不要送出。

# Local Markdown

## 待決問題的操作

`problem-router:problem-router` 的 `pausing.md` 把待決問題寫在 tracker 上，這一節是它在本地 markdown 上的做法。issue 檔的位置、欄位與 comment 的寫法見這份檔案前面的各節。「本文」是 issue 檔在欄位之後、`## Comments` 之前的部分，spec issue 也一樣。問題與答案都寫在同一個檔案裡，所以連結是這個檔案內的錨點。改完照〈寫在哪條 branch〉commit。

每個問題在檔案最後的 `## Comments` 底下各佔一個小節。錨點的寫法跟著〈欄位〉選的那一種：

- **一般 markdown**：錨點用 `<a id="q<k>"></a>` 明寫，不從標題推算，因為標題有中文或標點時，各種 markdown 預覽產生的錨點不一樣。這一行要緊貼在 `### Q<k>` 標題的上方

  ```markdown
  <a id="q<k>"></a>
  ### Q<k> <問題標題>

  <問題內容>
  ```

- **Obsidian**：Obsidian 不認得 `<a id>`，只連得到標題，所以標題只寫 `### Q<k>`，問題標題放在下一行，標題文字就不會因為改了問題標題而讓連結失效

  ```markdown
  ### Q<k>

  **<問題標題>**

  <問題內容>
  ```

**開問題 comment 並取得連結**：檔案還沒有 `## Comments` 時，在最後加上這個標題。接著在它底下的最後面，照上面的樣子寫下新的小節。連結是一般 markdown 的 `#q<k>`、Obsidian 的 `#Q<k>`，不需要再取得別的東西。在檔案外 (ledger 的 `paused` 那一行、給使用者的待決問題清單、對話) 引用時加上檔案，一般 markdown 寫成 `docs/issues/<編號>-<標題>.md#q<k>`，Obsidian 寫成 `[[<編號>-<標題>#Q<k>]]`，因為只有錨點分不出是哪一個檔案的。

**在本文的〈待決問題〉節加一行**：一般 markdown 的這一行是 `- [ ] Q<k> [<問題標題>](#q<k>)`，Obsidian 是 `- [ ] Q<k> [[#Q<k>|<問題標題>]]`。

- `<k>` 是這個檔案的〈待決問題〉裡最大的編號加一，還沒有任何一行時是 1
- 檔案還沒有 `## 待決問題` 標題 (程式碼區塊裡的不算) 時，在 `## Comments` 的前面 (沒有 `## Comments` 就在檔案最後) 加一個空行、`## 待決問題`、一個空行，再接新的一行
- 已經有標題時，把新的一行放在那一節最後一個 checklist 行的後面，不動其他任何字

**在 comment 後面寫答案**：在那一題 `### Q<k>` 小節的最後接上，不動問題本身。小節的結尾是下一個 `### ` 標題之前 (一般 markdown 是那個標題上方的 `<a id=` 行之前，因為那一行要緊貼在標題上方，答案不能夾在中間)，後面沒有別的小節就到檔案結尾。

```markdown

---

<決定與理由>
```

`---` 前面要留一個空行，不然上一行文字會被當成標題。

**把那一行打勾**：只把 `## 待決問題` 這一節裡那一個 `Q<k>` 的 `- [ ]` 改成 `- [x]`，其他沒打勾的行維持原樣，包括程式碼區塊裡拿來示範格式的 `- [ ] Q<k> ` 行。由新的一題接手時，同一行最後加上 ` (由 Q<m> 接手)`。

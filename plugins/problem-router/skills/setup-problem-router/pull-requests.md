# PR 操作的範本

`problem-router:setup-problem-router` 的 Step 2 照這份檔案，把〈PR 的操作〉一節補進 `docs/agents/issue-tracker.md`。下面每個 `# <tracker>` 標題底下，從 `## PR 的操作` 到下一個 `# ` 標題之前 (或檔案結尾，程式碼區塊裡的 `#` 不算) 是完整的一節，原樣複製，不帶 `# <tracker>` 那一行。本地 markdown 的寫在 [local-tracker.md](local-tracker.md) 的〈操作〉，不用這份。其他 tracker 問使用者同樣這幾件事怎麼做，照同樣的結構寫成一節。

# GitHub

## PR 的操作

`problem-router:problem-router` 的 `acceptance.md` 靠這一節開 PR、讀回與更新本文、留言、看 merge 了沒有。`<owner>/<repo>` 是 branch 所在的 repo，`<n>` 是 PR 的編號，`$d` 是 `mktemp -d` 建出來的資料夾，用完刪掉。

```bash
git push -u origin <branch>
gh pr create -R <owner>/<repo> --base <長期主線> --head <branch> --title "<標題>" --body-file $d/pr.md   # 印出 PR 的連結
gh pr view <n> -R <owner>/<repo> --json body --jq .body
gh pr edit <n> -R <owner>/<repo> --body-file $d/pr.md        # 本文整份換掉
gh pr comment <n> -R <owner>/<repo> --body-file $d/comment.md   # 印出留言的連結
gh pr view <n> -R <owner>/<repo> --json comments --jq '.comments[] | .url, .body'   # 讀回每一則留言
gh pr view <n> -R <owner>/<repo> --json state,headRefOid --jq '.state, .headRefOid'   # 狀態與最後的 commit
```

# GitLab

## PR 的操作

`problem-router:problem-router` 的 `acceptance.md` 靠這一節開 PR (GitLab 叫 merge request)、讀回與更新描述、留言、看 merge 了沒有。`<project 網址>` 是 branch 所在 project 首頁的網址，`<n>` 是 merge request 的編號，`$d` 是 `mktemp -d` 建出來的資料夾，用完刪掉。

```bash
git push -u origin <branch>
glab mr create -R <project 網址> --source-branch <branch> --target-branch <長期主線> --title "<標題>" --description-file $d/pr.md --yes   # 印出連結
glab mr view <n> -R <project 網址> -F json | jq -r .description
glab mr update <n> -R <project 網址> --description-file $d/pr.md --yes   # 描述整份換掉
glab mr note create <n> -R <project 網址> --resolvable=false < $d/comment.md
glab mr view <n> -R <project 網址> --comments --per-page 100   # 讀回每一則留言
glab mr view <n> -R <project 網址> -F json | jq -r '.state, .sha'   # 狀態與最後的 commit
```

留言帶 `--resolvable=false`，因為 project 要求討論串都解決才能 merge 時，一般的留言會擋住 merge。

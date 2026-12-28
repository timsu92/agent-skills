# Issue tracker: GitHub

Issues and specs for this repo live as GitHub issues. Use the `gh` CLI for all operations.

## Conventions

- **Create an issue**: `gh issue create --title "..." --body "..."`. Use a heredoc for multi-line bodies.
- **Read an issue**: `gh issue view <number> --json number,title,body,labels,comments`.
- **List issues**: `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` with appropriate `--label` and `--state` filters.
- **Make an issue a sub-issue of a parent**: `gh issue create --parent <parent> ...`, or `gh issue edit <parent> --add-sub-issue <child>` afterwards (`gh` 2.94+). Older `gh`: `gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>` (database id, as in **Blocking** below). Without sub-issues, put `Part of #<parent>` at the top of the child body.
- **Comment on an issue**: `gh issue comment <number> --body "..."`
- **Apply / remove labels**: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Close**: `gh issue close <number> --comment "..."`

Infer the repo from `git remote -v`; `gh` does this automatically when run inside a clone.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Set to `yes` if this repo treats external PRs as feature requests; `/triage` reads this flag.)_

When set to `yes`, PRs run through the same labels and states as issues, using the `gh pr` equivalents:

- **Read a PR**: `gh pr view <number> --comments` and `gh pr diff <number>` for the diff.
- **List external PRs for triage**: `gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`.
- **Comment / label / close**: `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub shares one number space across issues and PRs, so a bare `#42` may be either: resolve with `gh pr view 42` and fall back to `gh issue view 42`.

## When a skill says "publish to the issue tracker"

Create a GitHub issue.

## When a skill says "fetch the relevant ticket"

Read it as in **Read an issue** above.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single issue with **child** issues as tickets.

- **Map**: a single issue labelled `wayfinder:map`, holding the Notes / Decisions-so-far / Fog body. `gh issue create --label wayfinder:map`.
- **Child ticket**: an issue linked to the map as a GitHub sub-issue (see **Make an issue a sub-issue of a parent**). Where sub-issues aren't enabled, add the child to a task list in the map body and put `Part of #<map>` at the top of the child body. Labels: `wayfinder:<type>` (`research`/`prototype`/`grilling`/`task`). Once claimed, the ticket is assigned to the driving dev.
- **Blocking**: GitHub's **native issue dependencies**, the canonical, UI-visible representation. Add an edge with `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`, where `<blocker-db-id>` is the blocker's numeric **database id** (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _not_ the `#number` or `node_id`). GitHub reports `issue_dependencies_summary.blocked_by` (open blockers only, the live gate). Where dependencies aren't available, fall back to a `Blocked by: #<n>, #<n>` line at the top of the child body. A ticket is unblocked when every blocker is closed.
- **Frontier query**: list the map's open children (`gh issue list --state open`, scoped to the map's sub-issues / task list), drop any with an open blocker (`issue_dependencies_summary.blocked_by > 0`, or an open issue in the `Blocked by` line) or an assignee; first in map order wins.
- **Claim**: `gh issue edit <n> --add-assignee @me`, the session's first write.
- **Resolve**: `gh issue comment <n> --body "<answer>"`, then `gh issue close <n>`, then append a context pointer (gist + link) to the map's Decisions-so-far.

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

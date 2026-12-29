---
name: tmux
description: Drives an interactive terminal program through a private tmux server, sending text and keys, reading its screen, waiting for it, and cleaning up without touching the user's own tmux. Use when a task needs a program that only works interactively, such as a TUI, a REPL, a menu that asks questions, or another Claude Code session.
---

# tmux

用 tmux 給互動式的程式一個終端機，agent 從外面送文字與按鍵、讀畫面、等它跑完。使用者自己可能也在用 tmux，所以整個過程只碰**自己開的 server**，從開到關都一樣。

## 1. 開自己的 server

每次都取一個新的 server 名字，先讓 server 設好程式結束後留住畫面，再用它開 session，並記下 socket 檔的路徑：

```bash
sock=agent-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')
t() { env -u TMUX tmux -L "$sock" -f /dev/null "$@"; }
t start-server \; set-option -g remain-on-exit on \; \
  new-session -d -s main -x 200 -y 50 -c <工作目錄> '<要跑的指令>'
sock_path=$(t display-message -p '#{socket_path}')
```

- **`-L <名字>`**：另開一個 server，之後的指令包括 `kill-server` 都只作用在它上面
- **`-f /dev/null`**：不讀使用者的 `~/.tmux.conf`，按鍵綁定與 escape-time 這類設定才不會改變送出去的東西
- **`env -u TMUX`**：在使用者的 tmux 裡下指令時 `$TMUX` 有值，拿掉它，讓這些指令跟在 tmux 外面下的一樣
- **`remain-on-exit on`**：程式結束後 pane 與畫面留著。不設的話，程式一啟動就結束時 session 馬上消失，最後一個 session 沒了 server 也跟著結束，畫面與 `sock_path` 都拿不到。這個選項要在 `new-session` 之前設好，所以用 `\;` 把 `start-server`、`set-option` 與 `new-session` 串在同一次 tmux 呼叫裡
- **`-x`、`-y`**：畫面夠寬，程式的輸出比較少被折行，讀起來比較準
- **`<工作目錄>`**：裡面的 `#` 寫成 `##`，結尾的 `;` 寫成 `\;`，因為 tmux 會展開 `#` 開頭的代號、吃掉結尾的 `;`。代號展開後找不到那個資料夾時不會報錯，程式改從別的地方開始
- **`sock_path`**：`kill-server` 之後 socket 檔還會留著，第 6 步要靠這個路徑刪掉

agent 每次下指令多半是一個新的 shell，所以 `sock`、`sock_path` 與 `t` 不會留到下一次。把 `sock` 與 `sock_path` 的值寫進檔案或記在對話裡，每次指令開頭重新定義 `t`。

**判準**：`t has-session -t main` 成功，`sock` 與 `sock_path` 都記下了。

## 2. 每個指令都指定目標

`send-keys`、`capture-pane` 這類指令都寫 `-t <session>:<window>.<pane>`，例如 `-t main:0.0`。只寫 session 時打到的是當下作用中的 pane，開了第二個 pane 之後就會打錯地方。

## 3. 送文字與按鍵

文字與按鍵分開送，文字一次、按鍵一次：

```bash
t send-keys -t main:0.0 -l -- '要打的字'
t send-keys -t main:0.0 Enter
```

- **文字加 `-l`**：照字面送出，裡面的 `C-c`、`Enter`、`$HOME`、中文都原樣到達，不會被當成按鍵名稱
- **文字前面加 `--`**：`-` 開頭的文字 (例如 `-y`) 才不會被當成參數
- **按鍵不加 `-l`**：`Enter`、`Escape`、`C-c`、`BSpace`、`Tab`，以及方向鍵 `Up`、`Down`、`Left`、`Right`
- **結尾是 `;` 的文字寫成 `\;`**：tmux 把參數結尾的 `;` 當成自己的指令分隔符號吃掉，加了 `-l` 也一樣，所以 `'ab;'` 只會送出 `ab`，`'ab\;'` 才送出 `ab;`

選單這類畫面通常用方向鍵移動、`Enter` 確定。送之前先讀一次畫面 (第 4 步)，確定游標停在哪一項。

## 4. 讀畫面

```bash
t capture-pane -p -J -t main:0.0
```

- **`-p`**：印到標準輸出
- **`-J`**：把被畫面寬度折行的長行接回一行，要拿畫面比對字串時都加上
- **`-S -<行數>`**：連同捲出畫面的歷史一起印，例如 `-S -200`

畫面是程式最後畫出來的樣子，會被重畫、會被後來的字蓋掉。程式有寫檔、寫 log 或留下 transcript 時，要完整的內容就讀那些檔案，畫面拿來看程式現在停在哪裡。

## 5. 等它跑完

等的是一個**訊號**，也就是某個條件成立，而且一定要設上限：

```bash
ok=
for _ in $(seq 600); do
  if <條件>; then ok=1; break; fi
  sleep 1
done
[ -n "$ok" ] || { echo '等到上限仍未成立' >&2; exit 1; }
```

`<條件>` 有兩種寫法，檔案與畫面：

- **檔案**：`[ -s <檔案> ]`，或行數比開始等之前多，例如 `[ "$(wc -l < <檔案>)" -gt <原本的行數> ]`
- **畫面**：`t capture-pane -p -J -t main:0.0 | grep -q '<出現就代表跑完的字>'`

- **訊號優先用檔案**：程式自己寫的檔案、它的 hook 寫的檔案，比畫面上的字可靠，因為畫面會被重畫
- **程式自己結束也是一種結束**：用 `t display-message -p -t main:0.0 '#{pane_dead}'` 判斷，是 `1` 就是程式已經結束。結束碼看 `#{pane_dead_status}`，而 tmux 偶爾不回報，這時它會一直是空的，所以空的時候當成不知道，改看程式的輸出或它寫的檔案。結束後 tmux 通常會在畫面最後一行畫出 `Pane is dead`，結束前的輸出因此被推進歷史，要用 `-S -<行數>` 讀 (第 4 步)
- **停下來等人也是一種結束**：程式顯示選單或問題、在等輸入時不會再有輸出，條件要把這種畫面一起算進去，不然會一直等到上限
- **交給 harness 等**：harness 有背景等待或監看工具 (例如 Claude Code 的 Monitor) 時，把整個迴圈交給它，條件成立才回來。定時自己去讀一次畫面會晚好幾分鐘才發現程式早就停了

**判準**：迴圈因為條件成立而結束。因為到了上限而結束時，先讀畫面看程式停在哪裡，再決定要等更久還是處理它卡住的地方。

## 6. 收尾

```bash
t kill-server
rm -f "${sock_path:?}"
```

`kill-server` 只關掉 `-L` 指定的那個 server，socket 檔則留在原處，所以照第 1 步記下的路徑刪掉。`${sock_path:?}` 讓變數是空的時候 shell 直接報錯，不會變成刪別的東西。

**判準**：`t has-session -t main` 失敗，`sock_path` 指的檔案不存在。

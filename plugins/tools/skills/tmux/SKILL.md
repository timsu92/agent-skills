---
name: tmux
description: Drives an interactive terminal program through tmux, on a private server the agent operates alone without touching the user's tmux, in a new window of the user's current tmux session for what the user has to see or type, or in a separate tmux session for a Claude Code the user looks after themselves. Use when a task needs a program that only works interactively, such as a TUI, a REPL, a menu that asks questions, or another Claude Code session, when the user asks for a window to watch or type in, such as to log in themselves, or when they ask for a Claude Code that they will talk to.
---

# tmux

用 tmux 給互動式的程式一個終端機，agent 從外面送文字與按鍵、讀畫面、等它跑完。

## 先選開在哪裡：預設是自己的 server

使用者自己可能也在用 tmux，所以先決定要不要用到他的：

- **自己的 server** (第 1 到 6 節)：agent 自己操作的程式，使用者不用看。其他情況都用這個，拿不準時也是
- **使用者的 tmux** (最後一節)：使用者要看得到、要能自己打字或要他自己操作的，例如登入，或他要你開一個他看的視窗
- **使用者的 tmux 裡另一個 session** (最後一節的〈他要自己顧的 Claude Code 開在獨立的 session〉)：他要你開、之後由他直接跟它說話的 Claude Code。登入這類做完就結束的事仍然開 window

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

`send-keys`、`capture-pane` 這類指令都寫 `-t <目標>`。自己的 server 寫 `<session>:<window>.<pane>`，例如 `-t main:0.0`，因為只寫 session 時打到的是當下作用中的 pane，開了第二個 pane 之後就會打錯地方。使用者的 tmux 寫 `-t "${pane:?}"`，`pane` 是最後一節記下的 pane 編號。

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
- **畫面**：`t capture-pane -p -J -t main:0.0 | grep -qF -- '<出現就代表跑完的字>'`

- **訊號優先用檔案**：程式自己寫的檔案、它的 hook 寫的檔案，比畫面上的字可靠，因為畫面會被重畫
- **程式自己結束也是一種結束**：用 `t display-message -p -t main:0.0 '#{pane_dead}'` 判斷，是 `1` 就是程式已經結束。結束碼看 `#{pane_dead_status}`，而 tmux 偶爾不回報，這時它會一直是空的，所以空的時候當成不知道，改看程式的輸出或它寫的檔案。結束後 tmux 通常會在畫面最後一行畫出 `Pane is dead`，結束前的輸出因此被推進歷史，要用 `-S -<行數>` 讀 (第 4 步)
- **停下來等人也是一種結束**：程式顯示選單或問題、在等輸入時不會再有輸出，條件要把這種畫面一起算進去，不然會一直等到上限
- **交給 harness 等**：harness 有背景等待或監看工具 (例如 Claude Code 的 Monitor) 時，把整個迴圈交給它，條件成立才回來。沒有這種工具時，迴圈的次數設在前景指令的時間上限 (例如 Claude Code 的 Bash) 以內。定時自己去讀一次畫面會晚好幾分鐘才發現程式早就停了

**判準**：迴圈因為條件成立而結束。因為到了上限而結束時，先讀畫面看程式停在哪裡，再決定要等更久還是處理它卡住的地方。

## 6. 收尾：關掉自己的 server

```bash
t kill-server
rm -f "${sock_path:?}"
```

`kill-server` 只關掉 `-L` 指定的那個 server，socket 檔則留在原處，所以照第 1 步記下的路徑刪掉。`${sock_path:?}` 讓變數是空的時候 shell 直接報錯，不會變成刪別的東西。

**判準**：`t has-session -t main` 失敗，`sock_path` 指的檔案不存在。

## 使用者要看或要操作時：在他的 tmux 開新的 window

他要自己顧的 Claude Code 不開 window，照本節最後一小節。這裡不用 `t`，指令直接下給 tmux，它連到 `$TMUX` 指的 server，也就是使用者正在用的那一個。第 2 到 5 節照做，`t` 換成 tmux，`main:0.0` 換成 `"${pane:?}"`，也就是下面記下的 pane 編號。`:?` 讓 `pane` 沒設好時指令直接報錯，因為 tmux 把空的目標當成你自己的 pane。第 1 節與第 6 節不做，因為在他的 server 上只開自己的 window、操作它、關掉它，他的選項與其他 pane 都照原樣。

### 先確認自己在他的 tmux 裡

```bash
[ -n "${TMUX:-}" ] && tmux list-panes -a -F '#{pane_id}' | grep -qxF "${TMUX_PANE:-}"
```

不成立 (`$TMUX` 沒有值、server 已經不在，或 agent 自己的 pane 已經關掉) 就沒有他看得到的地方可以開。照實告訴他，再看事情由誰做：

- **要他自己操作的** (例如登入)：給他指令，請他在自己的終端機執行
- **agent 做得完的**：照第 1 節開自己的 server，並說明他看不到那個畫面

### 開在 agent 所在的 session，不換掉他正在看的畫面

```bash
mine=$(tmux new-window -d -n <名字> -c <工作目錄> -P -F '#{pane_id} #{pane_pid}')
pane=${mine% *}
```

- **開在哪個 session**：tmux 從 `$TMUX_PANE` 認出 agent 的 pane 現在在哪個 session，開在那裡，也就是他跟你說話的地方，不用加 `-t`
- **`-d`**：他正在看的 window 不會換掉
- **`-n <名字>`**：看得出在做什麼，例如 `gh-login`
- **名字與工作目錄**：`#` 與結尾的 `;` 照第 1 節 `<工作目錄>` 的寫法
- **`mine`**：pane 編號加上裡面 shell 的 PID。之後都用 `"${pane:?}"` 指定，因為他可能改名或搬動 window。把 `mine` 的值記在對話裡，每次指令開頭重新設定 `mine` 與 `pane`，用到下面 `ready` 的指令也重新定義它

開好之後隔了一陣子才回頭讀、送、關它時 (例如等完之後、他回話之後)，先確認它還在、還是自己開的那一個：

```bash
tmux list-panes -a -F '#{pane_id} #{pane_pid}' | grep -qxF "$mine"
```

不成立代表他關掉了，或 tmux 重開過、同一個編號已經是別的 pane，這時不對它做任何事，告訴他 window 不在了。他可能是故意關掉的，所以要重開或重跑先問他。`display-message` 判斷不出來，因為 pane 不存在時它照樣成功，只印出空字串。

### shell 就緒才打字

window 剛開時 shell 還在跑啟動檔，這時送的字會掉，或被啟動時問的問題吃掉。先定義 `ready`，它成立代表這個 window 的 shell 自己在前景等人打字，它正在跑的腳本、在裡面又開的一層 shell 都不算：

```bash
ready() {
  case $(ps -o stat= -p "${mine#* }"):$(tmux display-message -p -t "${pane:?}" '#{pane_current_command}'):$({ stty -a <"$(tmux display-message -p -t "${pane:?}" '#{pane_tty}')"; } 2>/dev/null) in
    *+*:zsh:*[[:space:]]inlcr* | *+*:bash:*-icrnl*) ;;
    *) return 1 ;;
  esac
}
```

照第 5 節的迴圈等下面的條件，也就是 shell 就緒了或 window 不在了，上限改成 60 次：

```bash
ready || ! tmux list-panes -a -F '#{pane_id} #{pane_pid}' | grep -qxF "$mine"
```

迴圈結束後先跑一次上面確認它還在的那一行：

- **不成立**：window 在就緒前就被關掉了，照〈開在 agent 所在的 session〉最後那一段告訴他
- **`ready` 成立**：讀一次畫面，最後一個非空白行是 shell 的提示字元就照下一節確認、送指令，不是的話 (例如停在啟動檔問的問題上) 照下一點。要等它結束的指令，先照〈程式結束看它寫的檔案〉接上寫結束碼的那一段再送
- **到上限還不成立** (啟動很慢、啟動檔在問問題，或 shell 不是 zsh 或 bash)：不送任何按鍵，告訴他 window 在哪裡、畫面停在什麼、要打哪個指令，由他處理

### 每次送東西之前先確認他沒在用，第一次也是

一段文字和它後面的 `Enter` 算一次，兩者之間不用再確認。

```bash
tmux list-panes -a -F '#{pane_id} #{pane_pid}' | grep -qxF "$mine" &&
  tmux display-message -p -t "${pane:?}" '#{window_active_clients} #{window_panes} #{pane_in_mode}'
```

三個數字是正在看這個 window 的 client 數、window 裡的 pane 數、pane 是否在複製模式。沒印出東西代表 window 不在了。下面都成立才送：

- 後兩個數字是 `1 0`
- 畫面停在你預期的地方，提示字元或問題後面沒有別人打的字
- 他自己操作的程式 (例如登入) 已經跑起來之後，第一個數字要是 `0`。其他時候，也就是第一道指令，以及他要看你操作的程式，有人在看也照送

不能送就改成告訴他要打什麼。只有他要看你操作而第三個數字不是 `0` 時先等，因為他只是在捲畫面。照第 5 節的迴圈等下面的條件，上限 60 次，成立就從這一節開頭重新確認，到上限才告訴他要打什麼：

```bash
! tmux display-message -p -t "${pane:?}" '#{pane_in_mode}' | grep -q '[1-9]'
```

### 告訴他 window 在哪裡，切不切過去由他決定

指令一送出就告訴他，之後才開始等，他才來得及切過去看。

```bash
tmux display-message -p -t "${pane:?}" 'session #{session_name}，window #{window_index}:#{window_name}，attach 的 client: #{session_attached}，socket: #{socket_path}'
```

照它印出的名字與索引告訴他，因為他的設定可能改過名字、索引不一定從 0 開始。切換用他自己的按鍵，所以不寫按鍵組合 (prefix 可能改過)。client 是 `0` 代表現在沒有人在看這個 session，附上 `tmux -S <socket 路徑> attach -t <session>`。

他要看你操作而只有一道指令時，不用等他切過去，因為晚一點去也能往上捲著看。之後還有東西要送時，同時說你會在裡面打字，接著等到有人在看這個 window 才送下一步。只等這一次，照第 5 節的迴圈等下面的條件，上限 60 次，到上限就照樣送：

```bash
[ "$(tmux display-message -p -t "${pane:?}" '#{window_active_clients}')" != 0 ]
```

### 程式結束看它寫的檔案，`pane_dead` 看不出來

程式是在 shell 裡跑的，所以它結束時第 5 節的 `pane_dead` 仍是 `0`。要等它結束，先用 `mktemp` 開一個空檔，路徑跟 `mine` 一起記在對話裡，送出的指令後面接 `; echo $? >| <檔案>`。`<檔案>` 寫實際的路徑，整段照第 3 節用單引號送，因為在雙引號裡 `$?` 會先被你自己的 shell 換掉，檔案裡就不是那個程式的結束碼。送出後先 `sleep 1`，因為 shell 還沒開始跑指令時 `ready` 就成立。接著照第 5 節的迴圈等下面的條件，也就是檔案寫好了、window 不在了，或 shell 回到提示字元。程式會停下來問你時，那個畫面也用 `||` 接上：

```bash
[ -s <檔案> ] || ! tmux list-panes -a -F '#{pane_id} #{pane_pid}' | grep -qxF "$mine" || ready
```

迴圈因為這三個條件結束時，先看檔案與 window 還在不在，再讀畫面。畫面只看這次送出的指令之後印的，因為先前的訊息可能還留在上面。

- **檔案有內容**：裡面是結束碼，讀完就刪掉這個檔案。寫的是 148 (macOS 是 146)，而且 shell 印了暫停訊息 (bash 的 `Stopped`、zsh 的 `suspended`) 時，是他按了 Ctrl+Z，程式只是暫停
- **window 不在了**：他關掉了，照〈開在 agent 所在的 session〉最後那一段告訴他
- **檔案是空的，停在 shell 的提示字元**：指令被中斷了，例如他按了 Ctrl+C。但是 shell 印了寫不進那個檔案的錯誤 (例如 `write error`、`no such file or directory`) 時，指令其實跑完了，只是結束碼沒有記到。照畫面上的輸出回報並說明這一點，不為了拿結束碼重跑
- **檔案是空的，停在 `>` 或 `quote>`**：引號沒收好，指令還沒開始跑。送 `C-c` 取消，再送對的
- **檔案是空的，停在別的問題上**：shell 自己在問 (例如函式裡的 `read -e`)，還沒跑完。把條件最後的 `ready` 換成下面這一段再等，它在畫面最後一行不再是那個問題時成立，所以有人回答或按 Ctrl+C 取消都等得到：

```bash
{ ready && ! tmux capture-pane -p -J -t "${pane:?}" | grep -v '^ *$' | tail -n 1 | grep -qF -- '<問題的字>'; }
```

### 收尾只關自己開的那個 pane

這個 window 是開給他用的，所以預設留著，做完告訴他可以關了。他要你關才關：

```bash
tmux list-panes -a -F '#{pane_id} #{pane_pid}' | grep -qxF "$mine" && tmux kill-pane -t "${pane:?}"
```

他當下叫你關就直接關。他先前交代「跑完就關」時，結束時他正在看是預期中的事，看得出他在裡面動手才留著並告訴他：送東西前看的那三個數字裡，第二個不是 `1` (他分割了 window)、第三個不是 `0` (他在捲畫面)、畫面上有別人打的東西，或 `ready` 不成立 (有程式還在跑)。用 `kill-pane` 而不是 `kill-window`，因為他可能把這個 pane 併進自己的 window，或在旁邊分割出他的 pane，`kill-window` 會把那些一起關掉。

**判準**：`mine` 那一行不在 `list-panes` 裡，或已經告訴他 window 留著。

### 他要自己顧的 Claude Code 開在獨立的 session

你所在的 session 裡的 window 是你在管的，他自己顧的混在裡面時，分不出哪一個歸誰。

有 `problem-router:problem-router` 這支 skill 時，第一則指示寫進 `mktemp` 開的檔案，執行它的 `SKILL.md` 旁邊那支腳本，把印出的 `attach:` 指令原樣給他：

```bash
bash <problem-router 的 SKILL.md 所在目錄>/open-owner.sh --own-session <名字> <工作目錄> <指示的檔案>
```

沒有這支 skill 時照本節其他小節做，只有開的指令與告訴他怎麼過去的指令不同。開的指令換成下面這一段。名字只用字母、數字與 `-`，因為別的字元 tmux 可能改掉或當成別的意思，而同名的 session 已經存在時指令失敗，換一個名字。`<工作目錄>` 照第 1 節的寫法。`destroy-unattached` 在同一次呼叫裡關掉，因為他的設定開著它時，沒人接上的 session 會馬上消失：

```bash
mine=$(tmux new-session -d -s <名字> -c <工作目錄> -P -F '#{pane_id} #{pane_pid}' \; set-option -t '=<名字>:' destroy-unattached off)
pane=${mine% *}
```

告訴他怎麼過去的指令是 `tmux a -t '=<名字>'`。socket 路徑取 `${TMUX%,*,*}`，不用 `#{socket_path}`，因為 tmux 印出來時會在某些 `$` 前加反斜線。它不是 `/tmp/tmux-<uid>/default`，或你的環境設了 `TMUX_TMPDIR` 時，他的指令要指到同一個 server，寫成 `tmux -S '<socket 路徑>' a -t '=<名字>'`

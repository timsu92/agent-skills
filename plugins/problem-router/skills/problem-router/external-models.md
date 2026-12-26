# 外部模型

需要 Claude 以外的模型回答一個問題時，派 `problem-router:external-model` 這個 agent。它把問題檔原樣交給外部模型、等到結束、把回答一字不差存成檔案，再回報狀態與路徑。同一時間可以派好幾個，每一個給不同的回答檔。

## 派工

先把問題寫成檔案，跟回答檔一起放在不會被 commit 的地方，例如 scratchpad。外部模型看不到這個對話，也讀不到 tracker，只讀得到機器上的檔案，所以問題檔要自己說得完整：要它回答什麼、去讀哪些檔案 (issue 先存成檔案)、用什麼語言與格式回答。

派 `problem-router:external-model` 時在指示裡給這幾項，路徑都寫絕對路徑：

```text
工具：codex
模式：answer
資料夾：<外部模型在哪個資料夾裡工作，通常是 repo 或 worktree 的根目錄>
問題檔：<路徑>
回答檔：<路徑>
```

要換型號或思考程度時再加 `型號：<名稱>`、`思考程度：<程度>`，只對這一次有效。

- **工具**：目前只有 `codex`，`gemini` 還不能用
- **模式**：`answer` 只回答，外部模型讀得到檔案但改不到任何檔案。`write` 是在指定的資料夾裡寫檔，還不能用

## 等第二則通知

這個 agent 自己也在等背景的指令，所以你會先收到一則說它在等待的通知，那不是結果。繼續做別的事，等帶著狀態的第二則。一次最久 50 分鐘。

## 狀態

狀態是回報的第一行：

| 狀態 | 意思 | 你做什麼 |
|---|---|---|
| `ok` | 回答在回答檔裡 | 讀回答檔。它是另一個模型的意見，照平常查證過才採用 |
| `skipped not-installed`、`skipped not-logged-in` | 這台機器沒有裝這個工具，或沒有登入 | 略過，這個 session 不再派 |
| `skipped inside-codex` | 你自己就跑在 Codex 裡 | 略過，這個 session 不再派 |
| `blocked no-sandbox` | Codex 的沙箱在這台機器起不來，而沒有沙箱就擋不住它改檔案，所以沒有跑 | 略過，這個 session 不再派 |
| `skipped rate-limited`、`skipped timeout`、`skipped error` | 這一次額度用完、太久沒回或跑失敗 | 略過，下次需要時照常派 |
| `blocked unsupported-tool`、`blocked unsupported-mode` | 這個工具或模式還不能用 | 換成上面寫著能用的 |
| `failed` | 參數或型號設定檔寫錯，外部模型沒有跑 | 參數錯就照附上的訊息改正再派一次。設定檔錯就把訊息轉告使用者，那個檔案由使用者改，這一次略過 |

**略過**是當作沒有外部意見，繼續往下做，不停下來問使用者。使用者指名要問外部模型時，在回覆裡說一聲這次沒有問到與原因。

額度用完而且很快就重置時，腳本會自己等到重置再問一次，所以 `rate-limited` 是已經等過或不值得等的結果。

回答檔只有在 `ok` 時才存在，上一次留下的在開跑時就刪掉了。所以忘了結果 (例如對話被壓縮)，或通知說它的報告沒有送到時，檔案在就是 `ok`，不在就是還在跑或沒有回答，用 SendMessage 問那個 agent。

## 型號設定

使用者把常用的型號與思考程度寫在 `~/.config/problem-router/external-models.json` (有設 `XDG_CONFIG_HOME` 時在那底下)，你只在使用者要求時才改它。每一項都可以省略，省略的用腳本的預設，也就是 Codex 用 GPT Astra 與 `high`。`gemini` 的寫法跟 `codex` 一樣：

```json
{
  "codex": {"model": "gpt-6.3-astra", "effort": "high"}
}
```

派工時指定的優先於這個檔案。Codex 有哪些型號、各支援哪些思考程度，用 `codex debug models` 查。

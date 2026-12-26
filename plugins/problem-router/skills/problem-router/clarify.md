# 釐清層：查得到、跑得出來的自己做，只有決策問使用者

新的需求照下面六步走。要好幾份 spec 或還看不到終點的，改走〈`/mattpocock-skills:wayfinder`〉。

## 1. 需求很短、做得好不好要內行人才看得出來時，先用 `pstack:sharpen` 改寫

需求已經夠具體就跳過。改寫後的需求不另外停下來給使用者確認，後面幾步直接照它做，到第 4 步再一起給使用者看，並標出哪幾項是改寫時加上的，使用者才知道可以拿掉。

使用者的描述可以指好幾種不同的問題時，先做〈使用者卡在概念時，先停下來弄懂再問〉的 `pstack:reframe`，再回到這裡。

## 2. 用 `pstack:how` 讀懂這次會動到的部分

問它現在的行為在哪裡決定、資料怎麼流過去、誰在呼叫、改了會影響誰。這次要做的東西跟現有的程式完全無關時才跳過。

## 3. 文件沒寫原因、或寫的跟程式對不上時，用 `pstack:why` 翻歷史

文件指 ADR、manual 與程式碼註解。問它當初為什麼這樣做、放棄過什麼做法。

**完成判準**：說得出現在的行為在哪裡決定、改了會影響誰。每個文件與程式對不上的地方，都查到了原因，或確定紀錄裡沒有寫。

## 4. 請使用者打 `/mattpocock-skills:grill-with-docs`，把決策問完

先用幾句話說出改寫後的需求，以及讀到的、會影響決策的事，再給這一行，然後停下來等：

```
/mattpocock-skills:grill-with-docs <需求，一兩句>。照 problem-router 的 clarify.md 第 4 步：查得到或跑得出來的事不要問我，只有要等那個答案的問題先留著，其他照問，要什麼樣子的問題先做 demo 給我挑，問完接著做第 5 步
```

讀完之後一個要使用者決定的問題都沒有，就跳到第 5 步。

**完成判準**：每個決策都問過了，派出去查與跑的事實都回來了，使用者確認雙方的理解一致。

### 覆寫 `mattpocock-skills:grilling`：事實自己找，只有等它的題目才等

出每一題之前先想：換一個人來答，答案會不會不一樣？

- **不會，那是事實**：repo、文件或網路上查得到的就去查，寫一支小腳本跑得出來的就照〈prototype：跑過或看過才下結論〉去跑，不問使用者，也不問要不要查。只有使用者才知道的事實 (例如期限、會有誰用) 才問
- **會，那是決策**：產品方向、偏好與取捨。問使用者，附上建議答案與查到的事實
- **一題裡兩種都有**：拆開。例如「現在的存法夠不夠快」，先量出幾萬筆要多久，再拿這個數字問使用者能不能接受

很快就有答案的，自己先查完、跑完再出題。要等比較久的派 subagent 在背景做，只有答案要靠它的題目等，同一輪的其他題目照問，結果回來之後，等它的題目排進下一輪。

要花錢、會動到別人的系統，或做了收不回來的實驗，先問再跑。

### 使用者卡在概念時，先停下來弄懂再問

使用者接連在問名詞的意思，或前後的回答互相矛盾時，不出新的題目。說出看起來卡在哪個概念，建議先把它弄懂，使用者同意就挑一種做：

- **不懂現有的東西怎麼運作**：`pstack:teach`，它會自己用到 how 與 why。它要求用英文寫，這裡用使用者的語言
- **說不清楚自己要的是什麼，或描述可以指好幾種問題**：`pstack:reframe`，它教這件事在行內的說法，再用那些詞改寫需求

弄懂之後，先重問互相矛盾的那幾題，再接著問剩下的。

## 5. 談定的做法依賴的外部行為，每一個都實測過

列出談定的做法要靠別人的東西 (平台、函式庫、命令列工具、API) 怎麼反應才成立，一條一個假設，還沒親眼看過的都照〈prototype：跑過或看過才下結論〉跑一次。文件寫了、或印象中是這樣都不算看過，因為這種前提錯了，往往要到程式寫完才會發現。

- **結果推翻了談定的決策**：帶著結果重問受影響的那幾題，其他的不動
- **沒有辦法跑**，例如沒有帳號：寫明還沒測、為什麼、錯了會影響什麼，並告訴使用者

**完成判準**：每個假設都寫得出怎麼測的、看到什麼，或為什麼還沒測。

## 6. 挑尺寸，把結論帶進 spec 或 issue

照 [SKILL.md](SKILL.md)〈尺寸〉挑，需要 spec 的接 [spec-layer.md](spec-layer.md)。第 5 步的結果寫進 spec 的「依賴的外部行為」一節，沒有 spec 的寫進那張 issue。

## prototype：跑過或看過才下結論

| 題目問的是 | 做什麼 | 誰下結論 |
|---|---|---|
| 實際上會怎樣：系統行為、效能、時序、相容性 | 回答得了它的最小腳本，看真的輸出 | agent |
| 要什麼樣子：畫面、輸出的格式、操作的方式 | 兩三個差很多的版本，擺在一起比 | 使用者挑 |

做法照 pstack 的 `skills/poteto-mode/playbooks/prototype.md`。它是 `pstack:poteto-mode` 裡的一份檔案，不是獨立的 skill，所以只讀這一份，不用讀 poteto-mode 本身。跟原文不同的地方：

- **放在主 checkout 的 `.problem-router/prototypes/<主題>/`**：不 commit。資料夾照 [progress-file.md](progress-file.md)〈檔案都在主 checkout 的 `.problem-router/`，不進版控〉建
- **不寫測試**：成品的測試由實作它的 ticket 寫
- **截圖與操作用手上有的瀏覽器工具**：原文的 control skill 沒有裝。截不了圖就告訴使用者怎麼打開
- **結論帶回原本在問的那一題**：不接原文的 Feature 與 architect

**結論寫在受影響的 ticket、spec 或 ADR**：怎麼跑的、看到什麼、使用者挑了哪一個與為什麼、prototype 在哪個資料夾。prototype 之後會刪掉，而實作者只讀得到寫下來的。ticket 已經開了就寫成留言。spec 與 ticket 都還沒有時，先寫在那個資料夾的 `NOTES.md`，對話被壓縮之後才找得回來。

## ADR 被取代時，寫新的、刪掉舊的

先寫新的 ADR，在 Considered Options 寫上舊的做法與後來為什麼放棄，再刪掉舊的檔案，因為留著時讀到它的人會照過期的決定做，而全文在 git 裡找得到。先寫再刪，新的編號才不會跟舊的重複。

- **只有一部分被取代**：還有效的決定搬進新的 ADR，舊的一樣刪掉
- **指到舊 ADR 的地方**：manual、程式碼註解與其他 ADR 改指到新的，凍結的 ticket 與 spec 不改

## `/mattpocock-skills:wayfinder`

第一行畫 map，之後一張票一個 session，每次都打第二行。停下來給使用者用得到的那一行：

```
/mattpocock-skills:wayfinder <想做到什麼，一兩句>。照 problem-router 的 clarify.md〈`/mattpocock-skills:wayfinder`〉畫 map，查得到或跑得出來的事不要問我
/mattpocock-skills:wayfinder <map 的編號> <票的編號，沒有指定就拿掉>。照 problem-router 的 clarify.md〈`/mattpocock-skills:wayfinder`〉解這張票，答案也寫進 manual
```

照 skill 原文執行，加上以下幾條。map 與子票的標籤照 [SKILL.md](SKILL.md)〈種類標籤〉貼。

**grilling 與 prototype 照這份檔案做。** 畫 map 與 grilling 票的提問照第 4 步的覆寫。prototype 票原文叫的是 `mattpocock-skills:prototype`，這裡改照〈prototype：跑過或看過才下結論〉，結論寫在那張票的 resolution comment。

**Charting 時一併立 manual 骨架。** map 的 destination 就是這次要寫的 manual 範圍，所以在同一個 session 產出目錄結構與每章一段 introduction，內文留空。之後每張票收尾時往裡面填。骨架先立，manual 才會有敘事線，一票一票 bottom-up 填出來的東西會是散片。

**每張票收尾時寫 manual。** wayfinder 的解票流程最後一步是「post the answer as a resolution comment、close、append a context pointer to Decisions-so-far」。在同一個 session 多做兩件事：把答案寫進 manual 對應小節，夠格的決策 (難以逆轉、不解釋會被誤讀、有真實取捨，三項都要) 開一則 ADR。此時讀規範的 context 還熱，成本最低。

**骨架與每一段內文都照 [單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md) 寫。** 立骨架時對照單頁規則的〈擺放〉，以及可讀性規則的「標題層級」與「標題與內文」，填內文時兩份逐條對照全部，寫完照單頁規則跑一次 `check-links.py`。

**決策住在三個地方，各裝各的。** wayfinder 原文說「a decision lives in exactly one place, its ticket」，這裡刻意偏離：

| | 裝什麼 |
|---|---|
| ticket | 問題、當時的答案、**證據** (實測數字、規範引文、排除了什麼) |
| ADR | 決策本體與理由，1–3 句起，有穩定編號 |
| manual | top-down 敘事：這個元件怎麼運作、跟別的元件怎麼互動，取捨處引用 ADR |

ticket 的 resolution comment 主要連 ADR (精確、單一決策，一眼看完)，次要連 manual 章節。map 的 Decisions-so-far 那一行連 manual 章節。

**map 清空之後**，也就是沒有開著的票，〈Not yet specified〉也空了，替每一份 spec 做第 5 步，再接 [spec-layer.md](spec-layer.md) 寫 spec。

## `mattpocock-skills:research`

被 wayfinder 派出去，也可以單獨叫。它追 primary source：官方文件、規範原文、原始碼。

產物落在 manual，因為文獻調查的結論本來就是 manual 的 related work 與 method 素材。要跑起來才知道的用〈prototype：跑過或看過才下結論〉，兩者不混。

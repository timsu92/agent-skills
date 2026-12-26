# 釐清層：查得到、跑得出來的自己做，只有決策問使用者

新的需求照下面六步走。要好幾份 spec 或還看不到終點的，改走〈`/mattpocock-skills:wayfinder`〉。

## 1. 需求很短、做得好不好要內行人才看得出來時，先用 `pstack:sharpen` 改寫

它把需求改得更深而不是更大：內行人會多看什麼、從哪一份原始資料開始、用什麼方法、拿什麼證明結果是對的。後面幾步都照改寫後的需求做，等第 4 步再一起給使用者看，不另外停下來確認。需求已經夠具體就跳過。

使用者的描述可以指好幾種不同的問題時，先做〈使用者卡在概念時，先停下來弄懂再問〉的 `pstack:reframe`，再回到這裡。

## 2. 用 `pstack:how` 讀懂這次會動到的部分

問它現在的行為在哪裡決定、資料怎麼流過去、誰在呼叫、改了會影響誰。這次要做的東西跟現有的程式完全無關時才跳過。

## 3. 文件沒寫原因、或寫的跟程式對不上時，用 `pstack:why` 翻歷史

先看 ADR、manual 與程式碼註解，裡面沒有答案才翻。它從 commit 與 PR 的討論找出當初為什麼這樣做、放棄過什麼做法。

**完成判準**：說得出現在的行為在哪裡決定、改了會影響誰。每個文件與程式對不上的地方，都查到了原因，或確定紀錄裡沒有寫。

## 4. 請使用者打 `/mattpocock-skills:grill-with-docs`，把決策問完

先用幾句話說出改寫後的需求，以及讀到的、會影響決策的事，再給這一行，然後停下來等：

```
/mattpocock-skills:grill-with-docs <需求，一兩句>。照 problem-router 的 clarify.md 第 4 步：查得到或跑得出來的事不要問我，只有要等那個答案的問題先留著，其他照問，要什麼樣子的問題先做 demo 給我挑，問完接著做第 5 步
```

讀完之後一個要使用者決定的問題都沒有，就跳到第 5 步。

**完成判準**：每個決策都問過了，派出去查與跑的事實都回來了，使用者確認雙方的理解一致。

### 使用者卡在概念時，先停下來弄懂再問

使用者接連在問名詞的意思，或前後的回答互相矛盾時，不出新的題目。說出看起來卡在哪個概念，建議先把它弄懂，使用者同意就挑一種做：

- **不懂現有的東西怎麼運作**：`pstack:teach`，它會自己用到 how 與 why。它要求用英文寫，這裡用使用者的語言
- **說不清楚自己要的是什麼，或描述可以指好幾種問題**：`pstack:reframe`，它教這件事在行內的說法，再用那些詞改寫需求

弄懂之後，先重問互相矛盾的那幾題，再接著問剩下的。

## 5. 談定的做法依賴的外部行為，每一個都實測過

外部行為是別人的東西會怎麼反應，例如平台、函式庫、命令列工具、API 與作業系統。把談定的做法成立所需要的假設列出來，一條一個，還沒親眼看過的都照〈prototype：答案要跑或要看才知道時，做一個用完就丟的〉跑一次。文件寫了、或印象中是這樣，都還不算看過，因為這種前提錯了，往往要到程式寫完才會發現。

- **結果推翻了談定的決策**：帶著結果重問受影響的那幾題，其他的不動
- **沒有辦法跑**，例如沒有帳號：寫明還沒測、為什麼、錯了會影響什麼，並告訴使用者

**完成判準**：每個假設都寫得出怎麼測的、看到什麼，或為什麼還沒測。

## 6. 挑尺寸，把結論帶進 spec 或 issue

照 [SKILL.md](SKILL.md)〈尺寸〉挑，需要 spec 的接 [spec-layer.md](spec-layer.md)。第 5 步的結果寫進 spec 的「依賴的外部行為」一節，沒有 spec 的寫進那張 issue。

## prototype：答案要跑或要看才知道時，做一個用完就丟的

| 題目問的是 | 做什麼 | 誰下結論 |
|---|---|---|
| 實際上會怎樣：系統行為、效能、時序、相容性 | 回答得了它的最小腳本，看真的輸出 | agent |
| 要什麼樣子：畫面、輸出的格式、操作的方式 | 兩三個差很多的版本，擺在一起比 | 使用者挑 |

做法照 pstack 的 `skills/poteto-mode/playbooks/prototype.md`。它是 `pstack:poteto-mode` 裡的一份檔案，不是獨立的 skill，所以只讀這一份，不用讀 poteto-mode 本身。

## `/mattpocock-skills:wayfinder`

照 skill 原文執行，加上以下幾條。map 與子票的標籤照 [SKILL.md](SKILL.md)〈種類標籤〉貼。

**Charting 時一併立 manual 骨架。** map 的 destination 就是這次要寫的 manual 範圍，所以在同一個 session 產出目錄結構與每章一段 introduction，內文留空。之後每張票收尾時往裡面填。骨架先立，manual 才會有敘事線，一票一票 bottom-up 填出來的東西會是散片。

**每張票收尾時寫 manual。** wayfinder 的解票流程最後一步是「post the answer as a resolution comment、close、append a context pointer to Decisions-so-far」。在同一個 session 多做兩件事：把答案寫進 manual 對應小節，夠格的決策開一則 ADR。此時讀規範的 context 還熱，成本最低。

**骨架與每一段內文都照 [單頁規則](../linting-a-manual/page-rules.md) 與 [可讀性規則](../linting-a-manual/readability.md) 寫。** 立骨架時對照單頁規則的〈擺放〉，以及可讀性規則的「標題層級」與「標題與內文」，填內文時兩份逐條對照全部，寫完照單頁規則跑一次 `check-links.py`。

**決策住在三個地方，各裝各的。** wayfinder 原文說「a decision lives in exactly one place, its ticket」，這裡刻意偏離：

| | 裝什麼 |
|---|---|
| ticket | 問題、當時的答案、**證據**（實測數字、規範引文、排除了什麼） |
| ADR | 決策本體與理由，1–3 句起。有穩定編號，可被 superseded |
| manual | top-down 敘事：這個元件怎麼運作、跟別的元件怎麼互動，取捨處引用 ADR |

**ADR 被取代時，兩端都標。** 決策是被改掉的，不是被刪掉的，所以舊 ADR 留著、內容不動。只標新的一端，從舊 ADR 進來的讀者看不到它已過時。只標舊的一端，讀新 ADR 的人不知道改了什麼：

- 新 ADR 開頭寫「取代 ADR-NNNN 的〔哪一部分〕」，再寫一句「其餘不變」
- 舊 ADR 的 frontmatter 註記被誰取代、取代哪一部分。整則作廢才把 `status` 改成 `superseded`
- 範圍要寫到連帶作廢的段落：跟著被取代決定走的代價、推論、否決過的替代。只標決定本身，讀舊 ADR 的人會被留下的矛盾段落誤導

欄位名稱與措辭以該 repo 既有的 ADR 為準。沒有既有慣例時，可參考這個範例（不必照抄）：

```markdown
<!-- 0008（舊）-->
---
status: accepted
superseded_in_part_by: ADR-0013（「代價」裡安裝失敗時的處置；其餘不變）
---

<!-- 0013（新）-->
# 安裝失敗時由代理 UE 主動釋放

**取代 [ADR-0008](0008-xxx.md)「代價」裡「安裝失敗時不必回頭拆 session」那一條。**
ADR-0008 其餘的決定不變。
```

ticket 的 resolution comment 主要連 ADR（精確、單一決策，一眼看完），次要連 manual 章節。map 的 Decisions-so-far 那一行連 manual 章節。

**map 清空之後**照 wayfinder 原文接 `/mattpocock-skills:to-spec`，每份 spec 各自進 spec 層。

## `mattpocock-skills:research`

被 wayfinder 派出去，也可以單獨叫。它追 primary source：官方文件、規範原文、原始碼。

產物落在 manual，因為文獻調查的結論本來就是 manual 的 related work 與 method 素材。要跑起來才知道的用〈prototype：答案要跑或要看才知道時，做一個用完就丟的〉，兩者不混。

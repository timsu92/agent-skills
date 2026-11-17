# 釐清層：釐清要解決什麼

## `/mattpocock-skills:grill-with-docs`

wayfinder 以外的事都從這裡進來。全文一行：呼叫 `mattpocock-skills:grilling` 加 `mattpocock-skills:domain-modeling`。前者一輪問一整個 frontier，每題附建議答案。後者當場更新 `GLOSSARY.md`，並在決策通過三判準時提 ADR：難以逆轉、不解釋會被誤讀、有真實取捨。

`GLOSSARY.md` 只裝詞彙表。實作細節屬於 manual。

**結束條件**沿用 grilling 原文：frontier 清空，人確認雙方達成共識。這一刻就是人核准了描述，接著照 SKILL.md 的尺寸表分流。

## grilling 過程中的 spike、prototype、visual companion

grilling 原文把**事實**交給 agent 查，**決策**交給人。有些事實紙上推不出來，要跑起來才知道。某一題卡在這種事實上時，先判斷它是哪一種：

| 這題要的答案 | 做法 | 產物住在哪 |
|---|---|---|
| 實際上會怎樣：系統行為、效能數字、相容性 | spike | `docs/agents/workflow.md` 規定的 spike 位置，留重跑腳本與數據 |
| 設計感覺對不對：狀態模型、UI 長相 | `mattpocock-skills:prototype` | 照它原文，丟棄式 branch 加 issue 上的 pointer |

兩種都算「agent 在查的事實」，所以只有依賴它的題目等它，同一輪其他題目照問。結果帶回 grilling 再往下問。

**visual companion**：某一題用看的比用讀的好懂時（UI mockup、架構圖、兩個方向並排比較），讀 `superpowers:brainstorming` 目錄裡的 `visual-companion.md`，照它開瀏覽器展示。判準是它自己那一句：「would the user understand this better by seeing it than reading it?」只借這一份檔案，brainstorming 本身不進這條 pipeline。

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

產物落在 manual，因為文獻調查的結論本來就是 manual 的 related work 與 method 素材。spike 的位置留給**實測**（跑起來、量出來的東西），兩者不混。

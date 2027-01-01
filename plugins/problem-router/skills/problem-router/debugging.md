# 壞了、報錯、變慢

兩支 skill 各有一半，按階段各取。

`mattpocock-skills:diagnosing-bugs` 的重心是**建立可靠的紅燈訊號**；`superpowers:systematic-debugging` 的重心是**在找到根因前不准動手**，而且它有多元件系統的方法。

## 順序

**1. 先建 tight 的紅燈訊號** —— `mattpocock-skills:diagnosing-bugs` Phase 1。

它給了十種方法並排好序：失敗測試、curl、CLI 加 fixture、headless browser、重放捕獲的 trace、拋棄式 harness、fuzz loop、bisect harness、differential loop、HITL 腳本。

完成判準是硬的：**一個指令、已經跑過至少一次（要展示調用與輸出）、能對這個 bug 變紅、決定性、秒級、可無人執行**。還沒有這個指令就開始讀程式碼建理論——停。

**2. 重現並最小化** —— `mattpocock-skills:diagnosing-bugs` Phase 2。砍到每個剩下的元素都是承重的：再拿掉任何一個，訊號就轉綠。

**3. 找根因** —— `superpowers:systematic-debugging` Phase 1.4 與 1.5。

多元件系統在**每個元件邊界**插樁，log 進去什麼、出來什麼，先跑一次確定哪一層斷，再進去那一層。然後反向追蹤：壞值從哪裡來、誰帶著壞值呼叫它，一路往上追到源頭，在源頭修。

**4. 假設** —— `mattpocock-skills:diagnosing-bugs` Phase 3：**三到五個排序過的可證偽假設**，每個都要講得出預測（「若 X 是原因，改 Y 會讓症狀消失」）。測之前先給人看，人常常一眼重排。

多層系統的第一個看似合理的假設常常是錯的，所以這裡用排序清單而不是單一假設。

**5. 插樁** —— `mattpocock-skills:diagnosing-bugs` Phase 4。每個探針對應一個預測，一次只動一個變數。每條除錯 log 帶唯一前綴 `[DEBUG-xxxx]`，收尾 grep 一次清乾淨。

效能問題走它的 perf 分支：先建立基線量測，再 bisect。先量再修。

**6. 三次法則** —— `superpowers:systematic-debugging` Phase 4.5。修三次還不好就停下來質疑架構，不進行第四次。徵兆是每修一次就在別的地方冒出新問題、或每個修法都需要大規模重構。那是架構問題，不是假設失敗。

**7. 修與回歸測試** —— `mattpocock-skills:diagnosing-bugs` Phase 5。回歸測試寫在修之前，但要有正確的測試位置才寫。位置太淺（單一呼叫者的測試對上需要多呼叫者才會現形的 bug）會給假的信心。

**沒有正確的測試位置本身就是發現**，記錄下來：那代表架構讓這個 bug 鎖不住。

**8. 清理** —— `mattpocock-skills:diagnosing-bugs` Phase 6。原症狀不再重現、回歸測試通過（或已記錄位置的缺席）、`[DEBUG-` 全數清除、猜對的那個假設寫進 commit 或 PR 訊息。

## 偶爾才紅的：修的是先後順序，重跑轉綠不算沒事

一開始就當 bug 處理的，和做 ticket 途中碰到的，都適用。上面的順序照走，只有這幾處不同：

- **偶爾才紅就先當成先後順序的問題 (race condition)**：重跑一次變綠只代表這次沒碰到
- **第 1 步先讓它更常發生**：照 `mattpocock-skills:diagnosing-bugs` Phase 1 的〈Non-deterministic bugs〉，再找出是哪兩件事的先後會出錯。那一步完成判準的「決定性」改成「紅的比例夠高而且固定」
- **修的是順序**：例如改成等那件事真的發生，不是多等幾秒。修好後用同一個容易出錯的方法再跑，確認不再紅
- **只有證明純粹是機器慢，才能調高等待上限**：要看到那件事最後確實發生、結果也對，依據寫進 commit message

跟這次改動無關、長期主線上本來就有的，照 [findings.md](findings.md) 另開 issue，附上怎麼讓它更常發生，不拖住手上的 ticket。

## 遮蔽

展示任何指令輸出前，先把機敏欄位換成 `<REDACTED>`。要遮什麼由 repo 決定，見 `docs/agents/workflow.md`。

迴圈本身對著環境變數建，讓憑證留在環境裡而不是留在展示出來的東西裡。捕獲的封包與 trace 會帶認證資訊，只引出帶訊號的那幾行。

遮蔽後的輸出不足以診斷時，說出來並問人。

# PJ13｜地端 AI 韌體參數驗證 Workflow

工程師只要下一次指令，背後由誰保證參數真的符合規格？用同一份虛構 NAND 規格做兩次實驗。

## 實驗一｜手動下指令

執行 `python workflow.py --prompt`，把印出的文字貼到地端 AI。即使回答格式漂亮，怎麼確認時間足夠？

SIM-B 的計時器每次跳動代表 20 微秒。寫入最長需要 1.25 毫秒，換算為 1,250 ÷ 20 = 62.5 格。設 62 格會提早 10 微秒逾時，設 63 格才能涵蓋完整時間。抹除需要 4,010 微秒，因此需要 201 格。

## 實驗二｜讓程式執行固定流程

在解壓後的專案目錄執行。建議 Linux、Python 3.10+ 和支援 C++17 的 g++。只用 Python 標準函式庫。沒有編譯器也可以先看 example/report.json 的實跑紀錄。

~~~sh
python workflow.py --once
python workflow.py
python workflow.py --mode pass
python workflow.py --mode fail
python -m unittest -v
~~~

- 第一行只驗一次，預期 HOLD。這一步已包含自動驗證，與純手動提問不同。
- 第二行預設用模擬回覆，第一次給 62、200，第二次給 63、201。兩次都會真的編譯和執行 C++。
- 第三行首次通過。第四行連錯三次，停止並留下報告。HOLD 的退出碼為 1，可供 CI 判斷。
- 第五行執行七個測試，包含以模擬 HTTP 回覆檢查第二輪是否帶入測試紀錄。

每次執行建立獨立的 runs 子目錄。查看 report.json 可追蹤每次提案和結果。只有 READY_FOR_REVIEW 才會留下 candidate.h 供人工審查。沒有燒錄、提交或修改正式韌體。

## 換成地端模型

若已有免驗證、相容 Chat Completions 的本機服務，將下列 MODEL_ID 換成已載入的模型名稱。

~~~sh
python workflow.py --mode local --model MODEL_ID
~~~

propose() 將規格及前一次失敗的回覆、測試紀錄送到 http://127.0.0.1:11434/v1/chat/completions 。預期 choices[0].message.content 為純 JSON 字串。其他連接埠可在 propose() 修改。連線錯誤、格式不符或編譯失敗會直接 HOLD。離線模式用預設答案展示分支，不代表模型準確率。

## 讀程式的順序

1. workflow.py 的 run() 固定執行順序，只有數值測試失敗才重試，總共最多三次。
2. propose() 取得兩個參數。validate() 限定欄位與正整數範圍，避免直接編譯模型提供的任意程式碼。
3. verify() 在暫存目錄產生標頭檔，編譯 timer.cpp，再取得退出碼。
4. timer.cpp 以獨立寫入的驗收值檢查「實際時間 ≥ 需求，且多出的時間小於一格」。這也能抓到過度放寬的逾時值。

PJ12 讓規劃器選擇步驟。PJ13 把驗收規則交給工程師，模型只提參數。這個簡例用固定公式也能算出正解，練習重點是串接與驗證。更換 spec.txt 時要同步人工複核 timer.cpp 的驗收值。此範例只驗證主機端換算，未驗證真實 NAND 時序或硬體行為。

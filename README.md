# 檢驗結果審核工作台

醫檢師發報告前，用它檢查鉀離子的結果合不合理。

鉀太高或太低可能危及生命。數字突然變很多，也可能是抽血、檢體或標籤出了問題。工作台會和病人上一次的結果比，把需要注意的排在前面，並說明原因。放行還是複檢，由醫檢師決定。

![審核工作台](product-first.png)

線上展示：https://delta-check-demo.vercel.app

這是展示專案，用公開的去識別化資料，不能用在臨床。

## 醫檢師怎麼用

![操作流程](docs/flow.png)

## 系統架構

![系統架構](docs/architecture.png)

實線是已經會動的，虛線是還沒接的。LIS 目前是模擬的，網頁上的資料和 AI 挑的 SOP 是事先產生好的。

首頁的 Python 檔是系統本身，建議先看 `rules.py`。`tools/` 用來產生網頁、檢查和量測，`experiments/` 是 SQL 效能、風險預測和模擬貼錯標籤的實驗。

| 檔案 | 做什麼 |
|---|---|
| `rules.py`、`api/check.py` | 判斷規則和 API。畫面和分析都用同一份規則 |
| `pipeline.py`、`deidentify.py` | 分批接收資料、斷線續抓、保留更正前的版本、病歷號換成代碼 |
| `monitor.py`、`daily.py` | 檢查整批資料，不正常就整批擋下來 |
| `sop.py` | AI 只挑 SOP 段落，畫面顯示原文 |
| `experiments/nightly_demo.py` | 300 萬筆資料的 SQL 寫法比較 |
| `experiments/hb_risk.py` | 試做血紅素下降的預測。沒有比簡單方法準，所以沒有採用 |
| `product.template.html`、`tools/build_page.py` | 審核工作台 |
| `tools/build_how.py` | 專案說明頁，數字讀自實際量測的結果 |

## 執行

需要 Python 3.11。

```
pip install -r requirements.txt
python serve.py
```

打開 http://127.0.0.1:8790/ 是工作台，http://127.0.0.1:8790/how.html 是專案說明，裡面有開發流程、做過的決定和各部分的細節。

## 測試

```
python -m pytest -q tests    # 自動測試
python -m tools.mutate       # 故意改壞 8 個地方，確認測試抓得到
python -m tools.check_site   # 用 Chrome 實際操作一遍，需要先安裝 Chrome；後面加網址可以檢查線上版
```

`tools/gen_picks.py` 和 `tools/eval_llm.py` 會呼叫 DeepSeek，需要環境變數 `DEEPSEEK_API_KEY`。其他部分不需要金鑰。

## 開發方式

程式由 AI 寫。規則和取捨由我決定，並用測試和實際資料確認結果。完成後請不同的模型找錯，共兩輪。重跑得出來的才修，修完都補了測試。

## 已知限制

- **溶血：** 檢體溶血會讓鉀假性偏高。程式沒有收溶血指數，所以看不出來，要由醫檢師看檢體。接上院內資料時，應該把溶血指數一起接進來。
- **門檻：** 差 1.2 mEq/L 以上是紅燈，先暫停發報告。變化超過 17.55% 但差不到 1.2 是黃燈，發報告前多看一眼。加上黃燈，模擬貼錯標籤從抓到 17% 增加到 37%，平常的提醒也從 4% 增加到 12%。上線前要由醫檢師用院內資料核定。
- **AI 找 SOP：** 只用 7 段自編的 SOP 測過，換成正式 SOP 要重新測。

## 資料來源

`data/labevents.csv.gz` 和 `data/d_labitems.csv.gz` 來自 MIMIC-IV Clinical Database Demo 2.2，授權和引用方式見 [data/README.md](data/README.md)。`data/sop.md` 是編的，不是任何單位的正式文件。

門檻出自 [Hong et al., 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7755783/)，危急值出自[明尼蘇達兒童醫院檢驗手冊](https://www.childrensmn.org/Manuals/Lab/chemistry/potassium-(k).pdf)。「超過 20」「72 小時」和整批檢查的界線是示範用的設定。

## 授權

程式碼採用 [MIT License](LICENSE)。MIMIC 資料和從中挑出的案例依 ODbL 1.0，見 [data/README.md](data/README.md)。

---
title: Weekend Escape
emoji: 🚗
colorFrom: green
colorTo: yellow
sdk: gradio
sdk_version: 6.34.0
app_file: app.py
pinned: false
short_description: AI 個人化自駕半日行程規劃器（台北・新北）
---

# 週末小逃跑 - AI 個人化自駕行程規劃器

輸入出發區域、可用時間、預算、交通方式和一句話需求，系統會從台北、新北的地點資料庫挑出符合條件、順路、不超預算的半日行程，並由 AI 說明推薦原因。

- 📄 專題介紹網站：`https://<你的帳號>.github.io/weekend-escape/`
- 🚀 網頁版 App：`https://<你的帳號>.github.io/weekend-escape/app.html`（也可以下載 `docs/app.html` 雙擊使用）
- 📓 Colab：`https://colab.research.google.com/github/<你的帳號>/weekend-escape/blob/main/notebooks/weekend_escape_colab.ipynb`

## 專案結構

```
app.py                     Gradio 介面
escape/
  data.py                  地點資料讀取、距離與交通時間估算、地圖連結
  nlp.py                   LLM（Groq／Gemini）：需求解析＋推薦原因（失敗時自動改用規則式備援）
  planner.py               條件篩選、評分、窮舉組合排出最佳順序
  feedback.py              SQLite 記錄「喜歡／跳過」，換算成推薦加權
  render.py                行程卡片 HTML 與介面樣式
data/places.csv            38 個台北、新北地點（小組整理）
tests/                     自動化測試（85 項）
scripts/run_scenarios.py   多情境行程範例
notebooks/                 Colab 筆記本
docs/                      專題介紹網站（GitHub Pages）與網頁版 App（app.html）
scripts/build_web_app.py   從 Python 版資料與提示詞產生 docs/app.html
```

## 本機執行

```bash
pip install -r requirements.txt
export GROQ_API_KEY="你的金鑰"     # 選用（也支援 GEMINI_API_KEY），不設定會使用規則式備援
python app.py
```

測試：`python -m pytest -q`

## 修改網站上的連結

編輯 `docs/config.js`，填入 YouTube 影片網址和 Hugging Face Space 名稱即可。

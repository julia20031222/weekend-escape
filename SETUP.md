# 上線步驟（全部在網頁上完成）

## 1. 上傳到 GitHub
1. github.com 右上角「＋」→ New repository → 名稱 `weekend-escape`、選 **Public** → Create repository。
2. 在新專案頁面點 **uploading an existing file**。
3. 打開解壓縮後的 `weekend-escape` 資料夾，**全選裡面的所有檔案和資料夾**，拖進網頁。
4. 等檔案清單跑完 → 按最下方 **Commit changes**。

## 2. 開啟專題網站
Settings → Pages → Source：**Deploy from a branch** → Branch：`main`、資料夾：`/docs` → Save。
約 1～2 分鐘後網址是 `https://julia20031222.github.io/weekend-escape/`。

## 網頁版 App
- 線上：`https://julia20031222.github.io/weekend-escape/app.html`
- 本機：把 `docs/app.html` 複製到桌面，雙擊用瀏覽器打開即可
- AI：在頁面左下「🤖 AI 設定」貼上 Groq 金鑰（只存在你自己的瀏覽器，不要把金鑰寫進任何檔案）
- 修改 `data/places.csv` 或提示詞後，執行 `python scripts/build_web_app.py` 重新產生 `docs/app.html` 再上傳

## 3. 修改內容
在 GitHub 網頁點開檔案 → 右上角鉛筆圖示 ✏️ 編輯 → Commit changes。
- `docs/config.js`：填 YouTube 網址
- 截圖：進入 `docs/images` 資料夾 → Add file → Upload files

## 4. 待補截圖
| 檔名 | 內容 |
|---|---|
| `groq-playground.png` | Groq Console Playground 測試需求解析提示詞的畫面 |
| `llm-app.png` | 網頁版 App 填入金鑰後，「AI 解析過程」分頁顯示需求解析來源為 Groq |

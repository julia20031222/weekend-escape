# 上線步驟（全部在網頁上完成）

## 1. 上傳到 GitHub
1. github.com 右上角「＋」→ New repository → 名稱 `weekend-escape`、選 **Public** → Create repository。
2. 在新專案頁面點 **uploading an existing file**。
3. 打開解壓縮後的 `weekend-escape` 資料夾，**全選裡面的所有檔案和資料夾**，拖進網頁。
4. 等檔案清單跑完 → 按最下方 **Commit changes**。

## 2. 開啟專題網站
Settings → Pages → Source：**Deploy from a branch** → Branch：`main`、資料夾：`/docs` → Save。
約 1～2 分鐘後網址是 `https://<帳號>.github.io/weekend-escape/`。

## 3. 修改內容
在 GitHub 網頁點開檔案 → 右上角鉛筆圖示 ✏️ 編輯 → Commit changes。
- `notebooks/weekend_escape_colab.ipynb`：`GITHUB_REPO = "你的帳號/weekend-escape"` 改成你的帳號
- `docs/config.js`：填 YouTube 網址、Hugging Face Space 名稱
- 截圖：進入 `docs/images` 資料夾 → Add file → Upload files

## 4. 待補截圖
| 檔名 | 內容 |
|---|---|
| `groq-playground.png` | Groq Console Playground 測試需求解析提示詞的畫面 |
| `llm-app.png` | App 顯示「Groq 已連線」與「AI 解析過程」分頁 |
| `colab-run.png` | Colab 執行結果畫面 |

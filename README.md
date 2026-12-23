# 校園二手書媒合平台（Campus Second-hand Textbook Matching Platform）

靜宜資管 第九組　系統分析與設計期末專案。依 SRS v1.2 與 SDD（資料庫設計、設計類別圖、設計循序圖）實作。

## 技術
Flask・PostgreSQL（本機可用 SQLite）・Flask-Login・Pillow（圖片壓縮）・Groq 視覺模型（AI 書況分析）

## 程式結構與 SDD 的對應
| 資料夾 / 檔案 | SDD 中的角色 |
|---|---|
| `app/models.py` | 實體類別（15 張資料表，表名與欄位名沿用 SDD 中文命名） |
| `app/controllers/` | 控制類別：帳號、書籍查詢、刊登、交易、聊聊面交、後台 |
| `app/services/` | 服務類別：圖片壓縮、AI 書況分析、價格計算 |

## 本機執行
```bash
python -m venv .venv
.venv\Scripts\activate            # Windows；macOS / Linux 用 source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # 填入 SECRET_KEY、GROQ_API_KEY（可先不填）
python seed_demo.py               # 建立 demo 帳號與書籍
python wsgi.py                    # 開啟 http://127.0.0.1:5000
```

Demo 帳號（密碼皆為 `demo1234`）：`seller@demo.tw`（賣家）、`buyer@demo.tw`（買家）、`admin@demo.tw`（管理者）

## 部署到 Render
- Build Command：`pip install -r requirements.txt`
- Start Command：`gunicorn wsgi:app`
- 環境變數：`DATABASE_URL`（Render PostgreSQL 的 Internal URL）、`SECRET_KEY`、`GROQ_API_KEY`

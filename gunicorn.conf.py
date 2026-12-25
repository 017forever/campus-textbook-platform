# Render 啟動指令 `gunicorn wsgi:app` 會自動讀取這個檔案
# AI 書況分析最多等 30 秒，所以每個請求的逾時要比 30 秒長
timeout = 90
workers = 2
threads = 4
# 先在主程序建立網站（建資料表、建 demo 資料只跑一次），再分給兩個 worker，避免同時建表互相衝突
preload_app = True

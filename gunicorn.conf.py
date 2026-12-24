# Render 啟動指令 `gunicorn wsgi:app` 會自動讀取這個檔案
# AI 書況分析最多等 30 秒，所以每個請求的逾時要比 30 秒長
timeout = 90
workers = 2
threads = 4

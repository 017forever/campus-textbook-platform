"""建立 demo 用的帳號與書籍資料。執行：python seed_demo.py

會建立（密碼預設 demo1234，可用環境變數 DEMO_PASSWORD 改掉）：
- 管理者 admin@demo.tw
- 賣家   seller@demo.tw
- 買家   buyer@demo.tw
- 幾本書籍基本資料（可直接用 ISBN 帶入）
部署到 Render 時改用環境變數 SEED_DEMO=1，網站啟動時會自動建立。
"""
import os
from app import create_app
from app.seed import seed_demo

app = create_app()
with app.app_context():
    seed_demo(os.environ.get('DEMO_PASSWORD') or 'demo1234')
    print('demo 資料建立完成')

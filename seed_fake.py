"""加入展示用假資料（多位賣家、十幾筆刊登、成交紀錄、聊天、收藏、待審核書籍）。

用法（在專案資料夾、啟動虛擬環境後執行）：
    python seed_fake.py           加入假資料（已經加過會自動跳過）
    python seed_fake.py --clear   刪除假資料（demo 帳號、基本書籍、你自己新增的資料都保留）

會連到 .env 裡 DATABASE_URL 指定的資料庫；有填 Neon 網址的話，正式網站也會看到這些資料。
假帳號密碼與 demo 帳號相同（DEMO_PASSWORD，沒設定時為 demo1234）。
"""
import os
import sys
from app import create_app
from app.seed_fake import seed_fake, clear_fake

app = create_app()
with app.app_context():
    target = app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1].split('?')[0]   # 不印出密碼
    print(f'資料庫：{target}')
    if '--clear' in sys.argv:
        n = clear_fake()
        print(f'已刪除 {n} 個假帳號與它們的資料' if n else '沒有找到假資料')
    else:
        ok = seed_fake(os.environ.get('DEMO_PASSWORD') or 'demo1234')
        print('假資料加入完成！' if ok else '假資料之前已經加過了，這次跳過')

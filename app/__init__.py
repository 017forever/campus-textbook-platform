import os

# 先讀取 .env，再載入設定（Config 會在 import 時讀環境變數，順序不能反過來）
try:
    from dotenv import load_dotenv
    load_dotenv(override=True)
except ImportError:
    pass

from flask import Flask
from .config import Config
from .extensions import db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    from .security import init_csrf
    init_csrf(app)                     # CSRF 防護
    login_manager.init_app(app)

    from .models import Member

    @login_manager.user_loader
    def load_user(uid):
        return db.session.get(Member, int(uid))

    # 合約 14：被停權的會員，下一次操作就會被登出（清除 Session）
    from flask import request as _req, redirect as _redirect, flash as _flash
    from flask_login import current_user as _cu, logout_user as _logout

    @app.before_request
    def kick_suspended():
        if _cu.is_authenticated and _cu.status == '停權' and _req.endpoint not in ('static', 'auth.login'):
            _logout()
            _flash('此帳號已遭停權，已自動登出', 'error')
            return _redirect(url_for('auth.login'))
        # 管理者只使用後台，不參與買賣
        if (_cu.is_authenticated and _cu.is_admin and _req.blueprint in ('search', 'listing', 'chat', 'trade')):
            return _redirect(url_for('admin.index'))

    from flask import url_for
    from werkzeug.routing import BuildError

    @app.context_processor
    def helpers():
        def safe_url(endpoint, **kw):
            """還沒做好的頁面先連到 #，避免整頁出錯。"""
            try:
                return url_for(endpoint, **kw)
            except BuildError:
                return '#'
        return dict(safe_url=safe_url)

    # 控制類別（SDD 設計類別圖的 6 個控制器）
    from .controllers.auth import bp as auth_bp              # 帳號控制器
    from .controllers.search import bp as search_bp          # 書籍查詢控制器
    app.register_blueprint(auth_bp)
    app.register_blueprint(search_bp)
    from .controllers.listing import bp as listing_bp        # 刊登控制器
    app.register_blueprint(listing_bp)
    from .controllers.trade import bp as trade_bp            # 交易控制器
    app.register_blueprint(trade_bp)
    from .controllers.chat import bp as chat_bp              # 聊聊面交控制器
    app.register_blueprint(chat_bp)
    from .controllers.admin import bp as admin_bp            # 後台控制器
    app.register_blueprint(admin_bp)
    from .controllers.photo import bp as photo_bp            # 照片輸出（非控制器，只負責回傳圖片）
    app.register_blueprint(photo_bp)

    with app.app_context():
        db.create_all()
        from .seed import ensure_condition_tags, seed_demo
        ensure_condition_tags()
        # Render 免費方案沒有終端機可以跑 seed_demo.py，所以用環境變數 SEED_DEMO=1 讓網站啟動時自動建立
        if os.environ.get('SEED_DEMO') == '1':
            seed_demo(os.environ.get('DEMO_PASSWORD') or 'demo1234')
        # SEED_FAKE=1：同時加入展示用假資料（已加過會自動跳過；要刪除請在本機執行 python seed_fake.py --clear）
        if os.environ.get('SEED_FAKE') == '1':
            from .seed_fake import seed_fake
            seed_fake(os.environ.get('DEMO_PASSWORD') or 'demo1234')

    return app

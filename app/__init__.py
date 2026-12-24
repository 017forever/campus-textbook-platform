import os
from flask import Flask
from .config import Config
from .extensions import db, login_manager

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    from .models import Member

    @login_manager.user_loader
    def load_user(uid):
        return db.session.get(Member, int(uid))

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
    from .controllers.photo import bp as photo_bp            # 照片輸出（非控制器，只負責回傳圖片）
    app.register_blueprint(photo_bp)

    with app.app_context():
        db.create_all()
        from .seed import ensure_condition_tags
        ensure_condition_tags()

    return app

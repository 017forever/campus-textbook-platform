import os


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
    _db = os.environ.get('DATABASE_URL', '')
    # Render 給的網址開頭是 postgres://，SQLAlchemy 需要 postgresql://
    if _db.startswith('postgres://'):
        _db = 'postgresql://' + _db[len('postgres://'):]
    SQLALCHEMY_DATABASE_URI = _db or 'sqlite:///campus_textbook.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Neon 等雲端資料庫閒置會休眠、連線會被關掉；先檢查連線再用
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}
    MAX_CONTENT_LENGTH = 40 * 1024 * 1024          # 一次上傳最多 40MB
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
    GROQ_VISION_MODEL = os.environ.get('GROQ_VISION_MODEL', 'qwen/qwen3.8-27b')
    AI_TIMEOUT_SECONDS = 30                         # 非功能需求：30 秒內未完成改為手動

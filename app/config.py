import os
import re


def _clean_db_url(raw):
    """整理資料庫網址：容許從 Neon 複製時多帶了 DATABASE_URL=、引號、psql 指令等寫法。"""
    s = (raw or '').strip()
    m = re.search(r"postgres(?:ql)?(?:\+\w+)?://[^\s'\"]+", s)
    if not m:
        return s
    s = m.group(0)
    # SQLAlchemy 2.1 起，postgresql:// 預設改用新版 psycopg（第 3 版），
    # 我們安裝的是 psycopg2，所以明確指定 +psycopg2
    s = re.sub(r'^postgres(?:ql)?(?:\+\w+)?://', 'postgresql+psycopg2://', s)
    return s


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
    # 網址開頭可能是 postgres://、postgresql:// 等，統一改成 postgresql+psycopg2://
    _db = _clean_db_url(os.environ.get('DATABASE_URL', ''))
    SQLALCHEMY_DATABASE_URI = _db or 'sqlite:///campus_textbook.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Neon 等雲端資料庫閒置會休眠、連線會被關掉；先檢查連線再用
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}
    MAX_CONTENT_LENGTH = 40 * 1024 * 1024          # 一次上傳最多 40MB
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
    GROQ_VISION_MODEL = os.environ.get('GROQ_VISION_MODEL', 'qwen/qwen3.8-27b')
    AI_TIMEOUT_SECONDS = 30                         # 非功能需求：30 秒內未完成改為手動

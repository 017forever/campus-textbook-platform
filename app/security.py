"""CSRF 防護（SRS 安全性需求 SR016）。

每個登入工作階段產生一組隨機 token：
- HTML 表單：放在隱藏欄位 _csrf
- 前端 fetch：base 頁面會自動在 POST 請求加上 X-CSRF-Token 標頭
伺服器收到 POST 時比對 token，不一致就拒絕（403），防止其他網站冒用使用者身分送出請求。
"""
import hmac
import secrets
from flask import session, request, abort


def csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_urlsafe(32)
    return session['_csrf']


def init_csrf(app):
    app.jinja_env.globals['csrf_token'] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method in ('GET', 'HEAD', 'OPTIONS') or app.config.get('CSRF_DISABLED'):
            return
        sent = request.headers.get('X-CSRF-Token') or request.form.get('_csrf', '')
        if not sent or not hmac.compare_digest(sent, session.get('_csrf', '')):
            abort(403, description='表單已過期，請重新整理頁面再試一次')

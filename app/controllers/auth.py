"""帳號控制器：註冊帳號、登入、登出（TBM_SRS_A001、A002）。"""
import re
from urllib.parse import urlparse
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user
from ..extensions import db
from ..models import Member

bp = Blueprint('auth', __name__)

學校清單 = ['靜宜大學', '東海大學', '逢甲大學', '中興大學', '中國醫藥大學', '朝陽科技大學', '弘光科技大學']
學系清單 = ['資訊管理學系', '資訊工程學系', '企業管理學系', '財務金融學系', '會計學系', '國際企業學系',
          '觀光事業學系', '外國語文學系', '中國文學系', '應用化學系', '食品營養學系', '社會工作與兒童少年福利學系']


def _safe_next(target):
    """只允許站內相對網址，避免被導向外部網站。"""
    if not target:
        return None
    u = urlparse(target)
    return target if not u.scheme and not u.netloc and target.startswith('/') else None


@bp.route('/register', methods=['GET', 'POST'])
def register():
    """註冊帳號(Email, 暱稱, 密碼, 學校, 學系)"""
    if current_user.is_authenticated:
        return redirect(url_for('search.index'))
    form = request.form
    errors = {}
    if request.method == 'POST':
        email = form.get('email', '').strip().lower()
        nickname = form.get('nickname', '').strip()
        pwd, pwd2 = form.get('password', ''), form.get('password2', '')
        school, dept = form.get('school', ''), form.get('dept', '')
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            errors['email'] = 'Email 格式不正確'
        elif Member.query.filter_by(email=email).first():
            errors['email'] = '此 Email 已被使用'
        if not 2 <= len(nickname) <= 20:
            errors['nickname'] = '暱稱長度須為 2～20 字'
        if len(pwd) < 8:
            errors['password'] = '密碼至少 8 碼'
        elif pwd != pwd2:
            errors['password2'] = '兩次輸入的密碼不一致'
        if not school:
            errors['school'] = '請選擇學校'
        if not dept:
            errors['dept'] = '請選擇學系'
        if not errors:
            m = Member(email=email, nickname=nickname, school=school, dept=dept)
            m.set_password(pwd)
            db.session.add(m)
            db.session.commit()
            flash('註冊成功，請登入', 'success')
            return redirect(url_for('auth.login'))
    return render_template('auth/register.html', errors=errors, form=form,
                           schools=學校清單, depts=學系清單)


@bp.route('/login', methods=['GET', 'POST'])
def login():
    """登入(Email, 密碼)"""
    if current_user.is_authenticated:
        return redirect(url_for('search.index'))
    error = None
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        m = Member.query.filter_by(email=email).first()
        if not m or not m.check_password(request.form.get('password', '')):
            error = 'Email 或密碼錯誤'
        elif m.status == '停權':
            error = '此帳號已遭停權，無法登入'
        else:
            login_user(m)
            if m.is_admin and 'admin' in current_app.blueprints:
                return redirect(url_for('admin.index'))       # 管理者導向後台首頁
            return redirect(_safe_next(request.args.get('next')) or url_for('search.index'))
    return render_template('auth/login.html', error=error)


@bp.route('/logout')
@login_required
def logout():
    """登出()"""
    logout_user()
    flash('已登出', 'info')
    return redirect(url_for('auth.login'))

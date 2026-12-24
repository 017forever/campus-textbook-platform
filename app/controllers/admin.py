"""後台控制器：變更會員狀態、下架商品、恢復上架、儲存書籍資料、審核書籍
（TBM_SRS_E001～E003、合約 14～16）。每個操作都會寫一筆「管理紀錄」。"""
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_, func
from ..extensions import db
from ..models import Member, Listing, Book, AdminLog
from ..utils import to_isbn13

bp = Blueprint('admin', __name__, url_prefix='/admin')
下架原因選項 = ['書況不實', '價格異常', '非書籍', '盜版或影印書', '其他']


def admin_required(f):
    @wraps(f)
    @login_required
    def wrapper(*a, **kw):
        if not current_user.is_admin:
            abort(403)
        return f(*a, **kw)
    return wrapper


def _log(action, target_id, reason=None):
    db.session.add(AdminLog(operator_id=current_user.id, action=action, target_id=target_id,
                            reason=(reason or None) and reason[:200]))


# ---------- 後台首頁 ----------
@bp.route('/')
@admin_required
def index():
    stats = {
        '會員': Member.query.filter_by(role='一般會員').count(),
        '停權會員': Member.query.filter_by(status='停權').count(),
        '上架中': Listing.query.filter_by(status='已上架').count(),
        '違規下架': Listing.query.filter_by(status='違規下架').count(),
        '待審核書籍': Book.query.filter_by(review_status='待審核').count(),
    }
    logs = AdminLog.query.order_by(AdminLog.operated_at.desc()).limit(10).all()
    names = {m.id: m.nickname for m in Member.query.filter(Member.id.in_({x.operator_id for x in logs})).all()} if logs else {}
    return render_template('admin/index.html', stats=stats, logs=logs, names=names, tab='index')


# ---------- E001 管理會員帳號（合約 14） ----------
@bp.route('/members')
@admin_required
def members():
    q = request.args.get('q', '').strip()
    query = Member.query
    if q:
        query = query.filter(or_(Member.email.ilike(f'%{q}%'), Member.nickname.ilike(f'%{q}%')))
    rows = query.order_by(Member.role.desc(), Member.id).all()
    counts = dict(db.session.query(Listing.member_id, func.count(Listing.id)).group_by(Listing.member_id).all())
    return render_template('admin/members.html', rows=rows, q=q, counts=counts, tab='members')


@bp.route('/members/<int:member_id>/status', methods=['POST'])
@admin_required
def change_member_status(member_id):
    """變更會員狀態(會員ID, 帳號狀態, 原因)：停權時隱藏其上架商品，下次操作即被登出。"""
    m = db.session.get(Member, member_id) or abort(404)
    if m.is_admin:
        flash('不能變更管理者的帳號狀態', 'error')
        return redirect(url_for('admin.members'))
    status = request.form.get('status')
    reason = request.form.get('reason', '').strip()
    if status == '停權':
        if not reason:
            flash('停權需要填寫原因', 'error')
            return redirect(url_for('admin.members'))
        m.suspend()
        hidden = 0
        for l in Listing.query.filter_by(member_id=m.id, status='已上架').all():
            l.hide()
            hidden += 1
        _log('停權', m.id, reason)
        flash(f'已將「{m.nickname}」停權，並隱藏 {hidden} 筆上架商品', 'success')
    elif status == '正常':
        m.unsuspend()
        _log('解除停權', m.id, reason)
        flash(f'已解除「{m.nickname}」的停權（被隱藏的商品在賣家的草稿裡，可由賣家重新發布）', 'success')
    else:
        abort(400)
    db.session.commit()
    return redirect(url_for('admin.members', q=request.form.get('q', '')))


# ---------- E002 下架違規商品（合約 15） ----------
@bp.route('/listings')
@admin_required
def listings():
    q = request.args.get('q', '').strip()
    st = request.args.get('status', '已上架')
    query = Listing.query.join(Book)
    if st in ('已上架', '違規下架'):
        query = query.filter(Listing.status == st)
    if q:
        isbn = to_isbn13(q)
        query = query.filter(or_(Book.title.ilike(f'%{q}%'), Book.isbn == (isbn or q)))
    rows = query.order_by(Listing.created_at.desc()).all()
    return render_template('admin/listings.html', rows=rows, q=q, st=st, reasons=下架原因選項, tab='listings')


@bp.route('/listings/<int:listing_id>/take-down', methods=['POST'])
@admin_required
def take_down(listing_id):
    """下架商品(刊登ID, 違規原因)"""
    l = db.session.get(Listing, listing_id) or abort(404)
    reason = request.form.get('reason', '').strip()
    detail = request.form.get('detail', '').strip()
    if reason not in 下架原因選項:
        flash('請選擇違規原因', 'error')
        return redirect(url_for('admin.listings'))
    full = reason + (f'：{detail}' if detail else '')
    l.take_down(full[:100])
    _log('下架', l.id, full)
    db.session.commit()
    flash(f'已下架「{l.book.title}」', 'success')
    return redirect(url_for('admin.listings'))


@bp.route('/listings/<int:listing_id>/restore', methods=['POST'])
@admin_required
def restore(listing_id):
    """恢復上架(刊登ID)：誤判時使用。"""
    l = db.session.get(Listing, listing_id) or abort(404)
    if l.status != '違規下架':
        flash('只有違規下架的商品可以恢復上架', 'error')
    else:
        l.restore()
        _log('恢復上架', l.id)
        db.session.commit()
        flash(f'已恢復上架「{l.book.title}」', 'success')
    return redirect(url_for('admin.listings', status='違規下架'))


# ---------- E003 維護書籍資料（合約 16） ----------
@bp.route('/books')
@admin_required
def books():
    q = request.args.get('q', '').strip()
    st = request.args.get('status', '')
    query = Book.query
    if st in ('待審核', '已審核', '已退回'):
        query = query.filter(Book.review_status == st)
    if q:
        isbn = to_isbn13(q)
        query = query.filter(or_(Book.title.ilike(f'%{q}%'), Book.author.ilike(f'%{q}%'), Book.isbn == (isbn or q)))
    rows = query.order_by((Book.review_status == '待審核').desc(), Book.id.desc()).all()
    edit = db.session.get(Book, request.args.get('edit', type=int)) if request.args.get('edit') else None
    return render_template('admin/books.html', rows=rows, q=q, st=st, edit=edit, form={}, errors={}, tab='books')


@bp.route('/books/save', methods=['POST'])
@admin_required
def save_book():
    """儲存書籍資料(書籍資料)：檢查 ISBN 後新增或更新。"""
    f = request.form
    book_id = f.get('book_id', type=int)
    book = db.session.get(Book, book_id) if book_id else None
    isbn = to_isbn13(f.get('isbn', ''))
    errors = {}
    if not isbn:
        errors['isbn'] = 'ISBN 格式或檢查碼不正確'
    else:
        dup = Book.query.filter_by(isbn=isbn).first()
        if dup and (book is None or dup.id != book.id):
            errors['isbn'] = '這個 ISBN 已經有書籍資料了'
    for k, label in (('title', '書名'), ('author', '作者'), ('publisher', '出版社')):
        if not f.get(k, '').strip():
            errors[k] = f'請填寫{label}'
    lp = f.get('list_price', '').strip()
    if lp and (not lp.isdigit() or int(lp) <= 0):
        errors['list_price'] = '新書定價要是正整數'
    if errors:
        rows = Book.query.order_by(Book.id.desc()).all()
        return render_template('admin/books.html', rows=rows, q='', st='', edit=book, form=f, errors=errors,
                               tab='books', open_form=True), 400
    if book is None:
        book = Book(review_status='已審核')
        db.session.add(book)
    book.isbn, book.title = isbn, f['title'].strip()[:200]
    book.author, book.publisher = f['author'].strip()[:100], f['publisher'].strip()[:100]
    book.list_price = int(lp) if lp else None
    db.session.commit()
    flash(f'已儲存「{book.title}」', 'success')
    return redirect(url_for('admin.books'))


@bp.route('/books/<int:book_id>/review', methods=['POST'])
@admin_required
def review_book(book_id):
    """審核書籍(書ID, 審核結果, 退回原因)：退回原因會顯示在賣家的「我的刊登」。"""
    b = db.session.get(Book, book_id) or abort(404)
    result = request.form.get('result')
    reason = request.form.get('reason', '').strip()
    if result == '通過':
        b.approve()
        _log('審核書籍', b.id, '通過')
        flash(f'「{b.title}」審核通過', 'success')
    elif result == '退回':
        if not reason:
            flash('退回需要填寫原因', 'error')
            return redirect(url_for('admin.books', status='待審核'))
        b.reject(reason[:200])
        _log('審核書籍', b.id, f'退回：{reason}')
        flash(f'已退回「{b.title}」', 'success')
    else:
        abort(400)
    db.session.commit()
    return redirect(url_for('admin.books', status='待審核'))


@bp.route('/listings/<int:listing_id>')
@admin_required
def listing_photos(listing_id):
    """管理者查看商品照片（判斷是否違規）。"""
    l = db.session.get(Listing, listing_id) or abort(404)
    return render_template('admin/photos.html', l=l, tab='listings')

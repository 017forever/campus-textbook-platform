"""刊登控制器：刊登書籍、上傳書況照片（含 AI 書況分析）、取得建議價格、發布刊登
（TBM_SRS_C001～C003；SDD 設計類別圖「刊登控制器」）。

流程：
  1. 查詢書籍資料(ISBN)        → POST /sell/lookup
     確認書籍後先建立一筆「草稿」刊登，之後的照片都掛在這筆刊登底下
  2. 上傳書況照片(照片)         → POST /sell/<刊登ID>/photos（壓縮 → 存照片 → AI 分析）
  3. 取得建議價格(ISBN, 等級)   → POST /sell/<刊登ID>/suggest（賣家按按鈕才計算）
  4. 發布刊登(刊登資料, 狀態)   → POST /sell/<刊登ID>/publish（已上架 或 草稿）
"""
from flask import Blueprint, render_template, request, jsonify, abort, url_for
from flask_login import login_required, current_user
from ..extensions import db
from ..models import Book, Listing, Photo, Assessment, CourseTag, 書況標籤預設值
from ..utils import to_isbn13
from ..services import image_service, ai_service, price_service

bp = Blueprint('listing', __name__)

照片上限 = 8
等級名稱 = {'A': '近全新', 'B': '良好', 'C': '普通', 'D': '較差'}


# ---------- 共用 ----------
def _err(msg, code=400, **extra):
    return jsonify({'ok': False, 'error': msg, **extra}), code


def _my_draft(listing_id):
    """只有賣家本人、而且還是草稿的刊登才能在這裡編輯。"""
    l = db.session.get(Listing, listing_id)
    if l is None or l.member_id != current_user.id:
        abort(404)
    if l.status != '草稿':
        abort(409)
    return l


def _book_json(b):
    return {'isbn': b.isbn, 'title': b.title, 'author': b.author, 'publisher': b.publisher,
            'list_price': b.list_price, 'review_status': b.review_status}


def _assessment_json(a):
    if a is None:
        return None
    return {'grade': a.grade, 'tags': [t.name for t in a.tags],
            'description': a.description or '', 'source': a.source}


def _listing_state(l):
    """把草稿目前的內容整理成 JSON，給前端「編輯草稿」時還原畫面。"""
    ct = l.course_tags[0] if l.course_tags else None
    return {
        'id': l.id,
        'book': _book_json(l.book),
        'photos': [{'id': p.id, 'url': p.url, 'part': p.part} for p in l.photos],
        'assessment': _assessment_json(l.assessment),
        'price': l.price or None, 'stock': l.stock,
        'suggest': ({'low': l.suggest_min, 'high': l.suggest_max}
                    if l.suggest_min is not None else None),
        'course': ({'school': ct.school, 'dept': ct.dept or '', 'course': ct.course,
                    'teacher': ct.teacher or ''} if ct else None),
    }


def _to_int(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


# ---------- 頁面 ----------
@bp.route('/sell')
@login_required
def new():
    """我要賣書：顯示刊登表單（步驟 1～4）。"""
    return render_template('listing/sell.html', state=None, active_nav='listing.new',
                           tag_options=書況標籤預設值, grade_names=等級名稱)


@bp.route('/sell/<int:listing_id>')
@login_required
def edit(listing_id):
    """編輯草稿：用同一個表單，把已經填好的內容帶回來。"""
    l = _my_draft(listing_id)
    return render_template('listing/sell.html', state=_listing_state(l), active_nav='listing.new',
                           tag_options=書況標籤預設值, grade_names=等級名稱)


# ---------- 1. 查詢書籍資料(ISBN) ----------
@bp.route('/sell/lookup', methods=['POST'])
@login_required
def lookup():
    data = request.get_json(silent=True) or {}
    isbn = to_isbn13(data.get('isbn', ''))
    if not isbn:
        return _err('ISBN 格式或檢查碼不正確，請再確認一次（10 碼或 13 碼都可以）')
    book = Book.query.filter_by(isbn=isbn).first()
    return jsonify({'ok': True, 'isbn': isbn, 'book': _book_json(book) if book else None})


@bp.route('/sell/start', methods=['POST'])
@login_required
def start():
    """確認書籍 → 建立草稿刊登。查無此書時，由賣家填寫並標示「待審核」（例外 2a）。"""
    data = request.get_json(silent=True) or {}
    isbn = to_isbn13(data.get('isbn', ''))
    if not isbn:
        return _err('ISBN 格式或檢查碼不正確')
    book = Book.query.filter_by(isbn=isbn).first()
    if book is None:
        m = data.get('manual') or {}
        title, author, pub = (m.get(k, '').strip() for k in ('title', 'author', 'publisher'))
        lp_raw = str(m.get('list_price', '')).strip()
        lp = _to_int(lp_raw) if lp_raw else None
        errors = {}
        if not title: errors['title'] = '請填寫書名'
        if not author: errors['author'] = '請填寫作者'
        if not pub: errors['publisher'] = '請填寫出版社'
        if lp_raw and (lp is None or lp <= 0): errors['list_price'] = '新書定價要是正整數'
        if errors:
            return _err('書籍資料還沒填完整', fields=errors)
        book = Book(isbn=isbn, title=title[:200], author=author[:100], publisher=pub[:100],
                    list_price=lp, review_status='待審核', creator_id=current_user.id)
        db.session.add(book)
        db.session.flush()

    listing_id = _to_int(data.get('listing_id'))
    if listing_id:                              # 編輯草稿時換書
        l = _my_draft(listing_id)
        l.book_id = book.id
    else:
        l = Listing(member_id=current_user.id, book_id=book.id, price=0, stock=1, status='草稿')
        db.session.add(l)
    db.session.commit()
    return jsonify({'ok': True, 'listing_id': l.id, 'book': _book_json(book)})


# ---------- 2. 上傳書況照片(照片) ----------
@bp.route('/sell/<int:listing_id>/photos', methods=['POST'])
@login_required
def upload_photos(listing_id):
    """壓縮照片 → 建立照片 → 呼叫 AI 書況分析；AI 失敗時改為手動選擇（不影響照片儲存）。"""
    l = _my_draft(listing_id)
    files = [f for f in request.files.getlist('photos') if f and f.filename]
    parts = request.form.getlist('parts')
    if not 1 <= len(files) <= 照片上限:
        return _err(f'請上傳 1～{照片上限} 張照片')
    images = []
    for f in files:
        try:
            images.append(image_service.compress_photo(f))
        except ValueError:
            return _err(f'「{f.filename}」不是圖片檔，請重新選擇')

    # 重新上傳就整組替換（一筆刊登最多 8 張）
    for p in list(l.photos):
        db.session.delete(p)
    db.session.flush()
    for i, data in enumerate(images):
        part = (parts[i] if i < len(parts) else '') or '書況'
        db.session.add(Photo(listing_id=l.id, part=part[:20], data=data))
    db.session.flush()

    ai = ai_service.analyze(images)
    if ai['ok']:
        a = l.assessment or Assessment(listing_id=l.id)
        a.grade, a.description, a.source = ai['grade'], ai['description'], 'AI'
        db.session.add(a)
        db.session.flush()
        a.set_tags(ai['tags'])
    db.session.commit()
    db.session.refresh(l)
    return jsonify({'ok': True,
                    'photos': [{'id': p.id, 'url': p.url, 'part': p.part} for p in l.photos],
                    'ai': {'ok': ai['ok'], 'reason': ai.get('reason'),
                           'not_book': ai.get('not_book', False)},
                    'assessment': _assessment_json(l.assessment) if ai['ok'] else None})


# ---------- 3. 取得建議價格(ISBN, 等級) ----------
@bp.route('/sell/<int:listing_id>/suggest', methods=['POST'])
@login_required
def suggest(listing_id):
    l = _my_draft(listing_id)
    grade = (request.get_json(silent=True) or {}).get('grade', '')
    if grade not in 等級名稱:
        return _err('請先確認書況等級，才能計算建議價格')
    r = price_service.calc_suggested_price(l.book.list_price, grade, l.book.isbn)
    if r is None:
        return _err('這本書沒有新書定價，也沒有足夠的成交紀錄，請自行定價')
    l.suggest_min, l.suggest_max = r['low'], r['high']
    db.session.commit()
    return jsonify({'ok': True, 'low': r['low'], 'high': r['high'], 'basis': r['basis']})


# ---------- 4. 發布刊登(刊登資料, 狀態) ----------
@bp.route('/sell/<int:listing_id>/publish', methods=['POST'])
@login_required
def publish(listing_id):
    l = _my_draft(listing_id)
    d = request.get_json(silent=True) or {}
    status = d.get('status')
    if status not in ('已上架', '草稿'):
        return _err('狀態不正確')
    grade = d.get('grade')
    tags = [t for t in d.get('tags', []) if t in 書況標籤預設值]
    desc = str(d.get('description', '')).strip()[:200]
    price, stock = _to_int(d.get('price')), _to_int(d.get('stock'))
    c = {k: str(d.get(k, '')).strip() for k in ('school', 'dept', 'course', 'teacher')}

    errors = {}
    if status == '已上架':                       # 存草稿可以先不填完
        if not l.photos: errors['photos'] = '至少要上傳 1 張書況照片'
        if grade not in 等級名稱: errors['grade'] = '請選擇書況等級'
        if price is None or price <= 0: errors['price'] = '售價要是正整數'
        if stock is None or stock < 1: errors['stock'] = '庫存至少為 1'
        if not c['school']: errors['school'] = '請填寫學校'
        if not c['course']: errors['course'] = '請填寫課程名稱'
    else:
        if price is not None and price < 0: errors['price'] = '售價不可為負數'
        if stock is not None and stock < 1: errors['stock'] = '庫存至少為 1'
    if errors:
        return _err('還有欄位需要修正', fields=errors)

    # 書況：賣家改過等級或標籤 → 判斷來源改為「手動」
    if grade in 等級名稱:
        a = l.assessment
        if a is None:
            a = Assessment(listing_id=l.id, grade=grade, source='手動', description=desc or None)
            db.session.add(a)
            db.session.flush()
            a.set_tags(tags)
        else:
            changed = (a.grade != grade or sorted(t.name for t in a.tags) != sorted(tags))
            if changed:
                a.change_grade(grade)
                a.set_tags(tags)
            if desc != (a.description or ''):
                a.description = desc or None

    l.price = price if price is not None else (l.price or 0)
    l.stock = stock if stock is not None else (l.stock or 1)

    # 課程標籤：相同的 學校／學系／課程／教授 共用同一筆
    if c['school'] and c['course']:
        tag = CourseTag.query.filter_by(school=c['school'][:50], dept=c['dept'][:50] or None,
                                        course=c['course'][:100], teacher=c['teacher'][:50] or None).first()
        if tag is None:
            tag = CourseTag(school=c['school'][:50], dept=c['dept'][:50] or None,
                            course=c['course'][:100], teacher=c['teacher'][:50] or None)
            db.session.add(tag)
        l.course_tags = [tag]

    if status == '已上架':
        l.publish()
    else:
        l.save_draft()
    db.session.commit()
    return jsonify({'ok': True, 'listing_id': l.id, 'status': l.status,
                    'detail_url': _safe('search.detail', listing_id=l.id),
                    'mine_url': _safe('listing.mine')})


def _safe(endpoint, **kw):
    try:
        return url_for(endpoint, **kw)
    except Exception:
        return url_for('search.index')


# ---------- 我的刊登 ----------
@bp.route('/my-listings')
@login_required
def mine():
    """我的刊登：依草稿、已上架、已售出分類（違規下架另外列出）。"""
    tab = request.args.get('tab', '已上架')
    rows = (Listing.query.filter_by(member_id=current_user.id)
            .order_by(Listing.created_at.desc()).all())
    groups = {k: [] for k in ('草稿', '已上架', '已售出', '違規下架')}
    for l in rows:
        groups[l.status].append(l)
    if tab not in groups:
        tab = '已上架'
    from .trade import buyer_candidates
    candidates = {l.id: buyer_candidates(l) for l in groups['已上架']}
    from ..models import Transaction
    deals = {l.id: Transaction.query.filter_by(listing_id=l.id).order_by(Transaction.dealt_at.desc()).all()
             for l in rows if l.status in ('已上架', '已售出')}
    return render_template('listing/mine.html', groups=groups, tab=tab, candidates=candidates,
                           deals=deals, active_nav='listing.mine')


def _my_listing(listing_id):
    l = db.session.get(Listing, listing_id)
    if l is None or l.member_id != current_user.id:
        abort(404)
    return l


@bp.route('/my-listings/<int:listing_id>/price', methods=['POST'])
@login_required
def change_price(listing_id):
    """修改售價(刊登ID, 新售價)：前端先顯示「原售價 → 新售價」確認畫面，確認後才送出。"""
    l = _my_listing(listing_id)
    if l.status not in ('草稿', '已上架'):
        return _err('這筆刊登目前不能改價')
    new_price = _to_int((request.get_json(silent=True) or {}).get('new_price'))
    if new_price is None or new_price <= 0:
        return _err('售價要是正整數')
    old = l.price
    l.change_price(new_price)
    db.session.commit()
    return jsonify({'ok': True, 'old': old, 'new': l.price})


@bp.route('/my-listings/<int:listing_id>/stock', methods=['POST'])
@login_required
def change_stock(listing_id):
    """修改庫存：改為 0 時自動變成「已售出」。"""
    l = _my_listing(listing_id)
    if l.status not in ('草稿', '已上架'):
        return _err('這筆刊登目前不能修改庫存')
    stock = _to_int((request.get_json(silent=True) or {}).get('stock'))
    if stock is None or stock < 0:
        return _err('庫存不能是負數')
    l.stock = stock
    if stock == 0:
        l.status = '已售出'
    db.session.commit()
    return jsonify({'ok': True, 'stock': l.stock, 'status': l.status})


@bp.route('/my-listings/<int:listing_id>/draft', methods=['POST'])
@login_required
def back_to_draft(listing_id):
    """把已上架的商品改回草稿（買家就看不到了）。"""
    l = _my_listing(listing_id)
    if l.status != '已上架':
        return _err('只有已上架的商品可以改回草稿')
    l.save_draft()
    db.session.commit()
    return jsonify({'ok': True})

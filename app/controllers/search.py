"""書籍查詢控制器：搜尋書籍、查看商品頁、價格比對、收藏或取消收藏（TBM_SRS_B001～B003）。"""
from flask import Blueprint, render_template, request, jsonify, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from ..extensions import db
from sqlalchemy import or_
from ..models import (Listing, Book, Favorite, ChatRoom, Assessment, ConditionTag, CourseTag,
                      刊登課程標籤, 評估標籤, 書況標籤預設值)
from ..utils import clean_isbn, to_isbn13

bp = Blueprint('search', __name__)
等級名稱 = {'A': '近全新', 'B': '良好', 'C': '普通', 'D': '較差'}


排序方式 = {'new': '最新上架', 'price_asc': '價格低到高', 'price_desc': '價格高到低'}
每頁筆數 = 12


@bp.route('/')
@login_required
def index():
    if current_user.is_admin:
        return redirect(url_for('admin.index'))
    listings = (Listing.query.filter_by(status='已上架')
                .order_by(Listing.created_at.desc()).limit(20).all())
    return render_template('index.html', listings=listings)


def compare_prices(isbn):
    """價格比對(ISBN)：同一 ISBN 所有已上架的刊登，依售價由低到高（合約 4）。"""
    return (Listing.query.join(Book).filter(Book.isbn == isbn, Listing.status == '已上架')
            .order_by(Listing.price.asc(), Listing.id.asc()).all())


@bp.route('/listing/<int:listing_id>')
@login_required
def detail(listing_id):
    """查看商品頁(刊登ID)：已上架的人人可看；草稿、已售出、違規下架只有賣家本人看得到。"""
    l = db.session.get(Listing, listing_id)
    if l is None:
        abort(404)
    is_owner = l.member_id == current_user.id
    if l.status != '已上架' and not is_owner:
        flash('這本書已經下架或賣出了', 'error')
        return redirect(url_for('search.index'))
    faved = Favorite.query.filter_by(member_id=current_user.id, listing_id=l.id).first() is not None
    room = (ChatRoom.query.filter_by(listing_id=l.id, buyer_id=current_user.id).first()
            if not is_owner else None)
    return render_template('listing/detail.html', l=l, is_owner=is_owner, faved=faved, room=room,
                           others=compare_prices(l.book.isbn), grade_names=等級名稱)


@bp.route('/listing/<int:listing_id>/favorite', methods=['POST'])
@login_required
def toggle_favorite(listing_id):
    """收藏或取消收藏(刊登ID)：不能收藏自己的書（合約 5）。"""
    l = db.session.get(Listing, listing_id)
    if l is None:
        abort(404)
    if l.member_id == current_user.id:
        return jsonify({'ok': False, 'error': '不能收藏自己刊登的書'}), 400
    f = Favorite.query.filter_by(member_id=current_user.id, listing_id=l.id).first()
    if f:
        db.session.delete(f)
        faved = False
    else:
        if l.status != '已上架':
            return jsonify({'ok': False, 'error': '這本書已經下架或賣出了'}), 400
        db.session.add(Favorite(member_id=current_user.id, listing_id=l.id))
        faved = True
    db.session.commit()
    return jsonify({'ok': True, 'faved': faved})


@bp.route('/favorites')
@login_required
def favorites():
    """我的收藏：已售出或下架的也留著，但會標示出來。"""
    favs = (Favorite.query.filter_by(member_id=current_user.id)
            .order_by(Favorite.created_at.desc()).all())
    return render_template('listing/favorites.html', favs=favs)


@bp.route('/search')
@login_required
def search():
    """搜尋書籍(關鍵字, 篩選條件, 排序)（合約 3）。

    關鍵字比對：ISBN（可含連字號、10 碼自動轉 13 碼）、書名、作者、學校、學系、課程、教授。
    篩選：書況等級（可複選）、書況標籤（排除有這些狀況的書）、學校、價格區間。
    """
    q = request.args.get('q', '').strip()
    grades = [g for g in request.args.getlist('grade') if g in 等級名稱]
    no_tags = [t for t in request.args.getlist('no_tag') if t in 書況標籤預設值]
    school = request.args.get('school', '').strip()
    pmin = request.args.get('pmin', type=int)
    pmax = request.args.get('pmax', type=int)
    sort = request.args.get('sort', 'new')
    if sort not in 排序方式:
        sort = 'new'
    page = max(request.args.get('page', 1, type=int), 1)

    query = Listing.query.join(Book).filter(Listing.status == '已上架')
    if q:
        isbn = to_isbn13(q) or (clean_isbn(q) if clean_isbn(q).isdigit() and len(clean_isbn(q)) >= 4 else None)
        like = f'%{q}%'
        tag_ids = (db.session.query(刊登課程標籤.c['刊登ID']).join(CourseTag, CourseTag.id == 刊登課程標籤.c['標籤ID'])
                   .filter(or_(CourseTag.school.ilike(like), CourseTag.dept.ilike(like),
                               CourseTag.course.ilike(like), CourseTag.teacher.ilike(like))))
        conds = [Book.title.ilike(like), Book.author.ilike(like), Listing.id.in_(tag_ids)]
        if isbn:
            conds.append(Book.isbn.like(f'%{isbn}%'))
        query = query.filter(or_(*conds))
    if grades:
        query = query.join(Assessment, Assessment.listing_id == Listing.id).filter(Assessment.grade.in_(grades))
    if no_tags:
        bad = (db.session.query(Assessment.listing_id).join(評估標籤, 評估標籤.c['評估ID'] == Assessment.id)
               .join(ConditionTag, ConditionTag.id == 評估標籤.c['標籤ID']).filter(ConditionTag.name.in_(no_tags)))
        query = query.filter(~Listing.id.in_(bad))
    if school:
        sids = (db.session.query(刊登課程標籤.c['刊登ID']).join(CourseTag, CourseTag.id == 刊登課程標籤.c['標籤ID'])
                .filter(CourseTag.school == school))
        query = query.filter(Listing.id.in_(sids))
    if pmin is not None:
        query = query.filter(Listing.price >= pmin)
    if pmax is not None:
        query = query.filter(Listing.price <= pmax)

    order = {'new': Listing.created_at.desc(), 'price_asc': Listing.price.asc(),
             'price_desc': Listing.price.desc()}[sort]
    total = query.count()
    pages = max((total + 每頁筆數 - 1) // 每頁筆數, 1)
    page = min(page, pages)
    rows = query.order_by(order, Listing.id.desc()).offset((page - 1) * 每頁筆數).limit(每頁筆數).all()
    schools = [s for (s,) in db.session.query(CourseTag.school).distinct().order_by(CourseTag.school)]
    args = request.args.to_dict(flat=False)
    page_urls = []
    for p in range(1, pages + 1):
        args['page'] = [p]
        page_urls.append((p, url_for('search.search', **args)))
    filters_on = bool(grades or no_tags or school or pmin is not None or pmax is not None)
    return render_template('search.html', rows=rows, total=total, page=page, pages=pages, q=q,
                           grades=grades, no_tags=no_tags, school=school, pmin=pmin, pmax=pmax, sort=sort,
                           sorts=排序方式, schools=schools, grade_names=等級名稱, tag_options=書況標籤預設值,
                           filters_on=filters_on, page_urls=page_urls, active_nav='search.index')

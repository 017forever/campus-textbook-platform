"""書籍查詢控制器：搜尋書籍、查看商品頁、價格比對、收藏或取消收藏（TBM_SRS_B001～B003）。

搜尋篩選頁（搜尋書籍）在下一步補上；這裡先完成首頁、商品頁、價格比對與收藏。
"""
from flask import Blueprint, render_template, request, jsonify, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from ..extensions import db
from ..models import Listing, Book, Favorite, ChatRoom

bp = Blueprint('search', __name__)
等級名稱 = {'A': '近全新', 'B': '良好', 'C': '普通', 'D': '較差'}


@bp.route('/')
@login_required
def index():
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

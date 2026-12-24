"""交易控制器：完成交易(刊登ID, 買家ID, 成交價格)（TBM_SRS_C004、合約 13）。"""
from flask import Blueprint, request, jsonify, abort
from flask_login import login_required, current_user
from ..extensions import db
from ..models import Listing, ChatRoom, Message, Transaction

bp = Blueprint('trade', __name__)


def buyer_candidates(listing):
    """可以成交的買家：和賣家的聊天室裡，有「已確認」面交提議的人。"""
    out = []
    for room in ChatRoom.query.filter_by(listing_id=listing.id).all():
        p = room.confirmed_proposal()
        if p:
            out.append({'buyer_id': room.buyer_id, 'nickname': room.buyer.nickname,
                        'school': room.buyer.school or '', 'dept': room.buyer.dept or '',
                        'meet': f'{p.meet_time:%m/%d %H:%M} {p.location}', 'room_id': room.id})
    return out


@bp.route('/my-listings/<int:listing_id>/complete', methods=['POST'])
@login_required
def complete(listing_id):
    l = db.session.get(Listing, listing_id)
    if l is None or l.member_id != current_user.id:
        abort(404)
    if l.status != '已上架':
        return jsonify({'ok': False, 'error': '只有已上架的商品可以完成交易'}), 400
    d = request.get_json(silent=True) or {}
    try:
        buyer_id, price = int(d.get('buyer_id')), int(str(d.get('deal_price')).strip())
    except (TypeError, ValueError):
        return jsonify({'ok': False, 'error': '請選擇買家並填寫成交價格'}), 400

    cand = {c['buyer_id']: c for c in buyer_candidates(l)}
    if buyer_id not in cand:
        return jsonify({'ok': False, 'error': '只能選擇已確認面交的買家'}), 400
    if price <= 0:
        return jsonify({'ok': False, 'error': '成交價格要大於 0'}), 400
    if l.book.list_price and price > l.book.list_price:
        return jsonify({'ok': False, 'error': f'成交價格不可高於新書定價 {l.book.list_price} 元'}), 400

    t = Transaction(listing_id=l.id, buyer_id=buyer_id, deal_price=price)
    db.session.add(t)
    left = l.decrease_stock()
    db.session.add(Message(room_id=cand[buyer_id]['room_id'], sender_id=current_user.id,
                           content=f'交易完成！成交價格 {price} 元，謝謝你～', msg_type='系統'))
    db.session.commit()
    return jsonify({'ok': True, 'stock': left, 'status': l.status})

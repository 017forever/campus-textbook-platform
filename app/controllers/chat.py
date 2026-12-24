"""聊聊面交控制器：開啟聊天室、傳送訊息、提議面交、確認面交、拒絕面交
（TBM_SRS_D001、合約 10～12）。

訊息用「輪詢」更新：聊天畫面每 3 秒向伺服器要一次新訊息，不需要額外的即時連線服務。
"""
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify, abort, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import or_
from ..extensions import db
from ..models import Listing, ChatRoom, Message, MeetupProposal

bp = Blueprint('chat', __name__)
訊息上限 = 500
建議地點 = ['圖書館門口', '學生餐廳', '校門口警衛室旁', '系館大廳', '便利商店前']


# ---------- 共用 ----------
def _err(msg, code=400):
    return jsonify({'ok': False, 'error': msg}), code


def _room_of_mine(room_id):
    """使用者必須是這個聊天室的買家或賣家（合約 10～12 的前置條件）。"""
    room = db.session.get(ChatRoom, room_id)
    if room is None or current_user.id not in (room.buyer_id, room.listing.member_id):
        abort(404)
    return room


def _other(room):
    return room.listing.seller if current_user.id == room.buyer_id else room.buyer


def _proposal_json(p):
    if p is None:
        return None
    mine = p.proposer_id == current_user.id
    return {'id': p.id, 'location': p.location, 'time': p.meet_time.strftime('%Y/%m/%d %H:%M'),
            'weekday': '一二三四五六日'[p.meet_time.weekday()], 'status': p.status,
            'mine': mine, 'proposer': p.proposer.nickname,
            'can_answer': (not mine) and p.status == '待確認'}


def _msg_json(m):
    return {'id': m.id, 'type': m.msg_type, 'content': m.content, 'mine': m.sender_id == current_user.id,
            'time': m.sent_at.strftime('%m/%d %H:%M')}


def _current_proposal(room):
    """畫面上方顯示的面交卡：優先顯示已確認的，其次是最新一筆待確認的。"""
    p = room.confirmed_proposal()
    if p:
        return p
    for q in reversed(room.proposals):
        if q.status == '待確認':
            return q
    return None


def _system(room, text, kind='系統'):
    db.session.add(Message(room_id=room.id, sender_id=current_user.id, content=text[:訊息上限], msg_type=kind))


def my_rooms():
    """我參與的所有聊天室（我是買家，或我是那本書的賣家），最新訊息在前。"""
    rooms = (ChatRoom.query.join(Listing)
             .filter(or_(ChatRoom.buyer_id == current_user.id, Listing.member_id == current_user.id)).all())
    def last_time(r):
        return r.messages[-1].sent_at if r.messages else r.created_at
    return sorted(rooms, key=last_time, reverse=True)


# ---------- 頁面 ----------
@bp.route('/chat')
@login_required
def inbox():
    rooms = my_rooms()
    room = None
    rid = request.args.get('room', type=int)
    if rid:
        room = _room_of_mine(rid)
    elif rooms and request.args.get('list') is None:
        room = rooms[0]
    return render_template('chat/inbox.html', rooms=rooms, room=room,
                           other=_other(room) if room else None, places=建議地點,
                           active_nav='chat.inbox', now=datetime.now())


@bp.route('/chat/open/<int:listing_id>')
@login_required
def open_room(listing_id):
    """開啟聊天室(刊登ID)：同一位買家對同一筆刊登只會有一個聊天室。"""
    l = db.session.get(Listing, listing_id)
    if l is None:
        abort(404)
    if l.member_id == current_user.id:
        flash('這是你自己刊登的書喔', 'error')
        return redirect(url_for('search.detail', listing_id=l.id))
    room = ChatRoom.query.filter_by(listing_id=l.id, buyer_id=current_user.id).first()
    if room is None:
        if l.status != '已上架':
            flash('這本書已經下架或賣出了', 'error')
            return redirect(url_for('search.index'))
        room = ChatRoom(listing_id=l.id, buyer_id=current_user.id)
        db.session.add(room)
        db.session.commit()
    return redirect(url_for('chat.inbox', room=room.id))


# ---------- 輪詢 ----------
@bp.route('/chat/<int:room_id>/poll')
@login_required
def poll(room_id):
    room = _room_of_mine(room_id)
    after = request.args.get('after', 0, type=int)
    msgs = [m for m in room.messages if m.id > after]
    return jsonify({'ok': True, 'messages': [_msg_json(m) for m in msgs],
                    'proposal': _proposal_json(_current_proposal(room)),
                    'listing_status': room.listing.status})


# ---------- 合約 10：傳送訊息 ----------
@bp.route('/chat/<int:room_id>/send', methods=['POST'])
@login_required
def send(room_id):
    room = _room_of_mine(room_id)
    content = str((request.get_json(silent=True) or {}).get('content', '')).strip()
    if not content:
        return _err('訊息不能是空白的')
    if len(content) > 訊息上限:
        return _err(f'訊息最多 {訊息上限} 字')
    m = Message(room_id=room.id, sender_id=current_user.id, content=content, msg_type='文字')
    db.session.add(m)
    db.session.commit()
    return jsonify({'ok': True, 'message': _msg_json(m)})


# ---------- 合約 11：提議面交 ----------
@bp.route('/chat/<int:room_id>/propose', methods=['POST'])
@login_required
def propose(room_id):
    room = _room_of_mine(room_id)
    if room.listing.status != '已上架':
        return _err('這本書已經不在架上，不能再約面交')
    d = request.get_json(silent=True) or {}
    location = str(d.get('location', '')).strip()
    try:
        meet_time = datetime.strptime(str(d.get('time', '')), '%Y-%m-%dT%H:%M')
    except ValueError:
        return _err('請選擇面交日期與時間')
    if not location:
        return _err('請填寫面交地點')
    if len(location) > 100:
        return _err('地點最多 100 字')
    if meet_time <= datetime.now():
        return _err('面交時間要選未來的時間')
    for old in room.proposals:                      # 先前的提議一律取消
        if old.status in ('待確認', '已確認'):
            old.cancel()
    p = MeetupProposal(room_id=room.id, proposer_id=current_user.id, location=location,
                       meet_time=meet_time, proposer_ok=True, other_ok=False, status='待確認')
    db.session.add(p)
    _system(room, f'{current_user.nickname} 提議面交：{meet_time:%m/%d %H:%M}・{location}', '面交提議')
    db.session.commit()
    return jsonify({'ok': True, 'proposal': _proposal_json(p)})


def _proposal_for_other(proposal_id):
    p = db.session.get(MeetupProposal, proposal_id)
    if p is None:
        abort(404)
    _room_of_mine(p.room_id)
    if p.proposer_id == current_user.id:
        return None, _err('要由另一方來確認或拒絕喔')
    if p.status != '待確認':
        return None, _err('這個提議已經處理過了')
    return p, None


# ---------- 合約 12：確認面交 ----------
@bp.route('/chat/proposal/<int:proposal_id>/confirm', methods=['POST'])
@login_required
def confirm(proposal_id):
    p, err = _proposal_for_other(proposal_id)
    if err:
        return err
    p.confirm()
    if p.status == '已確認':
        _system(p.room, f'面交已確認：{p.meet_time:%m/%d %H:%M}・{p.location}，到時候見！')
    db.session.commit()
    return jsonify({'ok': True, 'proposal': _proposal_json(p)})


@bp.route('/chat/proposal/<int:proposal_id>/reject', methods=['POST'])
@login_required
def reject(proposal_id):
    """拒絕面交(提議ID)：提議改為已取消，可以再提出新的時間地點。"""
    p, err = _proposal_for_other(proposal_id)
    if err:
        return err
    p.cancel()
    _system(p.room, f'{current_user.nickname} 婉拒了這次的面交提議，可以再約其他時間地點喔')
    db.session.commit()
    return jsonify({'ok': True, 'proposal': None})

"""展示用假資料：多位賣家、十幾筆刊登（含書況照片）、成交紀錄、聊天、收藏、待審核書籍。

執行方式：python seed_fake.py          （新增假資料；已經加過就跳過）
         python seed_fake.py --clear  （刪除所有假資料，demo 帳號與書籍保留）
假資料的帳號都用 @fake.demo.tw 結尾，方便辨認與刪除。照片在 app/seed_assets/（自己畫的，不是真實書封）。
"""
import os
from datetime import datetime, timedelta
from .extensions import db
from .models import (Member, Book, Listing, Photo, Assessment, CourseTag, Favorite, ChatRoom,
                     Message, MeetupProposal, Transaction)
from .seed import seed_demo

ASSETS = os.path.join(os.path.dirname(__file__), 'seed_assets')
FAKE_DOMAIN = '@fake.demo.tw'

FAKE_MEMBERS = [   # email 前綴, 暱稱, 學校, 學系
    ('mis-senior', '資管系學長', '靜宜大學', '資訊管理學系'),
    ('ba-senior', '企管系學姊', '靜宜大學', '企業管理學系'),
    ('thu-fin', '東海財金阿哲', '東海大學', '財務金融學系'),
    ('fcu-cs', '逢甲資工小安', '逢甲大學', '資訊工程學系'),
    ('pu-acct', '會計系小芸', '靜宜大學', '會計學系'),
    ('buyer2', '大一新生', '靜宜大學', '資訊管理學系'),
]
EXTRA_BOOKS = [  # ISBN, 書名, 作者, 出版社, 定價, 照片代號
    ('9789863120551', '統計學：商管應用', '黃建國', '華泰文化', 680),
    ('9789865012342', '會計學原理與應用', '吳淑芬', '東華書局', 750),
    ('9789577635211', '經濟學：基本原理', '張志明', '雙葉書廊', 690),
    ('9789864347803', '計算機網路概論', '劉家豪', '碁峰資訊', 620),
    ('9789862801451', '行銷管理：數位時代', '陳怡君', '前程文化', 640),
]
PHOTO_KEY = {'9789864345120': 'db', '9789865027490': 'sad', '9789863127703': 'py', '9789864765263': 'mgmt',
             '9789863120551': 'stat', '9789865012342': 'acct', '9789577635211': 'econ',
             '9789864347803': 'net', '9789862801451': 'mkt', '9789575116026': 'java'}
# 刊登：賣家, ISBN, 等級, 標籤, 說明, 售價, 狀態, (學校, 學系, 課程, 教授), 幾天前刊登, 來源
LISTINGS = [
    ('seller', '9789865027490', 'B', ['筆記'], '前三章有鉛筆筆記，其他乾淨', 450, '已上架', ('靜宜大學', '資訊管理學系', '系統分析與設計', '王老師'), 3, 'AI'),
    ('mis-senior', '9789865027490', 'C', ['劃線', '螢光筆'], '重點都畫好了，期末很好讀', 380, '已上架', ('靜宜大學', '資訊管理學系', '系統分析與設計', '王老師'), 6, 'AI'),
    ('fcu-cs', '9789865027490', 'A', [], '只翻過幾次，幾乎全新', 560, '已上架', ('逢甲大學', '資訊工程學系', '軟體工程', '周老師'), 1, 'AI'),
    ('mis-senior', '9789864345120', 'B', ['筆記', '摺痕'], '有少量筆記，封面一角摺到', 420, '已上架', ('靜宜大學', '資訊管理學系', '資料庫管理', '陳老師'), 5, 'AI'),
    ('thu-fin', '9789864345120', 'D', ['破損', '水漬', '書皮磨損'], '書皮破損、內頁有水漬，但內容完整', 180, '已上架', ('東海大學', '資訊管理學系', '資料庫系統', '林老師'), 9, '手動'),
    ('fcu-cs', '9789863127703', 'A', [], '買來沒用到，送一張書籤', 480, '已上架', ('逢甲大學', '資訊工程學系', '程式設計', '李老師'), 2, 'AI'),
    ('ba-senior', '9789864765263', 'B', ['劃線'], '有用原子筆劃線', 520, '已上架', ('靜宜大學', '企業管理學系', '管理學', '張老師'), 4, 'AI'),
    ('ba-senior', '9789862801451', 'C', ['筆記', '泛黃'], '紙張有點泛黃，筆記很多可以參考', 300, '已上架', ('靜宜大學', '企業管理學系', '行銷管理', '何老師'), 8, 'AI'),
    ('thu-fin', '9789863120551', 'B', ['螢光筆'], '螢光筆畫重點，習題沒寫', 400, '已上架', ('東海大學', '財務金融學系', '統計學', '楊老師'), 7, 'AI'),
    ('pu-acct', '9789865012342', 'A', [], '全新未拆膜', 650, '已上架', ('靜宜大學', '會計學系', '初級會計學', '許老師'), 2, '手動'),
    ('pu-acct', '9789577635211', 'C', ['筆記', '摺痕'], '有筆記和摺頁', 320, '已上架', ('靜宜大學', '會計學系', '經濟學', '鄭老師'), 10, 'AI'),
    ('fcu-cs', '9789864347803', 'B', ['筆記'], '少量筆記', 380, '已上架', ('逢甲大學', '資訊工程學系', '計算機網路', '蔡老師'), 3, 'AI'),
    # 已成交的（讓「取得建議價格」有近半年的成交行情可以參考）
    ('mis-senior', '9789865027490', 'B', ['筆記'], '', 420, '已售出', ('靜宜大學', '資訊管理學系', '系統分析與設計', '王老師'), 60, 'AI'),
    ('ba-senior', '9789865027490', 'C', ['劃線'], '', 380, '已售出', ('靜宜大學', '資訊管理學系', '系統分析與設計', '王老師'), 45, 'AI'),
    ('pu-acct', '9789865027490', 'B', [], '', 450, '已售出', ('靜宜大學', '資訊管理學系', '系統分析與設計', '王老師'), 20, 'AI'),
    # 待審核的書（給後台審核 demo）
    ('thu-fin', '9789575116026', 'B', ['筆記'], '學校書單上的書，資料庫查不到所以自己填', 350, '已上架', ('東海大學', '資訊管理學系', '物件導向程式設計', '黃老師'), 1, 'AI'),
]
PENDING_BOOK = ('9789575116026', 'Java 物件導向程式設計', '王志偉', '博碩文化', 700)


def _member(prefix, password):
    if prefix in ('seller', 'buyer', 'admin'):
        return Member.query.filter_by(email=f'{prefix}@demo.tw').first()
    email = prefix + FAKE_DOMAIN
    m = Member.query.filter_by(email=email).first()
    if m is None:
        nick, school, dept = next((n, s, d) for p, n, s, d in FAKE_MEMBERS if p == prefix)
        m = Member(email=email, nickname=nick, school=school, dept=dept)
        m.set_password(password)
        db.session.add(m)
        db.session.flush()
    return m


def _photo(idx, name):
    with open(os.path.join(ASSETS, f'{idx:02d}_{name}.jpg'), 'rb') as f:
        return f.read()


def already_seeded():
    return Member.query.filter(Member.email.like('%' + FAKE_DOMAIN)).count() > 0


def seed_fake(password):
    seed_demo(password)                      # 先確保 demo 帳號與基本書籍存在
    if already_seeded():
        return False
    now = datetime.now()
    for p, *_ in FAKE_MEMBERS:
        _member(p, password)
    for isbn, title, author, pub, price in EXTRA_BOOKS:
        if not Book.query.filter_by(isbn=isbn).first():
            db.session.add(Book(isbn=isbn, title=title, author=author, publisher=pub, list_price=price, review_status='已審核'))
    pb = PENDING_BOOK
    if not Book.query.filter_by(isbn=pb[0]).first():
        db.session.add(Book(isbn=pb[0], title=pb[1], author=pb[2], publisher=pb[3], list_price=pb[4],
                            review_status='待審核', creator_id=_member('thu-fin', password).id))
    db.session.flush()

    buyer2 = _member('buyer2', password)
    made = []
    for i, (who, isbn, grade, tags, desc, price, status, ct, days, src) in enumerate(LISTINGS):
        seller = _member(who, password)
        book = Book.query.filter_by(isbn=isbn).first()
        l = Listing(member_id=seller.id, book_id=book.id, price=price, stock=1, status=status,
                    created_at=now - timedelta(days=days, hours=i))
        if status == '已售出':
            l.stock = 0
        db.session.add(l)
        db.session.flush()
        db.session.add(Photo(listing_id=l.id, part='封面', data=_photo(i, 'cover')))
        db.session.add(Photo(listing_id=l.id, part='內頁', data=_photo(i, 'inner')))
        a = Assessment(listing_id=l.id, grade=grade, description=desc or None, source=src)
        db.session.add(a)
        db.session.flush()
        a.set_tags(tags)
        tag = CourseTag.query.filter_by(school=ct[0], dept=ct[1], course=ct[2], teacher=ct[3]).first()
        if tag is None:
            tag = CourseTag(school=ct[0], dept=ct[1], course=ct[2], teacher=ct[3])
            db.session.add(tag)
        l.course_tags = [tag]
        if status == '已售出':
            room = ChatRoom(listing_id=l.id, buyer_id=buyer2.id, created_at=l.created_at)
            db.session.add(room)
            db.session.flush()
            db.session.add(MeetupProposal(room_id=room.id, proposer_id=buyer2.id, location='圖書館門口',
                                          meet_time=l.created_at + timedelta(days=2), other_ok=True, status='已確認'))
            db.session.add(Transaction(listing_id=l.id, buyer_id=buyer2.id, deal_price=price,
                                       dealt_at=l.created_at + timedelta(days=2)))
        made.append(l)

    # 買家 buyer@demo.tw：收藏兩本、和資管系學長聊過一本資料庫的書（面交提議待確認）
    buyer = _member('buyer', password)
    for idx in (1, 6):
        db.session.add(Favorite(member_id=buyer.id, listing_id=made[idx].id))
    l = made[3]
    room = ChatRoom(listing_id=l.id, buyer_id=buyer.id, created_at=now - timedelta(days=1))
    db.session.add(room)
    db.session.flush()
    seller = l.seller
    t = now - timedelta(hours=20)
    for sender, text, kind, mins in [
        (buyer, '學長你好，請問這本還在嗎？', '文字', 0),
        (seller, '還在喔！', '文字', 6),
        (buyer, '筆記多嗎？期末考會用到', '文字', 8),
        (seller, '只有前兩章有，後面很乾淨', '文字', 15),
        (buyer, f'{buyer.nickname} 提議面交：{(now + timedelta(days=2)):%m/%d} 12:10・學生餐廳', '面交提議', 20),
    ]:
        db.session.add(Message(room_id=room.id, sender_id=sender.id, content=text, msg_type=kind,
                               sent_at=t + timedelta(minutes=mins)))
    db.session.add(MeetupProposal(room_id=room.id, proposer_id=buyer.id, location='學生餐廳',
                                  meet_time=(now + timedelta(days=2)).replace(hour=12, minute=10, second=0, microsecond=0),
                                  status='待確認'))
    db.session.commit()
    return True


def _delete_listing(l):
    """刪掉一筆刊登與它底下的照片、書況、聊天、收藏、成交（中間表會跟著自動刪除）。"""
    for room in ChatRoom.query.filter_by(listing_id=l.id).all():
        Message.query.filter_by(room_id=room.id).delete()
        MeetupProposal.query.filter_by(room_id=room.id).delete()
        db.session.delete(room)
    Favorite.query.filter_by(listing_id=l.id).delete()
    Transaction.query.filter_by(listing_id=l.id).delete()
    Photo.query.filter_by(listing_id=l.id).delete()
    if l.assessment:
        db.session.delete(l.assessment)
    db.session.delete(l)


def clear_fake():
    """刪除假資料：@fake.demo.tw 帳號與它們的刊登、假資料替 seller@demo.tw 建的那筆、假資料加的書。"""
    fake_ids = [m.id for m in Member.query.filter(Member.email.like('%' + FAKE_DOMAIN)).all()]
    if not fake_ids:
        return 0
    with db.session.no_autoflush:
        for l in Listing.query.filter(Listing.member_id.in_(fake_ids)).all():
            _delete_listing(l)
        demo_seller = Member.query.filter_by(email='seller@demo.tw').first()
        if demo_seller:
            for l in Listing.query.filter_by(member_id=demo_seller.id, price=450, status='已上架').all():
                if l.assessment and l.assessment.description == LISTINGS[0][4]:
                    _delete_listing(l)
        db.session.flush()
        Favorite.query.filter(Favorite.member_id.in_(fake_ids)).delete(synchronize_session=False)
        for room in ChatRoom.query.filter(ChatRoom.buyer_id.in_(fake_ids)).all():
            Message.query.filter_by(room_id=room.id).delete()
            MeetupProposal.query.filter_by(room_id=room.id).delete()
            db.session.delete(room)
        Transaction.query.filter(Transaction.buyer_id.in_(fake_ids)).delete(synchronize_session=False)
        Message.query.filter(Message.sender_id.in_(fake_ids)).delete(synchronize_session=False)
        db.session.flush()
        for isbn, *_ in EXTRA_BOOKS + [PENDING_BOOK]:
            b = Book.query.filter_by(isbn=isbn).first()
            if b and not Listing.query.filter_by(book_id=b.id).first():
                db.session.delete(b)
        db.session.flush()
        Member.query.filter(Member.id.in_(fake_ids)).delete(synchronize_session=False)
    db.session.commit()
    return len(fake_ids)

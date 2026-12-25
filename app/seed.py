from .extensions import db
from .models import ConditionTag, 書況標籤預設值


def ensure_condition_tags():
    """確保 8 個預先定義的書況標籤存在（SRS 附錄 C）。"""
    existing = {t.name for t in ConditionTag.query.all()}
    for name in 書況標籤預設值:
        if name not in existing:
            db.session.add(ConditionTag(name=name))
    db.session.commit()


DEMO_ACCOUNTS = [
    ('admin@demo.tw', '平台管理者', None, None, '管理者'),
    ('seller@demo.tw', '賣書的學姊', '靜宜大學', '資訊管理學系', '一般會員'),
    ('buyer@demo.tw', '找書的學弟', '靜宜大學', '資訊管理學系', '一般會員'),
]
DEMO_BOOKS = [
    ('9789864345120', '資料庫系統理論與實務', '陳大明', '碁峰資訊', 650),
    ('9789865027490', '系統分析與設計', '王小華', '全華圖書', 720),
    ('9789863127703', 'Python 程式設計入門', '李美玲', '旗標出版', 580),
    ('9789864765263', '管理學：整合觀點與創新思維', '林志成', '華泰文化', 800),
]


def seed_demo(password):
    """建立 demo 帳號與書籍（已存在就跳過，可以重複執行）。"""
    from .models import Member, Book
    for email, nick, school, dept, role in DEMO_ACCOUNTS:
        if not Member.query.filter_by(email=email).first():
            m = Member(email=email, nickname=nick, school=school, dept=dept, role=role)
            m.set_password(password)
            db.session.add(m)
    for isbn, title, author, pub, price in DEMO_BOOKS:
        if not Book.query.filter_by(isbn=isbn).first():
            db.session.add(Book(isbn=isbn, title=title, author=author, publisher=pub,
                                list_price=price, review_status='已審核'))
    db.session.commit()

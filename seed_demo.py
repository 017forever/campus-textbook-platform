"""建立 demo 用的帳號與書籍資料。執行：python seed_demo.py

會建立：
- 管理者 admin@demo.tw / demo1234
- 賣家   seller@demo.tw / demo1234
- 買家   buyer@demo.tw  / demo1234
- 幾本書籍基本資料（可直接用 ISBN 帶入）
"""
from app import create_app
from app.extensions import db
from app.models import Member, Book

app = create_app()

ACCOUNTS = [
    ('admin@demo.tw', '平台管理者', None, None, '管理者'),
    ('seller@demo.tw', '賣書的學姊', '靜宜大學', '資訊管理學系', '一般會員'),
    ('buyer@demo.tw', '找書的學弟', '靜宜大學', '資訊管理學系', '一般會員'),
]
BOOKS = [
    ('9789864345120', '資料庫系統理論與實務', '陳大明', '碁峰資訊', 650),
    ('9789865027490', '系統分析與設計', '王小華', '全華圖書', 720),
    ('9789863127703', 'Python 程式設計入門', '李美玲', '旗標出版', 580),
    ('9789864765263', '管理學：整合觀點與創新思維', '林志成', '華泰文化', 800),
]

with app.app_context():
    for email, nick, school, dept, role in ACCOUNTS:
        if not Member.query.filter_by(email=email).first():
            m = Member(email=email, nickname=nick, school=school, dept=dept, role=role)
            m.set_password('demo1234')
            db.session.add(m)
    for isbn, title, author, pub, price in BOOKS:
        if not Book.query.filter_by(isbn=isbn).first():
            db.session.add(Book(isbn=isbn, title=title, author=author, publisher=pub,
                                list_price=price, review_status='已審核'))
    db.session.commit()
    print('demo 資料建立完成')

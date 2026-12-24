"""實體類別：對應 SDD 資料庫設計的 15 張資料表。

程式內使用英文名稱，資料表與欄位名稱維持 SDD 的中文命名
（例如 Member 類別 → 「會員」資料表，member_id → 「會員ID」欄位）。
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from .extensions import db

# ---------- 列舉型別 ----------
角色 = db.Enum('一般會員', '管理者', name='角色')
帳號狀態 = db.Enum('正常', '停權', name='帳號狀態')
書籍審核狀態 = db.Enum('待審核', '已審核', '已退回', name='書籍審核狀態')
刊登狀態 = db.Enum('草稿', '已上架', '已售出', '違規下架', name='刊登狀態')
書況等級 = db.Enum('A', 'B', 'C', 'D', name='書況等級')
判斷來源 = db.Enum('AI', '手動', name='判斷來源')
訊息類型 = db.Enum('文字', '面交提議', '系統', name='訊息類型')
面交狀態 = db.Enum('待確認', '已確認', '已取消', name='面交狀態')
操作類型 = db.Enum('停權', '解除停權', '下架', '恢復上架', '審核書籍', name='操作類型')

書況標籤預設值 = ['筆記', '劃線', '螢光筆', '泛黃', '摺痕', '破損', '水漬', '書皮磨損']


def Col(name, *args, **kw):
    """欄位名稱用中文；未指定 nullable 時預設為必填（NOT NULL）。"""
    kw.setdefault('nullable', False)
    return db.Column(name, *args, **kw)


# ---------- 中間表 ----------
評估標籤 = db.Table(
    '評估標籤',
    db.Column('評估ID', db.Integer, db.ForeignKey('書況評估.評估ID'), primary_key=True),
    db.Column('標籤ID', db.Integer, db.ForeignKey('書況標籤.標籤ID'), primary_key=True),
)
刊登課程標籤 = db.Table(
    '刊登課程標籤',
    db.Column('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'), primary_key=True),
    db.Column('標籤ID', db.Integer, db.ForeignKey('課程標籤.標籤ID'), primary_key=True),
)


class Member(UserMixin, db.Model):
    __tablename__ = '會員'
    id = Col('會員ID', db.Integer, primary_key=True)
    email = Col('Email', db.String(100), unique=True)
    password_hash = Col('密碼雜湊', db.String(255))
    nickname = Col('暱稱', db.String(30))
    school = Col('學校', db.String(50), nullable=True)
    dept = Col('學系', db.String(50), nullable=True)
    role = Col('角色', 角色, default='一般會員')
    status = Col('帳號狀態', 帳號狀態, default='正常')
    registered_at = Col('註冊日期', db.DateTime, default=datetime.now)

    listings = db.relationship('Listing', back_populates='seller', foreign_keys='Listing.member_id')

    # --- SDD 方法 ---
    def set_password(self, pwd):
        self.password_hash = generate_password_hash(pwd)

    def check_password(self, pwd):          # 驗證密碼(密碼)
        return check_password_hash(self.password_hash, pwd)

    def suspend(self):                      # 停權()
        self.status = '停權'

    def unsuspend(self):                    # 解除停權()
        self.status = '正常'

    @property
    def is_admin(self):                     # 是管理者()
        return self.role == '管理者'

    @property
    def is_active(self):                    # 停權者不可登入（Flask-Login 會檢查）
        return self.status == '正常'


class Book(db.Model):
    __tablename__ = '書籍'
    id = Col('書ID', db.Integer, primary_key=True)
    isbn = Col('ISBN', db.String(13), unique=True)
    title = Col('書名', db.String(200))
    author = Col('作者', db.String(100))
    publisher = Col('出版社', db.String(100))
    list_price = Col('新書定價', db.Integer, nullable=True)
    review_status = Col('審核狀態', 書籍審核狀態, default='已審核')
    reject_reason = Col('退回原因', db.String(200), nullable=True)
    creator_id = Col('新增者ID', db.Integer, db.ForeignKey('會員.會員ID'), nullable=True)

    listings = db.relationship('Listing', back_populates='book')

    def approve(self):                      # 審核通過()
        self.review_status = '已審核'
        self.reject_reason = None

    def reject(self, reason):               # 退回(原因)
        self.review_status = '已退回'
        self.reject_reason = reason


class Listing(db.Model):
    __tablename__ = '刊登'
    id = Col('刊登ID', db.Integer, primary_key=True)
    member_id = Col('會員ID', db.Integer, db.ForeignKey('會員.會員ID'))
    book_id = Col('書ID', db.Integer, db.ForeignKey('書籍.書ID'))
    price = Col('售價', db.Integer)
    stock = Col('庫存', db.Integer, default=1)
    suggest_min = Col('建議價下限', db.Integer, nullable=True)
    suggest_max = Col('建議價上限', db.Integer, nullable=True)
    status = Col('狀態', 刊登狀態, default='草稿')
    removed_reason = Col('下架原因', db.String(100), nullable=True)
    created_at = Col('刊登時間', db.DateTime, default=datetime.now)
    __table_args__ = (
        db.CheckConstraint('"售價" >= 0', name='售價不可為負'),
        db.CheckConstraint('"庫存" >= 0', name='庫存不可為負'),
    )

    seller = db.relationship('Member', back_populates='listings', foreign_keys=[member_id])
    book = db.relationship('Book', back_populates='listings')
    photos = db.relationship('Photo', back_populates='listing', cascade='all, delete-orphan',
                             order_by='Photo.id')
    assessment = db.relationship('Assessment', back_populates='listing', uselist=False,
                                 cascade='all, delete-orphan')
    course_tags = db.relationship('CourseTag', secondary=刊登課程標籤)

    # --- SDD 方法 ---
    def publish(self):                      # 發布()
        self.status = '已上架'

    def save_draft(self):                   # 存成草稿()
        self.status = '草稿'

    def change_price(self, new_price):      # 修改售價(新售價)
        self.price = new_price

    def change_stock(self, stock):          # 修改庫存(庫存)：改為 0 時自動變成已售出
        self.stock = stock
        if stock == 0:
            self.status = '已售出'

    def decrease_stock(self):               # 減少庫存()
        self.stock -= 1
        if self.stock <= 0:
            self.stock = 0
            self.status = '已售出'
        return self.stock

    def hide(self):                         # 隱藏()（停權時暫停顯示）
        if self.status == '已上架':
            self.status = '草稿'

    def take_down(self, reason):            # 違規下架(原因)
        self.status = '違規下架'
        self.removed_reason = reason

    def restore(self):                      # 恢復上架()
        self.status = '已上架'
        self.removed_reason = None

    @property
    def cover(self):
        return self.photos[0].url if self.photos else None


class Photo(db.Model):
    __tablename__ = '照片'
    id = Col('照片ID', db.Integer, primary_key=True)
    listing_id = Col('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'))
    part = Col('部位', db.String(20), default='書況')
    # 照片直接存進資料庫（BYTEA），Render 免費方案重新部署也不會遺失
    data = db.deferred(Col('圖片資料', db.LargeBinary, nullable=False))
    listing = db.relationship('Listing', back_populates='photos')

    @property
    def url(self):
        from flask import url_for
        return url_for('photo.show', photo_id=self.id)


class ConditionTag(db.Model):
    __tablename__ = '書況標籤'
    id = Col('標籤ID', db.Integer, primary_key=True)
    name = Col('名稱', db.String(10), unique=True)


class Assessment(db.Model):
    __tablename__ = '書況評估'
    id = Col('評估ID', db.Integer, primary_key=True)
    listing_id = Col('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'), unique=True)
    grade = Col('等級', 書況等級)
    description = Col('書況說明', db.String(200), nullable=True)
    source = Col('判斷來源', 判斷來源)
    assessed_at = Col('評估時間', db.DateTime, default=datetime.now)

    listing = db.relationship('Listing', back_populates='assessment')
    tags = db.relationship('ConditionTag', secondary=評估標籤)

    def change_grade(self, grade):          # 修改等級(等級)
        self.grade = grade
        self.source = '手動'

    def set_tags(self, names):              # 設定標籤(標籤清單)：只接受預先定義的標籤
        self.tags = ConditionTag.query.filter(ConditionTag.name.in_(names)).all()


class CourseTag(db.Model):
    __tablename__ = '課程標籤'
    id = Col('標籤ID', db.Integer, primary_key=True)
    school = Col('學校', db.String(50))
    dept = Col('學系', db.String(50), nullable=True)
    course = Col('課程名稱', db.String(100))
    teacher = Col('授課教授', db.String(50), nullable=True)

    def label(self):
        return ' / '.join(x for x in [self.school, self.dept, self.course, self.teacher] if x)


class Favorite(db.Model):
    __tablename__ = '收藏'
    id = Col('收藏ID', db.Integer, primary_key=True)
    member_id = Col('會員ID', db.Integer, db.ForeignKey('會員.會員ID'))
    listing_id = Col('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'))
    created_at = Col('收藏時間', db.DateTime, default=datetime.now)
    __table_args__ = (db.UniqueConstraint('會員ID', '刊登ID', name='收藏不可重複'),)
    listing = db.relationship('Listing')


class ChatRoom(db.Model):
    __tablename__ = '聊天室'
    id = Col('聊天室ID', db.Integer, primary_key=True)
    listing_id = Col('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'))
    buyer_id = Col('買家ID', db.Integer, db.ForeignKey('會員.會員ID'))
    created_at = Col('建立時間', db.DateTime, default=datetime.now)
    __table_args__ = (db.UniqueConstraint('刊登ID', '買家ID', name='聊天室不可重複'),)

    listing = db.relationship('Listing')
    buyer = db.relationship('Member')
    messages = db.relationship('Message', back_populates='room', order_by='Message.id')
    proposals = db.relationship('MeetupProposal', back_populates='room', order_by='MeetupProposal.id')

    def confirmed_proposal(self):           # 取得已確認的面交提議
        for p in reversed(self.proposals):
            if p.status == '已確認':
                return p
        return None


class Message(db.Model):
    __tablename__ = '訊息'
    id = Col('訊息ID', db.Integer, primary_key=True)
    room_id = Col('聊天室ID', db.Integer, db.ForeignKey('聊天室.聊天室ID'))
    sender_id = Col('發送者ID', db.Integer, db.ForeignKey('會員.會員ID'))
    content = Col('內容', db.String(500))
    msg_type = Col('訊息類型', 訊息類型, default='文字')
    sent_at = Col('傳送時間', db.DateTime, default=datetime.now)
    room = db.relationship('ChatRoom', back_populates='messages')
    sender = db.relationship('Member')


class MeetupProposal(db.Model):
    __tablename__ = '面交提議'
    id = Col('提議ID', db.Integer, primary_key=True)
    room_id = Col('聊天室ID', db.Integer, db.ForeignKey('聊天室.聊天室ID'))
    proposer_id = Col('提議者ID', db.Integer, db.ForeignKey('會員.會員ID'))
    location = Col('地點', db.String(100))
    meet_time = Col('面交時間', db.DateTime)
    proposer_ok = Col('提議方確認', db.Boolean, default=True)
    other_ok = Col('對方確認', db.Boolean, default=False)
    status = Col('狀態', 面交狀態, default='待確認')
    room = db.relationship('ChatRoom', back_populates='proposals')
    proposer = db.relationship('Member')

    def confirm(self):                      # 確認()
        self.other_ok = True
        if self.proposer_ok:
            self.status = '已確認'

    def cancel(self):                       # 取消()
        self.status = '已取消'


class Transaction(db.Model):
    __tablename__ = '成交紀錄'
    id = Col('成交ID', db.Integer, primary_key=True)
    listing_id = Col('刊登ID', db.Integer, db.ForeignKey('刊登.刊登ID'))
    buyer_id = Col('買家ID', db.Integer, db.ForeignKey('會員.會員ID'))
    deal_price = Col('成交價格', db.Integer)
    dealt_at = Col('成交時間', db.DateTime, default=datetime.now)
    listing = db.relationship('Listing')


class AdminLog(db.Model):
    __tablename__ = '管理紀錄'
    id = Col('紀錄ID', db.Integer, primary_key=True)
    operator_id = Col('操作者ID', db.Integer, db.ForeignKey('會員.會員ID'))
    action = Col('操作類型', 操作類型)
    target_id = Col('對象ID', db.Integer)
    reason = Col('原因', db.String(200), nullable=True)
    operated_at = Col('操作時間', db.DateTime, default=datetime.now)

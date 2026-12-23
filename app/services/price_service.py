"""價格計算服務：依 SRS 附錄 A、B 計算建議價格區間。"""
from datetime import datetime, timedelta
from sqlalchemy import func
from ..extensions import db
from ..models import Transaction, Listing, Book

折舊率 = {'A': 0.70, 'B': 0.55, 'C': 0.40, 'D': 0.25}
成交權重 = 0.5          # 附錄 B：0.5 × P₀ + 0.5 × 成交均價
最少成交筆數 = 3
參考期間 = timedelta(days=183)   # 近 6 個月


def round10(x):
    return int(round(x / 10.0)) * 10


def get_average_deal(isbn):
    """取得成交均價(ISBN)：回傳 (均價, 筆數)。"""
    since = datetime.now() - 參考期間
    avg, cnt = (db.session.query(func.avg(Transaction.deal_price), func.count(Transaction.id))
                .join(Listing, Transaction.listing_id == Listing.id)
                .join(Book, Listing.book_id == Book.id)
                .filter(Book.isbn == isbn, Transaction.dealt_at >= since)
                .one())
    return (float(avg) if avg is not None else None), int(cnt or 0)


def calc_suggested_price(list_price, grade, isbn):
    """計算建議價格(新書定價, 等級, ISBN)。

    回傳 dict：{low, high, base, avg, count, basis}；無法計算時回傳 None。
    """
    avg, cnt = get_average_deal(isbn)
    base = list_price * 折舊率[grade] if list_price else None
    has_market = avg is not None and cnt >= 最少成交筆數

    if base is not None and has_market:
        p = (1 - 成交權重) * base + 成交權重 * avg
        basis = f'新書定價 {list_price} 元 × {int(折舊率[grade]*100)}%，結合近半年 {cnt} 筆成交均價 {round(avg)} 元'
    elif base is not None:
        p = base
        basis = f'新書定價 {list_price} 元 × 書況 {grade} 級折舊率 {int(折舊率[grade]*100)}%'
    elif has_market:
        p = avg
        basis = f'無新書定價，依近半年 {cnt} 筆成交均價 {round(avg)} 元'
    else:
        return None
    return {'low': round10(p * 0.9), 'high': round10(p * 1.1), 'base': round(p),
            'avg': avg, 'count': cnt, 'basis': basis}

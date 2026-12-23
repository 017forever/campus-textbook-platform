"""書籍查詢控制器：搜尋書籍、查看商品頁、價格比對、收藏（TBM_SRS_B001～B003）。

目前先完成首頁列表；搜尋篩選、商品頁、比價、收藏會在下一步補上。
"""
from flask import Blueprint, render_template
from flask_login import login_required
from ..models import Listing

bp = Blueprint('search', __name__)


@bp.route('/')
@login_required
def index():
    listings = (Listing.query.filter_by(status='已上架')
                .order_by(Listing.created_at.desc()).limit(20).all())
    return render_template('index.html', listings=listings)

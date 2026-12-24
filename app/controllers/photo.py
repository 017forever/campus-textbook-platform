"""照片輸出：從資料庫讀出圖片資料回傳給瀏覽器。"""
from flask import Blueprint, Response, abort
from ..extensions import db
from ..models import Photo

bp = Blueprint('photo', __name__)


@bp.route('/photo/<int:photo_id>.jpg')
def show(photo_id):
    photo = db.session.get(Photo, photo_id)
    if photo is None or not photo.data:
        abort(404)
    resp = Response(photo.data, mimetype='image/jpeg')
    resp.headers['Cache-Control'] = 'public, max-age=86400'   # 瀏覽器快取一天
    return resp

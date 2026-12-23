"""圖片壓縮服務：統一轉成最長邊 1280 像素的 JPEG。"""
import os
import uuid
from PIL import Image, ImageOps
from flask import current_app

最長邊 = 1280
允許格式 = {'jpg', 'jpeg', 'png', 'webp', 'heic', 'gif'}


def allowed(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in 允許格式


def compress_photo(file_storage):
    """壓縮照片(照片) → 檔案路徑（相對於 static）。非圖片會丟出 ValueError。"""
    try:
        img = Image.open(file_storage.stream)
        img = ImageOps.exif_transpose(img)          # 依手機拍攝方向轉正
    except Exception as e:
        raise ValueError('不是有效的圖片檔') from e
    img = img.convert('RGB')
    img.thumbnail((最長邊, 最長邊))
    name = f'{uuid.uuid4().hex}.jpg'
    folder = current_app.config['UPLOAD_FOLDER']
    os.makedirs(folder, exist_ok=True)
    img.save(os.path.join(folder, name), 'JPEG', quality=85)
    return f'uploads/{name}'

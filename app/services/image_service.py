"""圖片壓縮服務：統一轉成最長邊 1280 像素的 JPEG。"""
import io
from PIL import Image, ImageOps

最長邊 = 1280
允許格式 = {'jpg', 'jpeg', 'png', 'webp', 'heic', 'gif'}


def allowed(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in 允許格式


def compress_photo(file_storage):
    """壓縮照片(照片) → 圖片資料（JPEG bytes）。非圖片會丟出 ValueError。"""
    try:
        img = Image.open(file_storage.stream)
        img = ImageOps.exif_transpose(img)          # 依手機拍攝方向轉正
    except Exception as e:
        raise ValueError('不是有效的圖片檔') from e
    img = img.convert('RGB')
    img.thumbnail((最長邊, 最長邊))
    buf = io.BytesIO()
    img.save(buf, 'JPEG', quality=82)
    return buf.getvalue()

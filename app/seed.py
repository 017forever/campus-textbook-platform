from .extensions import db
from .models import ConditionTag, 書況標籤預設值


def ensure_condition_tags():
    """確保 8 個預先定義的書況標籤存在（SRS 附錄 C）。"""
    existing = {t.name for t in ConditionTag.query.all()}
    for name in 書況標籤預設值:
        if name not in existing:
            db.session.add(ConditionTag(name=name))
    db.session.commit()

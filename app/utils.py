"""共用小工具：ISBN 檢查與轉換。"""
import re


def clean_isbn(raw):
    return re.sub(r'[^0-9Xx]', '', raw or '').upper()


def isbn10_valid(s):
    if not re.fullmatch(r'\d{9}[\dX]', s):
        return False
    total = sum((10 - i) * (10 if c == 'X' else int(c)) for i, c in enumerate(s))
    return total % 11 == 0


def isbn13_valid(s):
    if not re.fullmatch(r'\d{13}', s):
        return False
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(s))
    return total % 10 == 0


def to_isbn13(raw):
    """回傳標準化的 ISBN-13；格式或檢查碼錯誤時回傳 None。"""
    s = clean_isbn(raw)
    if len(s) == 13 and isbn13_valid(s):
        return s
    if len(s) == 10 and isbn10_valid(s):
        core = '978' + s[:9]
        check = (10 - sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(core)) % 10) % 10
        return core + str(check)
    return None

"""AI 書況分析服務：呼叫外部視覺模型（Groq），並檢查回傳結果是否合法。"""
import base64
import json
import os
import re
import concurrent.futures
from flask import current_app
from ..models import 書況標籤預設值

PROMPT = (
    '你是二手教科書書況鑑定員。請看照片判斷書況，只回傳 JSON，格式：'
    '{"is_book": true/false, "grade": "A|B|C|D", "tags": [..], "description": "一句繁體中文說明"}。'
    '等級：A 近全新（無筆記無劃線、幾乎無磨損）；B 良好（少量筆記或劃線、輕微使用痕跡）；'
    'C 普通（明顯筆記劃線螢光筆，或泛黃摺痕）；D 較差（大量筆記、破損、水漬或書皮嚴重磨損，但可讀）。'
    f'tags 只能從這些選：{"、".join(書況標籤預設值)}。description 40 字以內。'
)


def _encode(path):
    with open(path, 'rb') as f:
        return 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode()


def _call_model(paths, api_key, model):
    from groq import Groq
    client = Groq(api_key=api_key)
    content = [{'type': 'text', 'text': PROMPT}]
    for p in paths[:3]:                              # 模型一次最多 3 張
        content.append({'type': 'image_url', 'image_url': {'url': _encode(p)}})
    resp = client.chat.completions.create(
        model=model,
        messages=[{'role': 'user', 'content': content}],
        response_format={'type': 'json_object'},
        temperature=0.2,
    )
    text = resp.choices[0].message.content or ''
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.S).strip()
    return json.loads(text)


def check_result(result):
    """檢查結果合法(結果)：等級必須是 A～D；標籤只保留預先定義值。"""
    if not isinstance(result, dict):
        return None
    if result.get('is_book') is False:
        return {'is_book': False}
    grade = str(result.get('grade', '')).strip().upper()
    if grade not in ('A', 'B', 'C', 'D'):
        return None
    tags = [t for t in result.get('tags', []) if t in 書況標籤預設值]
    desc = str(result.get('description', ''))[:200]
    return {'is_book': True, 'grade': grade, 'tags': tags, 'description': desc}


def analyze(photo_rel_paths):
    """分析書況(照片路徑) → {'ok': True, grade, tags, description} 或 {'ok': False, reason}。"""
    cfg = current_app.config
    if not cfg.get('GROQ_API_KEY'):
        return {'ok': False, 'reason': '尚未設定 AI 金鑰，請手動選擇書況'}
    static = os.path.join(current_app.root_path, 'static')
    paths = [os.path.join(static, p) for p in photo_rel_paths]
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(_call_model, paths, cfg['GROQ_API_KEY'], cfg['GROQ_VISION_MODEL'])
    try:
        raw = fut.result(timeout=cfg.get('AI_TIMEOUT_SECONDS', 30))
    except concurrent.futures.TimeoutError:
        return {'ok': False, 'reason': 'AI 分析逾時，請手動選擇書況'}
    except Exception:
        return {'ok': False, 'reason': 'AI 服務暫時無法使用，請手動選擇書況'}
    finally:
        ex.shutdown(wait=False)               # 逾時時不等背景執行緒，直接回應使用者
    checked = check_result(raw)
    if checked is None:
        return {'ok': False, 'reason': 'AI 回傳結果不合法，請手動選擇書況'}
    if not checked['is_book']:
        return {'ok': False, 'reason': '照片看起來不是書籍，請重新拍攝', 'not_book': True}
    return {'ok': True, **checked}

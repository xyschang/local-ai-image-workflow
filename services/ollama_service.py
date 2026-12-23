"""講一句話拆選項：優先 Ollama 本機 LLM，連不上時規則關鍵字降級。

降級會誠實標示 engine=rule-based，不假裝 LLM 有回應。
"""
import json
import os
import urllib.request

from services.url_guard import validate_service_url

KEYWORDS = {
    "subject": {"風景": "landscape", "山": "landscape", "湖": "landscape", "建築": "architecture",
                "產品": "product", "商品": "product", "城市": "city", "街道": "city"},
    "scene": {"高山": "mountain-lake", "湖泊": "mountain-lake", "海岸": "coast", "海邊": "coast",
              "攝影棚": "studio", "棚拍": "studio", "老城": "old-town", "巷": "old-town",
              "中庭": "atrium"},
    "style": {"水彩": "watercolor", "極簡": "minimal", "電影": "cinematic", "寫實": "photo",
              "攝影": "photo"},
    "lighting": {"清晨": "morning", "黃昏": "golden", "日落": "golden", "陰天": "overcast",
                 "棚燈": "studio-light"},
    "composition": {"全景": "wide", "廣角": "wide", "特寫": "closeup", "對稱": "symmetry",
                    "三分": "rule-thirds"},
}
DEFAULTS = {"subject": "landscape", "scene": "mountain-lake", "style": "photo",
            "lighting": "morning", "composition": "rule-thirds"}


def parse_sentence(text, options, base_url=None):
    llm = _try_ollama(text, options, base_url)
    if llm:
        return {"selection": {**DEFAULTS, **llm}, "engine": "ollama"}
    sel = dict(DEFAULTS)
    for group, mapping in KEYWORDS.items():
        for word, oid in mapping.items():
            if word in text:
                sel[group] = oid
                break
    return {"selection": sel, "engine": "rule-based（Ollama 未連線，關鍵字降級）"}


def status(base_url=None):
    """連線測試：有自填網址用自填，否則讀環境變數。"""
    base = validate_service_url(
        base_url or os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"), "Ollama")
    try:
        with urllib.request.urlopen(f"{base}/api/tags", timeout=3) as r:
            data = json.loads(r.read())
        models = [m.get("name") for m in data.get("models", [])]
        return {"online": True, "base_url": base, "models": models}
    except Exception as e:
        return {"online": False, "base_url": base,
                "detail": f"連不上 {base}：{type(e).__name__}。"
                          "沒關係，拆選項會用規則關鍵字降級。"}


def _try_ollama(text, options, base_url=None):
    # 前端自填優先，其次環境變數
    base = validate_service_url(
        base_url or os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"), "Ollama")
    model = os.environ.get("OLLAMA_MODEL", "llama3.1")
    catalog = {g: [o["id"] for o in opts] for g, opts in options.items()}
    prompt = (f"從句子拆出圖片選項，只回 JSON，鍵為 {list(catalog)}，"
              f"值只能從 {json.dumps(catalog, ensure_ascii=False)} 選。句子：{text}")
    try:
        body = json.dumps({"model": model, "prompt": prompt, "stream": False,
                           "format": "json"}).encode()
        req = urllib.request.Request(f"{base}/api/generate", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            parsed = json.loads(json.loads(r.read())["response"])
        return {g: v for g, v in parsed.items()
                if g in catalog and v in catalog[g]} or None
    except Exception:
        return None

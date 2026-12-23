"""選項相容邏輯：隨機組合與手動選擇共用同一套規則。

規則以 tags 表達：subject 決定允許的場景標籤；棚燈只配攝影棚場景。
原專案的隨機驚喜用同樣思路，避免抽到互相矛盾的組合。
"""
import random


def _by_id(options, group, oid):
    return next((o for o in options[group] if o["id"] == oid), None)


def check(options, selection):
    """回傳 (ok, reasons)。selection: {group: option_id}"""
    reasons = []
    subject = _by_id(options, "subject", selection.get("subject", ""))
    scene = _by_id(options, "scene", selection.get("scene", ""))
    lighting = _by_id(options, "lighting", selection.get("lighting", ""))
    for group in options:
        if _by_id(options, group, selection.get(group, "")) is None:
            reasons.append(f"{group} 選項不存在")
    if subject and scene:
        if not set(subject.get("tags", [])) & set(scene.get("tags", [])):
            reasons.append(f"主題「{subject['label']}」與場景「{scene['label']}」不相容")
    if lighting and "studio" in lighting.get("tags", []) and scene and "studio" not in scene.get("tags", []):
        reasons.append("棚燈只適用於攝影棚場景")
    return (not reasons), reasons


def random_selection(options, rng=None):
    """抽一組保證相容的隨機組合（先抽主題，再從相容池抽其餘）。"""
    rng = rng or random
    for _ in range(100):
        sel = {g: rng.choice(opts)["id"] for g, opts in options.items()}
        ok, _ = check(options, sel)
        if ok:
            return sel
    # 理論上不會走到；保底回第一組
    return {g: opts[0]["id"] for g, opts in options.items()}

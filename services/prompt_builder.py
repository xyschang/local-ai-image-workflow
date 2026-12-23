"""把結構化選項組裝成送進 ComfyUI 的正/負向提示詞。"""

NEGATIVE = "blurry, low quality, distorted, watermark, text"


def build(options, selection, extra=""):
    parts = []
    for group in ("subject", "scene", "style", "lighting", "composition"):
        opt = next((o for o in options[group] if o["id"] == selection.get(group)), None)
        if opt:
            parts.append(opt["prompt"])
    if extra.strip():
        parts.append(extra.strip())
    return ", ".join(parts), NEGATIVE

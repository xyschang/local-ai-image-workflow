"""本機 AI 生圖工作流系統（公開示範版）

架構：Flask 後端 + REST API 串 ComfyUI + SQLite 圖庫（選項快照）
      + Ollama 一句話拆選項 + PWA 殼 + 批次生成 + 手機區網操作。
示範版預設 mock 生成，無 ComfyUI 也能完整展示流程。使用者可在前端頁面
自己填 ComfyUI / Ollama 網址連結生成（只存瀏覽器 localStorage，經 header
當次傳入，伺服器不儲存）；環境變數 COMFYUI_URL / OLLAMA_URL 仍支援，
header 優先。都沒設定時 DEMO_MOCK=0 才走環境變數的真實串接。
"""
import hashlib
import json
import os
import random
import socket
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from services import compatibility, ollama_service, prompt_builder
from services.comfyui_client import ComfyUIClient
from services.gallery_service import Gallery
from services.url_guard import InvalidServiceUrl

BASE = Path(__file__).parent
OPTIONS = json.loads((BASE / "presets" / "options.json").read_text(encoding="utf-8"))
OUTPUT_DIR = BASE / "outputs"
OUTPUT_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
gallery = Gallery(BASE / "gallery.db")


def _comfy_from_request():
    """使用者前端自填網址走 header 當次使用、不儲存；沒填讀環境變數。"""
    return ComfyUIClient(request.headers.get("X-ComfyUI-URL") or None)


def _ollama_url_from_request():
    return request.headers.get("X-Ollama-URL") or None


@app.errorhandler(InvalidServiceUrl)
def _invalid_url(e):
    return jsonify({"error": str(e)}), 400


@app.route("/")
def index():
    return send_from_directory(BASE / "templates", "index.html")


@app.route("/service-worker.js")
def service_worker():
    return send_from_directory(BASE / "static", "service-worker.js",
                               mimetype="application/javascript")


@app.route("/manifest.webmanifest")
def manifest():
    return send_from_directory(BASE / "static", "manifest.webmanifest",
                               mimetype="application/manifest+json")


@app.route("/api/options")
def api_options():
    return jsonify(OPTIONS)


@app.route("/api/comfyui/status")
def api_comfy_status():
    try:
        return jsonify(_comfy_from_request().status())
    except InvalidServiceUrl as e:  # 狀態查詢回 200 + 訊息，前端直接顯示
        return jsonify({"online": False, "mock": False, "detail": str(e)})


@app.route("/api/ollama/status")
def api_ollama_status():
    try:
        return jsonify(ollama_service.status(_ollama_url_from_request()))
    except InvalidServiceUrl as e:
        return jsonify({"online": False, "detail": str(e)})


@app.route("/api/ollama/parse", methods=["POST"])
def api_ollama_parse():
    text = (request.get_json(silent=True) or {}).get("text", "").strip()
    if not text:
        return jsonify({"error": "請輸入一句話描述"}), 400
    return jsonify(ollama_service.parse_sentence(
        text, OPTIONS, _ollama_url_from_request()))


@app.route("/api/random")
def api_random():
    return jsonify({"selection": compatibility.random_selection(OPTIONS)})


@app.route("/api/lan-info")
def api_lan_info():
    """手機區網操作：回傳本機區網 IP，手機同 Wi-Fi 開啟即可操作。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        ip = "127.0.0.1"
    return jsonify({"lan_url": f"http://{ip}:{os.environ.get('PORT', '5000')}",
                    "note": "手機與電腦同一區網開啟此網址；PWA 安裝需 HTTPS（可用 Tailscale serve）"})


def _mock_image(selection, prompt, seed):
    """mock 生成：依選項雜湊產生中性漸層示意圖（SVG），誠實標示 MOCK。"""
    digest = hashlib.md5(f"{prompt}{seed}".encode()).hexdigest()
    c1, c2 = f"#{digest[:6]}", f"#{digest[6:12]}"
    labels = []
    for group in ("subject", "scene", "style", "lighting", "composition"):
        opt = next((o for o in OPTIONS[group] if o["id"] == selection.get(group)), None)
        if opt:
            labels.append(opt["label"])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="832" height="1216">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
<rect width="832" height="1216" fill="url(#g)"/>
<circle cx="416" cy="480" r="180" fill="rgba(255,255,255,.35)"/>
<text x="416" y="760" font-size="44" fill="#fff" text-anchor="middle" font-family="sans-serif">MOCK 示意圖</text>
<text x="416" y="830" font-size="34" fill="#fff" text-anchor="middle" font-family="sans-serif">{' · '.join(labels)}</text>
<text x="416" y="890" font-size="26" fill="rgba(255,255,255,.85)" text-anchor="middle" font-family="sans-serif">seed {seed}</text>
</svg>"""
    name = f"mock-{digest[:12]}-{seed}.svg"
    (OUTPUT_DIR / name).write_text(svg, encoding="utf-8")
    return name


def _generate_one(selection, extra="", comfy=None):
    ok, reasons = compatibility.check(OPTIONS, selection)
    if not ok:
        return None, reasons, None
    prompt, negative = prompt_builder.build(OPTIONS, selection, extra)
    seed = random.randint(0, 2**31 - 1)
    comfy = comfy or ComfyUIClient()
    status = comfy.status()
    warning = None
    if status["online"] and not status["mock"]:
        prompt_id = comfy.queue_prompt(prompt, negative, seed)
        image, mode = f"comfyui:{prompt_id}", "comfyui"
    else:
        image, mode = _mock_image(selection, prompt, seed), "mock"
        if not status["mock"]:  # 有設定真實網址但連不上：誠實標示本次是 mock
            warning = f"{status['detail']} 本次為 MOCK 示意圖，不是真實生成。"
    gen_id = gallery.add(image, prompt, negative, selection, mode)
    return gallery.get(gen_id), None, warning


@app.route("/api/generate", methods=["POST"])
def api_generate():
    body = request.get_json(silent=True) or {}
    selection = body.get("selection") or {}
    batch = max(1, min(int(body.get("batch", 1)), 4))  # 批次上限 4
    comfy = _comfy_from_request()
    results, warning = [], None
    try:
        for _ in range(batch):
            item, reasons, warning = _generate_one(
                selection, body.get("extra", ""), comfy)
            if reasons:
                return jsonify({"error": "選項不相容", "reasons": reasons}), 400
            results.append(item)
    except Exception as e:  # ComfyUI 連上了卻送不出：友善錯誤，不假造圖片
        return jsonify({"error": f"ComfyUI 生成送出失敗：{type(e).__name__}。"
                                 "請確認 ComfyUI 正常運作與模型存在。"}), 502
    return jsonify({"results": results, "warning": warning})


@app.route("/api/gallery")
def api_gallery():
    return jsonify(gallery.list(request.args.get("q", ""),
                                request.args.get("favorite") == "1"))


@app.route("/api/gallery/<int:gen_id>", methods=["DELETE"])
def api_gallery_delete(gen_id):
    return jsonify({"deleted": gallery.delete(gen_id)})


@app.route("/api/gallery/<int:gen_id>/favorite", methods=["POST"])
def api_gallery_favorite(gen_id):
    item = gallery.toggle_favorite(gen_id)
    return (jsonify(item), 200) if item else (jsonify({"error": "not found"}), 404)


@app.route("/outputs/<path:filename>")
def outputs(filename):
    return send_from_directory(OUTPUT_DIR, filename)


if __name__ == "__main__":
    # 區網操作：綁 0.0.0.0 讓同 Wi-Fi 手機可連；debug 只由環境變數開
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG") == "1")

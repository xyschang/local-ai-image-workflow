"""ComfyUI REST client：狀態檢查、送 workflow、輪詢 history、取圖。

網址來源優先序：前端 header（使用者在頁面自己填）> 環境變數 COMFYUI_URL。
有使用者自填網址時走真實串接；都沒有且 DEMO_MOCK 未關時為 mock 展示。
"""
import json
import os
import urllib.error
import urllib.request
import uuid

from services.url_guard import validate_service_url

TIMEOUT_STATUS = 3
TIMEOUT_QUEUE = 10


class ComfyUIClient:
    def __init__(self, base_url=None):
        """base_url 為使用者前端自填網址（已驗證）；None 時讀環境變數。"""
        if base_url:
            self.base_url = validate_service_url(base_url, "ComfyUI")
            self.mock = False
            self.source = "browser"
        else:
            self.base_url = validate_service_url(
                os.environ.get("COMFYUI_URL", "http://127.0.0.1:8188"), "ComfyUI")
            self.mock = os.environ.get("DEMO_MOCK", "1") != "0"
            self.source = "env" if os.environ.get("COMFYUI_URL") else "default"

    def status(self):
        if self.mock:
            return {"online": False, "mock": True, "base_url": self.base_url,
                    "detail": "Mock 示範模式（尚未連結 ComfyUI）"}
        try:
            with urllib.request.urlopen(f"{self.base_url}/system_stats",
                                        timeout=TIMEOUT_STATUS) as r:
                data = json.loads(r.read())
            return {"online": True, "mock": False, "base_url": self.base_url,
                    "detail": data.get("system", {})}
        except Exception as e:  # 連不上誠實回報，UI 維持 mock 並提示
            return {"online": False, "mock": False, "base_url": self.base_url,
                    "detail": f"連不上 {self.base_url}：{type(e).__name__}。"
                              "請確認 ComfyUI 已啟動、網址與 port 正確，"
                              "且與瀏覽器同機或區網可達。"}

    def queue_prompt(self, prompt, negative, seed=0):
        """送出最小 workflow，回傳 prompt_id。真實模式才呼叫。"""
        workflow = {
            "3": {"class_type": "KSampler", "inputs": {
                "seed": seed, "steps": 30, "cfg": 7.0, "sampler_name": "euler_ancestral",
                "scheduler": "normal", "denoise": 1.0,
                "model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0],
                "latent_image": ["5", 0]}},
            "4": {"class_type": "CheckpointLoaderSimple", "inputs": {
                "ckpt_name": os.environ.get("COMFYUI_CHECKPOINT", "model.safetensors")}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {
                "width": 832, "height": 1216, "batch_size": 1}},
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["4", 1]}},
            "9": {"class_type": "SaveImage", "inputs": {
                "filename_prefix": "demo", "images": ["8", 0]}},
            "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        }
        body = json.dumps({"prompt": workflow, "client_id": uuid.uuid4().hex}).encode()
        req = urllib.request.Request(f"{self.base_url}/prompt", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=TIMEOUT_QUEUE) as r:
            return json.loads(r.read())["prompt_id"]

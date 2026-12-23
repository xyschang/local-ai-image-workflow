import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import pytest  # noqa: E402

from services import compatibility, ollama_service, prompt_builder  # noqa: E402
from services.comfyui_client import ComfyUIClient  # noqa: E402
from services.url_guard import InvalidServiceUrl, validate_service_url  # noqa: E402

OPTIONS = json.loads((Path(__file__).parent.parent / "presets" / "options.json")
                     .read_text(encoding="utf-8"))


def test_random_always_compatible():
    for _ in range(200):
        ok, reasons = compatibility.check(OPTIONS, compatibility.random_selection(OPTIONS))
        assert ok, reasons


def test_incompatible_detected():
    sel = {"subject": "product", "scene": "mountain-lake", "style": "photo",
           "lighting": "studio-light", "composition": "wide"}
    ok, reasons = compatibility.check(OPTIONS, sel)
    assert not ok and len(reasons) == 2


def test_parse_sentence_fallback():
    r = ollama_service.parse_sentence("黃昏海岸的水彩全景", OPTIONS)
    assert r["selection"]["scene"] == "coast"
    assert r["selection"]["style"] == "watercolor"
    assert r["selection"]["lighting"] == "golden"


def test_prompt_builder():
    sel = compatibility.random_selection(OPTIONS)
    prompt, negative = prompt_builder.build(OPTIONS, sel)
    assert prompt and "blurry" in negative


def test_url_guard_allows_local_and_lan():
    assert validate_service_url("http://127.0.0.1:8188/") == "http://127.0.0.1:8188"
    assert validate_service_url("http://192.168.1.10:8188") == "http://192.168.1.10:8188"
    assert validate_service_url("https://example.com:8443/comfy/") == \
        "https://example.com:8443/comfy"


def test_url_guard_blocks_metadata_and_bad_scheme():
    for bad in ("http://169.254.169.254/latest/meta-data",
                "http://metadata.google.internal",
                "http://100.100.100.200",
                "file:///etc/passwd",
                "ftp://127.0.0.1",
                "http://user:pass@127.0.0.1:8188",
                "not-a-url"):
        with pytest.raises(InvalidServiceUrl):
            validate_service_url(bad)


def test_user_url_means_real_mode_offline_is_honest():
    client = ComfyUIClient("http://127.0.0.1:9")  # 沒人聽的 port
    assert client.mock is False
    st = client.status()
    assert st["online"] is False and st["mock"] is False
    assert "127.0.0.1:9" in st["detail"]


def test_no_user_url_defaults_to_mock(monkeypatch):
    monkeypatch.delenv("COMFYUI_URL", raising=False)
    monkeypatch.delenv("DEMO_MOCK", raising=False)
    st = ComfyUIClient().status()
    assert st["mock"] is True and st["online"] is False

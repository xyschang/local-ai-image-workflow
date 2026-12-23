"""使用者自填服務網址的 SSRF 防護。

本系統的用途就是連使用者自己的本機/區網 ComfyUI 與 Ollama，
所以 localhost 與區網 IP 必須允許；但雲端 metadata 位址一律擋下，
避免公開部署時被拿來探測雲端主機的內部服務。
"""
import ipaddress
from urllib.parse import urlparse

# 已知雲端 metadata 位址/主機名（AWS/GCP/Azure/Alibaba）
BLOCKED_HOSTS = {
    "169.254.169.254",
    "169.254.170.2",
    "fd00:ec2::254",
    "100.100.100.200",
    "metadata.google.internal",
    "metadata",
}


class InvalidServiceUrl(ValueError):
    pass


def validate_service_url(url, label="服務"):
    """驗證並正規化使用者填的服務網址，回傳去掉尾斜線的 base URL。"""
    url = (url or "").strip()
    if not url:
        raise InvalidServiceUrl(f"請填{label}網址")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise InvalidServiceUrl(f"{label}網址只允許 http:// 或 https:// 開頭")
    if not parsed.hostname:
        raise InvalidServiceUrl(f"{label}網址格式不正確，例：http://127.0.0.1:8188")
    if parsed.username or parsed.password:
        raise InvalidServiceUrl(f"{label}網址不要放帳號密碼")
    if parsed.query or parsed.fragment:
        raise InvalidServiceUrl(f"{label}網址不要帶 ?參數 或 #片段")
    host = parsed.hostname.lower()
    if host in BLOCKED_HOSTS:
        raise InvalidServiceUrl(f"{label}網址指向雲端 metadata 位址，已擋下")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_link_local or ip.is_multicast or ip.is_unspecified):
        # 169.254.0.0/16 link-local 含 metadata；localhost/區網/公開 IP 放行
        raise InvalidServiceUrl(f"{label}網址指向 link-local 位址，已擋下")
    try:
        port = parsed.port
    except ValueError:
        raise InvalidServiceUrl(f"{label}網址的 port 不正確")
    base = f"{parsed.scheme}://{host}"
    if ":" in host and not host.startswith("["):  # IPv6
        base = f"{parsed.scheme}://[{host}]"
    if port:
        base += f":{port}"
    path = parsed.path.rstrip("/")
    if path:
        base += path
    return base

# 本機 AI 生圖工作流系統（示範版）

把本機 ComfyUI 包成好操作的網頁工作流：結構化選項精靈、一句話拆選項、
相容性檢查、批次生成、SQLite 圖庫（結果與選項快照一起保存）、PWA 手機操作。

> 本 repo 為公開示範版：選項與圖片皆為中性範例（風景／建築／產品攝影），
> 預設 mock 生成模式，沒有 ComfyUI 也能完整展示流程；
> 自己有 ComfyUI 的使用者可在前端頁面填網址連結，立刻切真實生成。

## 架構

```mermaid
flowchart LR
  UI[瀏覽器 / PWA 殼] -->|REST API| Flask[Flask 後端]
  Flask --> Compat[選項相容邏輯]
  Flask --> Prompt[提示詞組裝]
  Flask -->|POST /prompt| Comfy[ComfyUI 本機服務]
  Flask -->|一句話拆選項| Ollama[Ollama 本機 LLM]
  Flask --> DB[(SQLite 圖庫<br/>結果＋選項快照)]
  Comfy -.連不上時.-> Mock[Mock 示意圖降級]
```

```
app.py                  Flask 路由與生成流程
services/
  comfyui_client.py     ComfyUI REST client（狀態/送 workflow）
  gallery_service.py    SQLite 圖庫（入庫/搜尋/星標/刪除）
  ollama_service.py     一句話拆選項（Ollama 優先、規則降級）
  url_guard.py          使用者自填網址 SSRF 防護（擋雲端 metadata 位址）
  compatibility.py      選項相容規則（手選與隨機共用）
  prompt_builder.py     選項 → 正/負向提示詞
presets/options.json    結構化選項（主題/場景/風格/光線/構圖）
templates/ static/      前端精靈、圖庫、PWA manifest + service worker
tests/                  相容邏輯與拆選項測試
```

## 技術棧

Python · Flask · SQLite · ComfyUI REST API · Ollama · 原生 JS · PWA（manifest + service worker）

## 功能

- **選項精靈**：主題／場景／風格／光線／構圖結構化選擇，不用手寫提示詞
- **相容檢查**：矛盾組合（例：產品攝影＋高山湖泊、棚燈＋戶外場景）擋下並說明原因
- **隨機組合**：只從相容池抽，不會抽到矛盾組合
- **一句話拆選項**：Ollama 本機 LLM 解析；未連線時規則關鍵字降級並誠實標示引擎
- **批次生成**：一次 1／2／4 張
- **SQLite 圖庫**：生成結果與當下選項快照一起入庫，可搜尋、星標、刪除、一鍵回填重生
- **前端連結設定**：ComfyUI / Ollama 網址在頁面上自己填、連線測試、儲存/清除；
  設定只存使用者瀏覽器 localStorage，經 header 當次傳入，**伺服器不儲存**；
  連上自動切真實生成，連不上維持 Mock 並友善提示
- **Mock 降級**：ComfyUI 未啟動時回傳標示 MOCK 的示意圖，流程不中斷
- **手機區網操作**：綁 0.0.0.0，`/api/lan-info` 回傳區網網址；PWA 可加入主畫面
  （完整安裝需 HTTPS，可用 Tailscale serve 取得）

## 如何執行

在專案資料夾內執行（已在資料夾內就不用再 `cd`）。

Windows PowerShell：
```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
# 開瀏覽器 http://127.0.0.1:5000，預設 mock 模式
```

macOS / Linux：
```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python app.py
# 開瀏覽器 http://127.0.0.1:5000，預設 mock 模式
```

接真實 ComfyUI（推薦：前端設定）：先在本機啟動 ComfyUI，開啟頁面後在
「連結設定」填 ComfyUI 網址（預設 `http://127.0.0.1:8188`），按連線測試、
儲存並連結，橫幅變綠色「已連 ComfyUI」就是真實生成模式。Ollama 網址
（預設 `http://127.0.0.1:11434`）可選填，沒填拆選項用規則降級。
注意：ComfyUI 需與瀏覽器同機或區網可達；區網連別台電腦時 ComfyUI
啟動要加 `--listen 0.0.0.0`，瀏覽器跨來源被擋時可加 `--enable-cors-header`。
設定只存在你自己的瀏覽器，清除瀏覽器資料就消失，共用電腦用完請按清除設定。

也可以用環境變數接真實 ComfyUI（前端有填時以瀏覽器設定優先）：

Windows PowerShell：
```powershell
$env:DEMO_MOCK="0"; $env:COMFYUI_URL="http://127.0.0.1:8188"; $env:COMFYUI_CHECKPOINT="<你的模型.safetensors>"
.\.venv\Scripts\python.exe app.py
```

macOS / Linux：
```bash
DEMO_MOCK=0 COMFYUI_URL=http://127.0.0.1:8188 COMFYUI_CHECKPOINT=<你的模型.safetensors> ./.venv/bin/python app.py
```

環境變數：`PORT`、`FLASK_DEBUG=1`（預設關）、`OLLAMA_URL`、`OLLAMA_MODEL`。

## API

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/options` | 結構化選項清單 |
| GET | `/api/comfyui/status` | ComfyUI 連線 / mock 狀態（header `X-ComfyUI-URL` 可帶使用者自填網址） |
| GET | `/api/ollama/status` | Ollama 連線狀態（header `X-Ollama-URL`） |
| POST | `/api/ollama/parse` | 一句話拆選項 `{text}` |
| GET | `/api/random` | 隨機相容組合 |
| POST | `/api/generate` | 生成 `{selection, batch}`（batch ≤ 4） |
| GET | `/api/gallery?q=&favorite=1` | 圖庫搜尋 / 星標篩選 |
| POST | `/api/gallery/<id>/favorite` | 星標切換 |
| DELETE | `/api/gallery/<id>` | 刪除紀錄 |
| GET | `/api/lan-info` | 手機區網網址 |

## 測試

Windows PowerShell：`.\.venv\Scripts\python.exe -m pytest tests/ -q`
macOS / Linux：`./.venv/bin/python -m pytest tests/ -q`

## 開發方式

本人主導規格、邊界與驗收，並親手操作 ComfyUI（模型、參數、生成品質判斷）；
程式由 AI 協作完成，我負責拆解流程、定義相容規則與失敗降級、逐項驗證產出並找出錯誤修正。

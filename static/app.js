const GROUPS = {subject:"主題",scene:"場景",style:"風格",lighting:"光線",composition:"構圖"};
const LS_COMFY = "demo.comfyuiUrl", LS_OLLAMA = "demo.ollamaUrl";
let options = {}, selection = {};

// 設定只存使用者瀏覽器 localStorage，經 header 當次傳給後端，伺服器不儲存
function savedHeaders() {
  const h = {};
  const comfy = localStorage.getItem(LS_COMFY);
  const ollama = localStorage.getItem(LS_OLLAMA);
  if (comfy) h["X-ComfyUI-URL"] = comfy;
  if (ollama) h["X-Ollama-URL"] = ollama;
  return h;
}

async function api(path, opts = {}, headersOverride) {
  const headers = {...savedHeaders(), ...(headersOverride || {}), ...(opts.headers || {})};
  const r = await fetch(path, {...opts, headers});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((data.reasons || [data.error || r.status]).join("；"));
  return data;
}

function setBanner(text, cls) {
  const el = document.getElementById("status");
  el.textContent = text;
  el.className = "badge" + (cls ? " " + cls : "");
}

async function refreshStatus(headersOverride) {
  try {
    const st = await api("/api/comfyui/status", {}, headersOverride);
    if (st.online) setBanner(`✅ 已連 ComfyUI：${st.base_url}（真實生成模式）`, "real");
    else if (st.mock) setBanner("🧪 Mock 示範模式（尚未連結 ComfyUI，填下方設定可自己連結生成）", "warn-badge");
    else setBanner(`⚠️ Mock 示範模式（${st.detail}）`, "warn-badge");
    return st;
  } catch (e) {
    setBanner(`⚠️ Mock 示範模式（${e.message}）`, "warn-badge");
    return null;
  }
}

function loadSettingsInputs() {
  document.getElementById("comfyUrl").value =
    localStorage.getItem(LS_COMFY) || "http://127.0.0.1:8188";
  document.getElementById("ollamaUrl").value =
    localStorage.getItem(LS_OLLAMA) || "";
}

async function testConnection() {
  const info = document.getElementById("settingsInfo");
  const comfy = document.getElementById("comfyUrl").value.trim();
  const ollama = document.getElementById("ollamaUrl").value.trim();
  info.textContent = "連線測試中…";
  const headers = {};
  if (comfy) headers["X-ComfyUI-URL"] = comfy;
  if (ollama) headers["X-Ollama-URL"] = ollama;
  const msgs = [];
  try {
    const st = await api("/api/comfyui/status", {}, headers);
    msgs.push(st.online ? `✅ ComfyUI 連上了：${st.base_url}`
                        : `⚠️ ComfyUI：${st.detail}`);
  } catch (e) { msgs.push(`⚠️ ComfyUI：${e.message}`); }
  if (ollama) {
    try {
      const os = await api("/api/ollama/status", {}, headers);
      msgs.push(os.online ? `✅ Ollama 連上了：${os.base_url}`
                          : `⚠️ Ollama：${os.detail}`);
    } catch (e) { msgs.push(`⚠️ Ollama：${e.message}`); }
  }
  info.textContent = msgs.join("　");
}

function renderWizard() {
  const box = document.getElementById("wizard");
  box.innerHTML = "";
  for (const [group, label] of Object.entries(GROUPS)) {
    const div = document.createElement("div"); div.className = "group";
    div.innerHTML = `<h3>${label}</h3>`;
    const chips = document.createElement("div"); chips.className = "chips";
    for (const opt of options[group]) {
      const b = document.createElement("button");
      b.className = "chip" + (selection[group] === opt.id ? " on" : "");
      b.textContent = opt.label;
      b.onclick = () => { selection[group] = opt.id; renderWizard(); };
      chips.appendChild(b);
    }
    div.appendChild(chips); box.appendChild(div);
  }
}

async function loadGallery() {
  const q = encodeURIComponent(document.getElementById("search").value);
  const fav = document.getElementById("favOnly").checked ? "&favorite=1" : "";
  const items = await api(`/api/gallery?q=${q}${fav}`);
  const grid = document.getElementById("gallery");
  document.getElementById("galleryEmpty").style.display = items.length ? "none" : "";
  grid.innerHTML = "";
  for (const it of items) {
    const div = document.createElement("div"); div.className = "item";
    const img = it.image.startsWith("comfyui:")
      ? "" : `<img src="/outputs/${it.image}" alt="生成示意圖">`;
    div.innerHTML = `${img}<div class="meta">#${it.id} · ${it.mode}<br>${it.prompt}</div>`;
    const actions = document.createElement("div"); actions.className = "actions";
    const favBtn = document.createElement("button");
    favBtn.textContent = it.favorite ? "★ 已星標" : "☆ 星標";
    favBtn.onclick = async () => { await api(`/api/gallery/${it.id}/favorite`, {method:"POST"}); loadGallery(); };
    const applyBtn = document.createElement("button");
    applyBtn.textContent = "套用選項";
    applyBtn.onclick = () => { selection = {...it.options}; renderWizard();
      document.getElementById("genInfo").textContent = `已回填 #${it.id} 的選項快照，可直接重生`; };
    const delBtn = document.createElement("button");
    delBtn.textContent = "刪除";
    delBtn.onclick = async () => { await api(`/api/gallery/${it.id}`, {method:"DELETE"}); loadGallery(); };
    actions.append(favBtn, applyBtn, delBtn); div.appendChild(actions); grid.appendChild(div);
  }
}

async function init() {
  options = await api("/api/options");
  selection = (await api("/api/random")).selection;
  renderWizard();
  loadSettingsInputs();
  await refreshStatus();
  const lan = await api("/api/lan-info");
  document.getElementById("lan").textContent = `${lan.lan_url} — ${lan.note}`;
  await loadGallery();
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/service-worker.js");
}

document.getElementById("parseBtn").onclick = async () => {
  const text = document.getElementById("sentence").value.trim();
  if (!text) return;
  try {
    const r = await api("/api/ollama/parse", {method:"POST",
      headers:{"Content-Type":"application/json"}, body: JSON.stringify({text})});
    selection = r.selection; renderWizard();
    document.getElementById("parseInfo").textContent = `拆解引擎：${r.engine}`;
  } catch (e) { document.getElementById("parseInfo").textContent = e.message; }
};
document.getElementById("randomBtn").onclick = async () => {
  selection = (await api("/api/random")).selection; renderWizard();
};
document.getElementById("genBtn").onclick = async () => {
  const info = document.getElementById("genInfo");
  info.textContent = "生成中…";
  try {
    const r = await api("/api/generate", {method:"POST",
      headers:{"Content-Type":"application/json"},
      body: JSON.stringify({selection, batch: +document.getElementById("batch").value})});
    info.textContent = `完成 ${r.results.length} 張，已入庫（模式：${r.results[0].mode}）`
      + (r.warning ? `　⚠️ ${r.warning}` : "");
    await loadGallery();
  } catch (e) { info.textContent = e.message; }
};
document.getElementById("testBtn").onclick = testConnection;
document.getElementById("saveBtn").onclick = async () => {
  const comfy = document.getElementById("comfyUrl").value.trim();
  const ollama = document.getElementById("ollamaUrl").value.trim();
  if (comfy) localStorage.setItem(LS_COMFY, comfy); else localStorage.removeItem(LS_COMFY);
  if (ollama) localStorage.setItem(LS_OLLAMA, ollama); else localStorage.removeItem(LS_OLLAMA);
  const info = document.getElementById("settingsInfo");
  info.textContent = "設定已存到你的瀏覽器，連結檢查中…";
  const st = await refreshStatus();
  info.textContent = st && st.online
    ? "✅ 已儲存並連上 ComfyUI，現在是真實生成模式。"
    : "設定已存到你的瀏覽器；目前連不上，維持 Mock 展示，ComfyUI 開好後按連線測試確認。";
};
document.getElementById("clearBtn").onclick = async () => {
  localStorage.removeItem(LS_COMFY);
  localStorage.removeItem(LS_OLLAMA);
  loadSettingsInputs();
  document.getElementById("settingsInfo").textContent =
    "設定已清除，回到 Mock 示範模式。";
  await refreshStatus();
};
document.getElementById("search").oninput = loadGallery;
document.getElementById("favOnly").onchange = loadGallery;
init();

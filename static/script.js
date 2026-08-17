const chat = document.getElementById('chat');
const sendBtn = document.getElementById('sendBtn');
const welcome = document.getElementById('welcome');
const convList = document.getElementById('convList');
const settingsPanel = document.getElementById('settingsPanel');
const btnSettings = document.getElementById('btnSettings');
const dimensionsPanel = document.getElementById('dimensionsPanel');

let currentConvId = null;
let isGenerating = false;
let settingsOpen = false;
let dims = [];
const matchTimers = {};
const suggestTimers = {};
let livePreviews = {}; // message_id -> {base64, img}
const RATING_META = {
    safe: { zh: '全年龄', desc: '零擦边' },
    sensitive: { zh: '敏感', desc: '禁全裸 · 禁性行为' },
    nsfw: { zh: 'NSFW', desc: '可有性行为 · 禁暴力' },
    explicit: { zh: '露骨', desc: '性行为 · 可含暴力' },
};

// ====== Settings ======
function toggleSettings() {
    settingsOpen = !settingsOpen;
    settingsPanel.classList.toggle('open', settingsOpen);
    btnSettings.classList.toggle('active', settingsOpen);
}

function getParams() {
    const [w, h] = document.getElementById('paramRes').value.split(',').map(Number);
    return {
        steps: parseInt(document.getElementById('paramSteps').value),
        cfg_scale: parseFloat(document.getElementById('paramCfg').value),
        width: w, height: h,
        negative_prompt: document.getElementById('paramNeg').value.trim(),
    };
}

// ====== Dimension panel ======
async function loadDimensions() {
    try {
        const res = await fetch('/tag-library');
        dims = await res.json();
    } catch (err) {
        dimensionsPanel.innerHTML = '<div class="dim-error">无法加载标签库</div>';
        return;
    }

    dimensionsPanel.innerHTML = '';
    dims.sort((a, b) => a.order - b.order);
    dims.forEach(dim => {
        const box = document.createElement('div');
        box.className = 'dim-box';
        if (dim.id === 'rating') {
            box.classList.add('rating-box');
            box.innerHTML = `
                <div class="dim-head">
                    <span class="dim-name">${escapeHtml(dim.name)}</span>
                    <span class="dim-hint">点击选择评级</span>
                </div>
                <div class="rating-tabs" data-target="${dim.id}"></div>
                <input type="hidden" class="dim-input" data-id="rating">
                <div class="dim-result">
                    <div class="dim-matched" data-target="${dim.id}"></div>
                    <div class="dim-unmatched" data-target="${dim.id}"></div>
                </div>`;
            dimensionsPanel.appendChild(box);
            const tabs = box.querySelector('.rating-tabs');
            (dim.options || []).forEach(opt => {
                const meta = RATING_META[opt.en] || {};
                const btn = document.createElement('button');
                btn.type = 'button';
                btn.className = 'rating-tab';
                btn.dataset.en = opt.en;
                btn.title = opt.en;
                btn.innerHTML = '<span class="rating-tab-name">' + escapeHtml(meta.zh || (opt.zh && opt.zh[0]) || opt.en) + '</span>' +
                    (meta.desc ? '<span class="rating-tab-desc">' + escapeHtml(meta.desc) + '</span>' : '');
                btn.addEventListener('click', () => selectRating(box, btn));
                tabs.appendChild(btn);
            });
        } else {
            box.innerHTML = `
                <div class="dim-head">
                    <span class="dim-name">${escapeHtml(dim.name)}</span>
                    <span class="dim-hint">${dim.tag_count} 个标签</span>
                </div>
                <textarea class="dim-input" data-id="${dim.id}" placeholder="${escapeHtml(dim.placeholder)}"></textarea>
                <div class="suggest-box" data-target="${dim.id}"></div>
                <div class="dim-result">
                    <div class="dim-matched" data-target="${dim.id}"></div>
                    <div class="dim-unmatched" data-target="${dim.id}"></div>
                </div>`;
            dimensionsPanel.appendChild(box);

            const input = box.querySelector('.dim-input');
            input.addEventListener('input', () => {
                clearTimeout(matchTimers[dim.id]);
                matchTimers[dim.id] = setTimeout(() => matchDimension(dim.id, input.value), 200);
                clearTimeout(suggestTimers[dim.id]);
                suggestTimers[dim.id] = setTimeout(() => suggestDimension(dim.id, input.value), 150);
            });
            input.addEventListener('blur', () => {
                setTimeout(() => {
                    const sb = dimensionsPanel.querySelector('.suggest-box[data-target="' + dim.id + '"]');
                    if (sb) sb.style.display = 'none';
                }, 150);
            });
            const sb = box.querySelector('.suggest-box');
            sb.style.top = (input.offsetTop + input.offsetHeight + 4) + 'px';
        }
    });
    updateSendBtn();
}

async function matchDimension(id, text) {
    const matchedEl = dimensionsPanel.querySelector(`.dim-matched[data-target="${id}"]`);
    const unmatchedEl = dimensionsPanel.querySelector(`.dim-unmatched[data-target="${id}"]`);
    if (!text.trim()) {
        matchedEl.innerHTML = '';
        unmatchedEl.innerHTML = '';
        return;
    }
    try {
        const res = await fetch('/match', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ dimension: id, text }),
        });
        const data = await res.json();
        matchedEl.innerHTML = data.matched.map(item => {
            const zh = pickZh(item, text);
            let cls = 'tag-chip';
            let label = escapeHtml(zh);
            if (item.custom) {
                cls += ' tag-chip-custom';
                label = '<span class="chip-badge">自定义</span>' + label;
            } else if (item.auto_series) {
                cls += ' tag-chip-auto';
                label = '<span class="chip-badge">作品</span>' + label;
            }
            return `<span class="${cls}" title="${escapeHtml(item.en)}">${label}</span>`;
        }).join('');
        if (data.unmatched) {
            unmatchedEl.innerHTML = `<span class="unmatched-warn">未识别：${escapeHtml(data.unmatched)}</span>`;
        } else {
            unmatchedEl.innerHTML = '';
        }
    } catch (err) {
        matchedEl.innerHTML = '';
        unmatchedEl.innerHTML = '';
    }
}

function pickZh(item, inputText) {
    const zh = Array.isArray(item.zh) && item.zh.length ? item.zh : [];
    if (!zh.length) return item.en;
    const t = String(inputText || '').replace(/[^\w\u4e00-\u9fff]/g, '');
    for (const z of zh) {
        if (t && t.includes(z)) return z;
    }
    return zh[0];
}

async function suggestDimension(id, text) {
    const sb = dimensionsPanel.querySelector('.suggest-box[data-target="' + id + '"]');
    if (!sb) return;
    const q = String(text || '').trim();
    if (!q) { sb.style.display = 'none'; return; }
    try {
        const res = await fetch('/suggest?dimension=' + encodeURIComponent(id) + '&q=' + encodeURIComponent(q));
        const data = await res.json();
        const items = data.items || [];
        if (!items.length) { sb.style.display = 'none'; return; }
        sb.innerHTML = items.map(item => {
            const zh = pickZh(item, q);
            return '<div class="suggest-item" data-zh="' + escapeHtml(zh) + '" data-en="' + escapeHtml(item.en) + '">' +
                '<span class="suggest-zh">' + escapeHtml(zh) + '</span>' +
                '<span class="suggest-en">' + escapeHtml(item.en) + '</span></div>';
        }).join('');
        sb.querySelectorAll('.suggest-item').forEach(el => {
            el.onmousedown = (ev) => {
                ev.preventDefault();
                applySuggestion(id, el);
                sb.style.display = 'none';
            };
        });
        sb.style.display = 'block';
    } catch (err) {
        sb.style.display = 'none';
    }
}

function applySuggestion(id, itemEl) {
    const input = dimensionsPanel.querySelector('.dim-input[data-id="' + id + '"]');
    const zh = itemEl.getAttribute('data-zh') || itemEl.getAttribute('data-en') || '';
    if (!input || !zh) return;
    const start = (input.selectionStart != null) ? input.selectionStart : input.value.length;
    const before = input.value.slice(0, start);
    const after = input.value.slice(start);
    const m = before.match(/\s*[^\s]+$/);
    let newBefore = before;
    if (m) newBefore = before.slice(0, m.index);
    const sep = (newBefore && !newBefore.endsWith(' ')) ? ' ' : '';
    input.value = newBefore + sep + zh + (after ? ' ' + after : '');
    const cp = newBefore.length + sep.length + zh.length;
    input.selectionStart = input.selectionEnd = cp;
    input.focus();
    matchDimension(id, input.value);
}

function selectRating(box, btn) {
    const input = box.querySelector('.dim-input');
    const en = btn.dataset.en || '';
    if (input.value === en) {
        // 再次点击取消选择
        input.value = '';
        btn.classList.remove('active');
    } else {
        input.value = en;
        box.querySelectorAll('.rating-tab').forEach(t => t.classList.toggle('active', t === btn));
    }
    matchDimension('rating', input.value);
    updateSendBtn();
}

function updateSendBtn() {
    const anyFilled = dimensionsPanel.querySelectorAll('.dim-input').length > 0 &&
        Array.from(dimensionsPanel.querySelectorAll('.dim-input')).some(el => el.value.trim() !== '');
    sendBtn.disabled = !anyFilled || isGenerating;
}

document.addEventListener('input', e => {
    if (e.target && e.target.classList.contains('dim-input')) updateSendBtn();
});

// ====== Send ======
function sendPrompt() {
    if (isGenerating || sendBtn.disabled) return;
    const dimensions = {};
    dimensionsPanel.querySelectorAll('.dim-input').forEach(input => {
        const val = input.value.trim();
        if (val) dimensions[input.dataset.id] = val;
    });
    doSend({ dimensions });
}

// ====== Common send logic ======
async function doSend(body) {
    isGenerating = true;
    sendBtn.disabled = true;
    if (welcome) welcome.style.display = 'none';

    const parts = [];
    for (const [id, text] of Object.entries(body.dimensions || {})) {
        const dim = dims.find(d => d.id === id);
        let display = text;
        if (id === 'rating' && RATING_META[text]) display = RATING_META[text].zh + ' (' + text + ')';
        parts.push(`${dim ? dim.name : id}：${display}`);
    }
    addUserBubble(parts.join('\n') || '(未填写)');

    body.params = getParams();
    body.conversation_id = currentConvId;

    const progRow = addProgressRow('正在匹配标签...');

    try {
        const res = await fetch('/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
        const { message_id, conversation_id } = await res.json();
        currentConvId = conversation_id;
        loadConversations();

        const eventSource = new EventSource('/stream/' + message_id);

        eventSource.onmessage = (e) => {
            const data = JSON.parse(e.data);

            if (data.status === 'matching') {
                progRow.querySelector('span').textContent = '正在匹配标签...';
            } else if (data.status === 'tags') {
                progRow.remove();
                addTagsBlock(data.tags, data.unmatched || {}, data.rating || {});
                const pvRow = document.createElement('div');
                pvRow.className = 'msg-row assistant';
                pvRow.innerHTML = '<div class="msg-bubble"><div class="preview-wrap"><img class="preview-img" alt="绘制中..."></div></div>';
                chat.appendChild(pvRow);
                livePreviews[message_id] = { base64: '', img: pvRow.querySelector('img') };
                const barHtml = '<div class="progress-track"><div class="progress-fill" id="progressFill" style="width:0%"></div></div><span class="progress-pct" id="progressPct">0/' + body.params.steps + '</span>';
                progRow.innerHTML = '<span>正在绘制 (' + body.params.steps + ' 步)...</span><div class="progress-row">' + barHtml + '</div>';
                chat.appendChild(progRow);
            } else if (data.status === 'generating') {
                // already shown in tags handler
            } else if (data.status === 'preview') {
                const lp = livePreviews[message_id];
                if (lp) {
                    lp.base64 = data.image_base64;
                    lp.img.src = 'data:image/jpeg;base64,' + data.image_base64;
                }
            } else if (data.status === 'progress') {
                const fill = document.getElementById('progressFill');
                const pct = document.getElementById('progressPct');
                if (fill) fill.style.width = data.pct + '%';
                if (pct) pct.textContent = data.step + '/' + data.total;
            } else if (data.status === 'done') {
                if (progRow && progRow.parentNode) progRow.remove();
                delete livePreviews[message_id];
                eventSource.close();
                addImageBlock(data.image_base64);
                finishGenerate();
            } else if (data.status === 'error') {
                if (progRow && progRow.parentNode) progRow.remove();
                delete livePreviews[message_id];
                addErrorRow(data.error);
                eventSource.close();
                finishGenerate();
            }
        };

        eventSource.onerror = () => { eventSource.close(); finishGenerate(); };

    } catch (err) {
        if (progRow && progRow.parentNode) progRow.remove();
        addErrorRow('网络错误');
        finishGenerate();
    }
}

function finishGenerate() {
    isGenerating = false;
    updateSendBtn();
}

// ====== Sidebar ======
function toggleSidebar() { document.getElementById('sidebar').classList.toggle('collapsed'); }

async function loadConversations() {
    const res = await fetch('/conversations');
    const data = await res.json();
    convList.innerHTML = '';
    data.forEach(c => {
        const div = document.createElement('div');
        div.className = 'conv-item' + (c.id === currentConvId ? ' active' : '');
        div.innerHTML = '<span class="title">' + escapeHtml(c.title) + '</span><button class="btn-delete" onclick="event.stopPropagation();deleteConv(' + c.id + ')">x</button>';
        div.onclick = () => openConversation(c.id);
        convList.appendChild(div);
    });
}

async function openConversation(id) {
    currentConvId = id;
    const res = await fetch('/conversations/' + id);
    const msgs = await res.json();
    chat.innerHTML = '';
    if (welcome) welcome.style.display = 'none';
    msgs.forEach(m => {
        if (m.role === 'user') addUserBubble(m.content);
        else if (m.role === 'assistant' && (m.tags || m.image_base64 || livePreviews[m.id])) {
            const live = livePreviews[m.id];
            const base64 = m.image_base64 || (live && live.base64);
            const mime = (!m.image_base64 && live && live.base64) ? 'jpeg' : 'png';
            const rowEl = addAssistantResult(m.tags, base64, mime);
            if (live && !m.image_base64 && rowEl) live.img = rowEl.querySelector('img');
        }
    });
    loadConversations(); scrollToBottom();
}

async function deleteConv(id) {
    await fetch('/conversations/' + id, { method: 'DELETE' });
    if (currentConvId === id) newConversation();
    loadConversations();
}

function newConversation() {
    currentConvId = null; chat.innerHTML = '';
    if (welcome) { welcome.style.display = ''; chat.appendChild(welcome); }
    loadConversations();
}

// ====== UI helpers ======
function addUserBubble(text) {
    const row = document.createElement('div'); row.className = 'msg-row user';
    row.innerHTML = '<div class="msg-bubble">' + escapeHtml(text) + '</div>';
    chat.appendChild(row); scrollToBottom();
}

function addProgressRow(text) {
    const row = document.createElement('div'); row.className = 'status-row';
    row.innerHTML = '<span class="dot"></span><span>' + text + '</span>';
    chat.appendChild(row); scrollToBottom();
    return row;
}

function addErrorRow(text) {
    const row = document.createElement('div'); row.className = 'status-row error-row';
    row.innerHTML = '<span>' + escapeHtml(text) + '</span>';
    chat.appendChild(row); scrollToBottom();
}

function addTagsBlock(tags, unmatched, rating) {
    let warn = '';
    const entries = Object.entries(unmatched || {});
    if (entries.length) {
        const names = entries.map(([id, text]) => {
            const dim = dims.find(d => d.id === id);
            return `${dim ? dim.name : id}：${text}`;
        });
        warn = '<div class="unmatched-summary">未识别内容：' + escapeHtml(names.join('；')) + '</div>';
    }
    if (rating && rating.warning) {
        warn += '<div class="rating-warning">⚠ 评级提示：' + escapeHtml(rating.warning) + '</div>';
    }
    const row = document.createElement('div'); row.className = 'msg-row assistant';
    row.innerHTML = '<div class="msg-bubble"><div class="tags-block"><span class="tags-label">标签</span>' + escapeHtml(tags) + '</div>' + warn + '</div>';
    chat.appendChild(row); scrollToBottom();
}

function addImageBlock(base64) {
    const row = document.createElement('div'); row.className = 'msg-row assistant';
    row.innerHTML = '<div class="msg-bubble"><div class="img-block"><img src="data:image/png;base64,' + base64 + '" alt="生成结果" loading="lazy" /><div class="img-caption">生成完成</div></div></div>';
    chat.appendChild(row); scrollToBottom();
}

function addAssistantResult(tags, base64, mime) {
    let html = '<div class="msg-bubble">';
    if (tags) html += '<div class="tags-block"><span class="tags-label">标签</span>' + escapeHtml(tags) + '</div>';
    if (base64) html += '<div class="img-block"><img src="data:image/' + (mime || 'png') + ';base64,' + base64 + '" alt="历史记录" loading="lazy" /></div>';
    html += '</div>';
    const row = document.createElement('div'); row.className = 'msg-row assistant';
    row.innerHTML = html; chat.appendChild(row);
    return row;
}

function scrollToBottom() { chat.scrollTo({ top: chat.scrollHeight, behavior: 'smooth' }); }
function escapeHtml(text) { const div = document.createElement('div'); div.textContent = text; return div.innerHTML; }

// ====== Init ======
loadDimensions();
loadConversations();

const API_BASE = '';

const CATEGORY_RU = {
    INN: 'ИНН', KPP: 'КПП', OGRN: 'ОГРН', BIK: 'БИК', ACCOUNT: 'Банковский счёт',
    PASSPORT: 'Паспорт', IBAN: 'IBAN', SWIFT: 'SWIFT', EMAIL: 'Email',
    PHONE: 'Телефон', URL: 'Ссылка', PERSON: 'ФИО', COMPANY: 'Компания',
    ADDRESS: 'Адрес', AMOUNT: 'Сумма', CONTRACT: 'Номер договора', DATE: 'Дата',
};

let authToken = localStorage.getItem('incognito_token');
let currentUser = localStorage.getItem('incognito_user');

if (authToken && currentUser) {
    showApp();
} else {
    showLogin();
}

function escapeHtml(text) {
    return String(text)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function highlightBefore(text, entities) {
    let html = escapeHtml(text);
    for (const e of entities) {
        const needle = escapeHtml(e.original_value);
        if (!needle) continue;
        const re = new RegExp(needle.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
        html = html.replace(re, (m) => `<span class="mark-before">${m}</span>`);
    }
    return html;
}

function highlightAfter(text) {
    return escapeHtml(text).replace(
        /\[[A-Za-zА-Яа-яЁё0-9]+_\d+\]/g,
        (m) => `<span class="mark-after">${m}</span>`
    );
}

document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;

    const formData = new FormData();
    formData.append('username', username);
    formData.append('password', password);

    try {
        const response = await fetch(`${API_BASE}/api/login`, { method: 'POST', body: formData });
        if (!response.ok) throw new Error('Неверный логин или пароль');
        const data = await response.json();
        authToken = data.token;
        currentUser = data.username;
        localStorage.setItem('incognito_token', authToken);
        localStorage.setItem('incognito_user', currentUser);
        showApp();
    } catch (err) {
        document.getElementById('login-error').textContent = err.message;
    }
});

document.getElementById('upload-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const file = document.getElementById('file').files[0];
    if (!file) return;

    const status = document.getElementById('status');
    const result = document.getElementById('result');
    status.textContent = 'Обработка...';
    status.style.color = 'var(--ink-dim)';
    result.innerHTML = '';
    hideBlocks();

    const formData = new FormData();
    formData.append('file', file);
    formData.append('token', authToken);

    try {
        const response = await fetch(`${API_BASE}/api/anonymize`, { method: 'POST', body: formData });
        if (!response.ok) {
            const err = await response.json().catch(() => ({ detail: 'Ошибка обработки файла' }));
            throw new Error(err.detail || 'Ошибка обработки файла');
        }
        const data = await response.json();

        status.textContent = `✅ Готово! Замен: ${data.replacements}`;
        status.style.color = 'var(--accent)';

        const a = document.createElement('a');
        a.href = `${API_BASE}/api/download/${data.result_id}?token=${encodeURIComponent(authToken)}`;
        a.textContent = '⬇ Скачать обезличенный файл';
        a.className = 'download-link';
        result.appendChild(a);

        renderMapping(data.mapping);
        renderPreview(data.preview_before, data.preview_after, data.mapping);
        loadAudit();
    } catch (err) {
        status.textContent = '❌ Ошибка: ' + err.message;
        status.style.color = '#fb7185';
    }
});

function renderMapping(mapping) {
    const block = document.getElementById('mapping-block');
    const table = document.getElementById('mapping-table');
    if (!mapping || mapping.length === 0) {
        block.style.display = 'none';
        return;
    }
    const rows = mapping.map((e) => `
        <tr>
            <td>${CATEGORY_RU[e.category] || e.category}</td>
            <td>${escapeHtml(e.original_value)}</td>
            <td><span class="ph">${escapeHtml(e.placeholder)}</span></td>
            <td>${e.occurrences}</td>
        </tr>`).join('');
    table.innerHTML = `
        <thead>
            <tr><th>Категория</th><th>Найдено в документе</th><th>Заменено на</th><th>Вхождений</th></tr>
        </thead>
        <tbody>${rows}</tbody>`;
    block.style.display = 'block';
}

function renderPreview(before, after, mapping) {
    const block = document.getElementById('preview-block');
    if (!before && !after) {
        block.style.display = 'none';
        return;
    }
    document.getElementById('preview-before').innerHTML = highlightBefore(before || '', mapping || []);
    document.getElementById('preview-after').innerHTML = highlightAfter(after || '');
    block.style.display = 'block';
}

function hideBlocks() {
    document.getElementById('mapping-block').style.display = 'none';
    document.getElementById('preview-block').style.display = 'none';
}

function showLogin() {
    document.getElementById('login-screen').style.display = 'block';
    document.getElementById('app-screen').style.display = 'none';
    document.getElementById('audit-screen').style.display = 'none';
}

function showApp() {
    document.getElementById('login-screen').style.display = 'none';
    document.getElementById('app-screen').style.display = 'block';
    document.getElementById('audit-screen').style.display = 'block';
    hideBlocks();
    loadAudit();
}

async function loadAudit() {
    try {
        const response = await fetch(`${API_BASE}/api/audit?token=${encodeURIComponent(authToken)}`);
        if (!response.ok) return;
        const entries = await response.json();
        document.getElementById('audit-list').innerHTML = entries.map((entry) => `
            <div class="audit-entry">
                <strong>${escapeHtml(entry.username)}</strong> обработал
                <strong>${escapeHtml(entry.filename)}</strong><br>
                Замен: ${entry.replacements} | ${new Date(entry.timestamp * 1000).toLocaleString('ru-RU')}
            </div>
        `).join('');
    } catch (err) {
        console.error('Ошибка загрузки журнала:', err);
    }
}
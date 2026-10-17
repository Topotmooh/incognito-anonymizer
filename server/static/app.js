const API_BASE = '';

const CATEGORY_RU = {
    INN: 'ИНН', KPP: 'КПП', OGRN: 'ОГРН', BIK: 'БИК', ACCOUNT: 'Банковский счёт',
    PASSPORT: 'Паспорт', IBAN: 'IBAN', SWIFT: 'SWIFT', EMAIL: 'Email',
    PHONE: 'Телефон', URL: 'Ссылка', PERSON: 'ФИО', COMPANY: 'Компания',
    ADDRESS: 'Адрес', AMOUNT: 'Сумма', CONTRACT: 'Номер договора', DATE: 'Дата',
};

let authToken = localStorage.getItem('incognito_token');
let currentUser = localStorage.getItem('incognito_user');
let currentMapping = [];

function render() {
    const app = document.getElementById('app');
    if (!authToken) {
        app.innerHTML = renderLogin();
        attachLoginHandlers();
    } else {
        app.innerHTML = renderOfficeLayout();
        attachOfficeHandlers();
    }
}

function renderLogin() {
    return `
        <div class="min-h-screen flex items-center justify-center bg-gradient-to-br from-blue-50 to-slate-100">
            <div class="w-full max-w-md bg-white rounded-lg shadow-lg border border-slate-300">
                <div class="bg-green-600 text-white px-6 py-4 rounded-t-lg">
                    <h1 class="text-2xl font-bold">Incognito</h1>
                    <p class="text-sm text-green-100">Локальная анонимизация документов</p>
                </div>
                <div class="p-6">
                    <h2 class="text-lg font-semibold mb-4 text-slate-800">Вход в систему</h2>
                    <form id="login-form" class="space-y-4">
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Логин</label>
                            <input type="text" id="username" class="w-full px-3 py-2 border border-slate-300 rounded focus:outline-none focus:border-green-600 focus:ring-1 focus:ring-green-600" required>
                        </div>
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Пароль</label>
                            <input type="password" id="password" class="w-full px-3 py-2 border border-slate-300 rounded focus:outline-none focus:border-green-600 focus:ring-1 focus:ring-green-600" required>
                        </div>
                        <div id="login-error" class="text-red-600 text-sm"></div>
                        <button type="submit" class="w-full py-2 bg-green-600 hover:bg-green-700 text-white font-semibold rounded border border-green-700 transition">Войти</button>
                    </form>
                </div>
            </div>
        </div>
    `;
}

function renderOfficeLayout() {
    return `
        <header class="office-header">
            <div class="office-header-title">
                <div class="office-header-logo">I</div>
                <div class="office-header-text">
                    <h1>Incognito</h1>
                    <p>Анонимизация документов</p>
                </div>
            </div>
            <div class="office-header-user">
                <span>${currentUser}</span>
                <button id="logout-btn" class="office-btn office-btn-secondary">Выйти</button>
            </div>
        </header>

        <div class="office-tabs">
            <button id="tab-document" class="office-tab active">Анонимизация</button>
            <button id="tab-audit" class="office-tab">Журнал аудита</button>
        </div>

        <div class="flex-1 flex overflow-hidden">
            <aside class="office-sidebar">
                <h2 class="office-sidebar-title">Действия</h2>
                
                <div class="office-sidebar-section">
                    <label class="block text-sm font-medium text-slate-700 mb-2">Загрузить файл</label>
                    <div class="file-drop-zone" id="drop-zone">
                        <input type="file" id="file-input" accept=".doc,.docx,.pdf" class="hidden">
                        <div class="file-drop-zone-icon">📄</div>
                        <p class="file-drop-zone-text" id="file-name">Нажмите для выбора</p>
                        <p class="file-drop-zone-hint">.docx, .doc, .pdf (до 20 МБ)</p>
                    </div>
                </div>

                <div class="office-sidebar-section">
                    <button id="process-btn" class="office-btn office-btn-primary office-btn-block">
                        <span>▶</span> Обработать
                    </button>
                </div>

                <div class="office-sidebar-section">
                    <h3 class="office-sidebar-title">Поддержка</h3>
                    <ul class="text-xs text-slate-600 space-y-1">
                        <li>• .docx — полная поддержка</li>
                        <li>• .doc — конвертация</li>
                        <li>• .pdf — текстовый слой</li>
                        <li>• Скан-PDF — требует OCR</li>
                    </ul>
                </div>
            </aside>

            <div class="flex-1 flex flex-col overflow-hidden">
                <div id="content-area" class="flex-1 p-4 overflow-y-auto">
                    <div class="office-panel">
                        <div class="office-panel-header">Документ</div>
                        <div class="office-panel-body">
                            <div id="status-message"></div>
                            <div id="result-area"></div>
                            <div id="mapping-area"></div>
                        </div>
                    </div>
                </div>

                <div id="preview-area" class="preview-container hidden">
                    <div class="preview-panel" id="panel-before" style="flex: 1;">
                        <div class="preview-panel-header">
                            <span class="preview-panel-title">📄 Оригинал</span>
                            <div class="flex items-center gap-2">
                                <span class="preview-panel-badge secret">Секреты красным</span>
                                <button id="fullscreen-before" class="office-btn office-btn-secondary" style="padding: 4px 8px; font-size: 12px;">⛶</button>
                            </div>
                        </div>
                        <pre id="preview-before" class="preview-panel-content"></pre>
                    </div>
                    
                    <div class="resize-divider" id="resize-divider"></div>
                    
                    <div class="preview-panel" id="panel-after" style="flex: 1;">
                        <div class="preview-panel-header">
                            <span class="preview-panel-title">✅ Обезличено</span>
                            <div class="flex items-center gap-2">
                                <span class="preview-panel-badge placeholder">Замены зелёным</span>
                                <button id="fullscreen-after" class="office-btn office-btn-secondary" style="padding: 4px 8px; font-size: 12px;">⛶</button>
                            </div>
                        </div>
                        <pre id="preview-after" class="preview-panel-content"></pre>
                    </div>
                </div>
            </div>
        </div>

        <div id="audit-area" class="hidden flex-1 p-4 overflow-y-auto">
            <div class="office-panel">
                <div class="office-panel-header">Журнал аудита</div>
                <div id="audit-list" class="audit-list"></div>
            </div>
        </div>

        <!-- Fullscreen модальное окно -->
        <div id="fullscreen-modal" class="hidden fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-8">
            <div class="bg-white rounded-lg shadow-2xl w-full h-full flex flex-col">
                <div class="flex items-center justify-between p-4 border-b border-slate-300">
                    <h3 id="fullscreen-title" class="text-lg font-bold"></h3>
                    <button id="close-fullscreen" class="office-btn office-btn-danger"> Закрыть</button>
                </div>
                <pre id="fullscreen-content" class="flex-1 p-6 overflow-auto text-sm whitespace-pre-wrap"></pre>
            </div>
        </div>
    `;
}

function attachLoginHandlers() {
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
            render();
        } catch (err) {
            document.getElementById('login-error').textContent = err.message;
        }
    });
}

function attachOfficeHandlers() {
    document.getElementById('logout-btn').addEventListener('click', () => {
        localStorage.removeItem('incognito_token');
        localStorage.removeItem('incognito_user');
        authToken = null;
        currentUser = null;
        render();
    });

    document.getElementById('tab-document').addEventListener('click', () => {
        document.getElementById('content-area').parentElement.classList.remove('hidden');
        document.getElementById('audit-area').classList.add('hidden');
        document.getElementById('tab-document').classList.add('active');
        document.getElementById('tab-audit').classList.remove('active');
    });

    document.getElementById('tab-audit').addEventListener('click', () => {
        document.getElementById('content-area').parentElement.classList.add('hidden');
        document.getElementById('audit-area').classList.remove('hidden');
        document.getElementById('tab-audit').classList.add('active');
        document.getElementById('tab-document').classList.remove('active');
        loadAudit();
    });

    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    dropZone.addEventListener('click', () => fileInput.click());
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragging');
    });
    dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragging'));
    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragging');
        const file = e.dataTransfer.files[0];
        if (file) {
            fileInput.files = e.dataTransfer.files;
            document.getElementById('file-name').textContent = file.name;
        }
    });

    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            document.getElementById('file-name').textContent = file.name;
        }
    });

    document.getElementById('process-btn').addEventListener('click', async () => {
        const file = fileInput.files[0];
        if (!file) {
            alert('Сначала выберите файл');
            return;
        }

        const statusMsg = document.getElementById('status-message');
        statusMsg.innerHTML = '<div class="message info">⏳ Обработка...</div>';

        const formData = new FormData();
        formData.append('file', file);
        formData.append('token', authToken);

        try {
            const response = await fetch(`${API_BASE}/api/anonymize`, { method: 'POST', body: formData });
            if (response.status === 401) {
                localStorage.removeItem('incognito_token');
                authToken = null;
                render();
                return;
            }
            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Ошибка обработки');
            }
            const data = await response.json();
            currentMapping = data.mapping || [];

            if (data.scan_detected) {
                statusMsg.innerHTML = `
                    <div class="scan-dialog">
                        <h3>⚠️ Обнаружен скан-PDF</h3>
                        <p>Этот PDF не содержит текстового слоя. Требуется OCR-модуль.</p>
                        <h4>Варианты действий:</h4>
                        <ul>
                            <li><strong>Конвертируйте через ABBYY FineReader</strong></li>
                            <li><strong>Используйте внутренний OCR-сервис фирмы</strong></li>
                            <li><strong>Загрузите электронную версию (.docx)</strong></li>
                        </ul>
                        <p class="note">OCR-модуль находится в разработке.</p>
                    </div>
                `;
                return;
            }

            statusMsg.innerHTML = `<div class="message success">✅ Готово! Замен: ${data.replacements}</div>`;

            const resultArea = document.getElementById('result-area');
            resultArea.innerHTML = `
                <a href="${API_BASE}/api/download/${data.result_id}?token=${encodeURIComponent(authToken)}" class="office-btn office-btn-primary office-btn-lg">
                     Скачать обезличенный файл
                </a>
            `;

            if (data.mapping.length > 0) {
                renderMappingTable(data.mapping);
            }

            document.getElementById('preview-area').classList.remove('hidden');
            document.getElementById('preview-before').innerHTML = highlightSecrets(data.preview_before, data.mapping);
            document.getElementById('preview-after').innerHTML = highlightPlaceholders(data.preview_after);

            attachPreviewHandlers();

        } catch (err) {
            statusMsg.innerHTML = `<div class="message error">❌ Ошибка: ${err.message}</div>`;
        }
    });

    attachResizeHandlers();
}

function renderMappingTable(mapping) {
    const mappingArea = document.getElementById('mapping-area');
    const rows = mapping.map((e, i) => `
        <tr class="mapping-row" data-index="${i}" style="cursor: pointer;">
            <td class="py-2 px-3 text-sm">${CATEGORY_RU[e.category] || e.category}</td>
            <td class="py-2 px-3 text-sm font-mono">${e.original_value}</td>
            <td class="py-2 px-3"><span class="ph-badge">${e.placeholder}</span></td>
            <td class="py-2 px-3 text-sm">${e.occurrences}</td>
        </tr>
    `).join('');
    
    mappingArea.innerHTML = `
        <div class="mt-4">
            <h3 class="font-bold text-slate-700 mb-3">Найдено сущностей: ${mapping.length}</h3>
            <table class="office-table">
                <thead>
                    <tr>
                        <th class="text-left py-2 px-3 text-sm font-semibold text-slate-700">Категория</th>
                        <th class="text-left py-2 px-3 text-sm font-semibold text-slate-700">Оригинал</th>
                        <th class="text-left py-2 px-3 text-sm font-semibold text-slate-700">Плейсхолдер</th>
                        <th class="text-left py-2 px-3 text-sm font-semibold text-slate-700">Вхождений</th>
                    </tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
    `;

    // Клик на запись → подсветка в тексте
    mappingArea.querySelectorAll('.mapping-row').forEach(row => {
        row.addEventListener('click', () => {
            const index = parseInt(row.dataset.index);
            const entity = mapping[index];
            highlightInText(entity.original_value, entity.placeholder);
        });
    });
}

function highlightInText(originalValue, placeholder) {
    // Подсвечиваем в обоих панелях
    const beforePanel = document.getElementById('preview-before');
    const afterPanel = document.getElementById('preview-after');
    
    // Ищем и подсвечиваем оригинал
    const beforeHtml = beforePanel.innerHTML;
    const escaped = originalValue.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(escaped, 'gi');
    beforePanel.innerHTML = beforeHtml.replace(regex, (m) => `<mark class="bg-yellow-300 px-1 rounded">${m}</mark>`);
    
    // Ищем и подсвечиваем плейсхолдер
    const afterHtml = afterPanel.innerHTML;
    const placeholderRegex = new RegExp(placeholder.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
    afterPanel.innerHTML = afterHtml.replace(placeholderRegex, (m) => `<mark class="bg-yellow-300 px-1 rounded">${m}</mark>`);
    
    // Скроллим к первому вхождению
    const mark = beforePanel.querySelector('mark');
    if (mark) {
        mark.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    
    // Убираем подсветку через 3 секунды
    setTimeout(() => {
        beforePanel.innerHTML = highlightSecrets(beforePanel.textContent, currentMapping);
        afterPanel.innerHTML = highlightPlaceholders(afterPanel.textContent);
    }, 3000);
}

function attachPreviewHandlers() {
    // Fullscreen кнопки
    document.getElementById('fullscreen-before').addEventListener('click', () => {
        openFullscreen('Оригинал (секреты подсвечены)', document.getElementById('preview-before').innerHTML);
    });
    
    document.getElementById('fullscreen-after').addEventListener('click', () => {
        openFullscreen('Обезличено (замены подсвечены)', document.getElementById('preview-after').innerHTML);
    });
    
    document.getElementById('close-fullscreen').addEventListener('click', closeFullscreen);
}

function openFullscreen(title, content) {
    document.getElementById('fullscreen-title').textContent = title;
    document.getElementById('fullscreen-content').innerHTML = content;
    document.getElementById('fullscreen-modal').classList.remove('hidden');
}

function closeFullscreen() {
    document.getElementById('fullscreen-modal').classList.add('hidden');
}

function attachResizeHandlers() {
    const divider = document.getElementById('resize-divider');
    const panelBefore = document.getElementById('panel-before');
    const panelAfter = document.getElementById('panel-after');
    const container = document.getElementById('preview-area');
    
    let isResizing = false;
    
    divider.addEventListener('mousedown', (e) => {
        isResizing = true;
        document.body.style.cursor = 'col-resize';
        e.preventDefault();
    });
    
    document.addEventListener('mousemove', (e) => {
        if (!isResizing) return;
        
        const containerRect = container.getBoundingClientRect();
        const x = e.clientX - containerRect.left;
        const totalWidth = containerRect.width;
        
        const beforeWidth = (x / totalWidth) * 100;
        const afterWidth = 100 - beforeWidth;
        
        if (beforeWidth > 20 && afterWidth > 20) {
            panelBefore.style.flex = `0 0 ${beforeWidth}%`;
            panelAfter.style.flex = `0 0 ${afterWidth}%`;
        }
    });
    
    document.addEventListener('mouseup', () => {
        isResizing = false;
        document.body.style.cursor = 'default';
    });
}

function highlightSecrets(text, mapping) {
    let html = text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    
    // Сортируем по длине (длинные сначала, чтобы не перекрывались)
    const sorted = [...mapping].sort((a, b) => b.original_value.length - a.original_value.length);
    
    for (const e of sorted) {
        const needle = e.original_value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        if (!needle) continue;
        const re = new RegExp(needle, 'gi');
        html = html.replace(re, (m) => `<span class="secret-highlight" data-entity="${e.category}">${m}</span>`);
    }
    
    return html;
}

function highlightPlaceholders(text) {
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/(\[[A-ZА-ЯЁ_]+\d+\])/g, '<span class="placeholder-highlight">$1</span>');
}

async function loadAudit() {
    try {
        const response = await fetch(`${API_BASE}/api/audit?token=${encodeURIComponent(authToken)}`);
        if (!response.ok) return;
        const entries = await response.json();
        const auditList = document.getElementById('audit-list');
        auditList.innerHTML = entries.map(entry => `
            <div class="audit-entry">
                <div class="audit-entry-header">
                    <div>
                        <p class="audit-entry-text">
                            <strong class="username">${entry.username}</strong>
                            <span> обработал </span>
                            <strong class="filename">${entry.filename}</strong>
                        </p>
                        <p class="audit-entry-meta">
                            Замен: ${entry.replacements} | ${new Date(entry.timestamp * 1000).toLocaleString('ru-RU')}
                        </p>
                    </div>
                    ${entry.status === 'failure' 
                        ? '<span class="status-badge failure">[' + entry.error_code + ']</span>' 
                        : '<span class="status-badge success">УСПЕХ</span>'}
                </div>
            </div>
        `).join('');
    } catch (err) {
        console.error('Ошибка загрузки журнала:', err);
    }
}

render();
const API_BASE = '';

const CATEGORY_RU = {
    INN: 'ИНН', KPP: 'КПП', OGRN: 'ОГРН', BIK: 'БИК', ACCOUNT: 'Банковский счёт',
    PASSPORT: 'Паспорт', IBAN: 'IBAN', SWIFT: 'SWIFT', EMAIL: 'Email',
    PHONE: 'Телефон', URL: 'Ссылка', PERSON: 'ФИО', COMPANY: 'Компания',
    ADDRESS: 'Адрес', AMOUNT: 'Сумма', CONTRACT: 'Номер договора', DATE: 'Дата',
};

const CATEGORY_COLORS = {
    INN: '#dc2626', OGRN: '#dc2626', BIK: '#dc2626', ACCOUNT: '#dc2626', PASSPORT: '#dc2626',
    KPP: '#ea580c', PERSON: '#2563eb', COMPANY: '#16a34a', EMAIL: '#9333ea',
    PHONE: '#ea580c', URL: '#64748b', ADDRESS: '#0891b2', AMOUNT: '#ca8a04',
    CONTRACT: '#7c3aed', SWIFT: '#059669', IBAN: '#059669', TAXID: '#059669', SSN: '#059669',
    DEFAULT: '#64748b',
};

function getColor(category) {
    return CATEGORY_COLORS[category] || CATEGORY_COLORS.DEFAULT;
}

let authToken = localStorage.getItem('incognito_token');
let currentUser = localStorage.getItem('incognito_user');
let currentMapping = [];
let currentResultId = null;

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
        <div style="min-height: 100vh; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, #eff6ff 0%, #f1f5f9 100%);">
            <div style="width: 100%; max-width: 400px; background: white; border-radius: 10px; box-shadow: 0 10px 40px rgba(0,0,0,0.1); border: 1px solid #e2e8f0;">
                <div style="background: #16a34a; color: white; padding: 16px 24px; border-radius: 10px 10px 0 0;">
                    <h1 style="margin: 0; font-size: 20px; font-weight: 700;">Incognito</h1>
                    <p style="margin: 4px 0 0 0; font-size: 12px; opacity: 0.9;">Локальная анонимизация документов</p>
                </div>
                <div style="padding: 24px;">
                    <h2 style="margin: 0 0 16px 0; font-size: 16px; font-weight: 600; color: #1e293b;">Вход в систему</h2>
                    <form id="login-form">
                        <div style="margin-bottom: 12px;">
                            <label style="display: block; font-size: 13px; font-weight: 500; color: #475569; margin-bottom: 4px;">Логин</label>
                            <input type="text" id="username" required style="width: 100%; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; box-sizing: border-box;">
                        </div>
                        <div style="margin-bottom: 16px;">
                            <label style="display: block; font-size: 13px; font-weight: 500; color: #475569; margin-bottom: 4px;">Пароль</label>
                            <input type="password" id="password" required style="width: 100%; padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; box-sizing: border-box;">
                        </div>
                        <div id="login-error" style="color: #dc2626; font-size: 13px; margin-bottom: 12px;"></div>
                        <button type="submit" style="width: 100%; padding: 10px; background: #16a34a; color: white; border: none; border-radius: 6px; font-size: 14px; font-weight: 600; cursor: pointer;">Войти</button>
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
                <button id="theme-toggle" class="theme-toggle" title="Переключить тему">🌙</button>
                <span>${currentUser}</span>
                <button id="logout-btn" class="office-btn office-btn-secondary" style="padding: 5px 12px; font-size: 12px;">Выйти</button>
            </div>
        </header>

        <div class="office-tabs">
            <button id="tab-document" class="office-tab active">Анонимизация</button>
            <button id="tab-audit" class="office-tab">Журнал аудита</button>
        </div>

        <div id="main-content" style="display: flex; flex: 1; overflow: hidden; min-height: 0;">
            <aside class="office-sidebar">
                <h2 class="office-sidebar-title">Действия</h2>
                
                <div class="office-sidebar-section">
                    <div class="file-drop-zone" id="drop-zone">
                        <input type="file" id="file-input" accept=".doc,.docx,.pdf" style="display: none;">
                        <div class="file-drop-zone-icon"></div>
                        <p class="file-drop-zone-text" id="file-name">Нажмите для выбора</p>
                        <p class="file-drop-zone-hint">.docx, .doc, .pdf (до 20 МБ)</p>
                    </div>
                </div>

                <div class="office-sidebar-section">
                    <button id="process-btn" class="office-btn office-btn-primary office-btn-block">
                        ▶ Обработать
                    </button>
                </div>

                <div class="office-sidebar-section" id="manual-edits-section" style="display: none;">
                    <h3 class="office-sidebar-title">Ручные правки</h3>
                    <div>
                        <label style="display: block; font-size: 11px; font-weight: 500; color: #475569; margin-bottom: 3px;">Добавить сущность:</label>
                        <input type="text" id="manual-value-input" placeholder="Введите текст..." style="width: 100%; padding: 5px 7px; border: 1px solid #d1d5db; border-radius: 4px; font-size: 11px; margin-bottom: 4px; box-sizing: border-box;">
                        <select id="manual-category-select" style="width: 100%; padding: 5px 7px; border: 1px solid #d1d5db; border-radius: 4px; font-size: 11px; margin-bottom: 4px; box-sizing: border-box;">
                            <option value="PERSON">ФИО</option>
                            <option value="COMPANY">Компания</option>
                            <option value="INN">ИНН</option>
                            <option value="KPP">КПП</option>
                            <option value="OGRN">ОГРН</option>
                            <option value="BIK">БИК</option>
                            <option value="ACCOUNT">Банковский счёт</option>
                            <option value="PASSPORT">Паспорт</option>
                            <option value="EMAIL">Email</option>
                            <option value="PHONE">Телефон</option>
                            <option value="ADDRESS">Адрес</option>
                        </select>
                        <button id="manual-add-btn" class="office-btn office-btn-primary" style="width: 100%; padding: 5px 10px; font-size: 11px;">+ Добавить</button>
                    </div>
                    <div style="border-top: 1px solid #e5e7eb; padding-top: 8px; margin-top: 8px;">
                        <p style="font-size: 10px; color: #64748b; margin: 0; line-height: 1.4;">
                            • 🗑️ — удалить сущность<br>
                            • Dropdown — сменить режим<br>
                            • 🌙 — тёмная тема
                        </p>
                    </div>
                </div>

                <div class="office-sidebar-section">
                    <h3 class="office-sidebar-title">Поддержка</h3>
                    <ul style="font-size: 10px; color: #64748b; margin: 0; padding-left: 14px; line-height: 1.6;">
                        <li>.docx — полная поддержка</li>
                        <li>.doc — конвертация</li>
                        <li>.pdf — текстовый слой + OCR</li>
                        <li>Скан-PDF — Tesseract OCR</li>
                    </ul>
                </div>
            </aside>

            <div style="flex: 1; display: flex; flex-direction: column; overflow: hidden; min-height: 0;">
                <div id="content-area" style="flex: 1; padding: 10px; overflow-y: auto; min-height: 0;">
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
                            <span class="preview-panel-title"> Оригинал</span>
                            <div style="display: flex; align-items: center; gap: 6px;">
                                <span class="preview-panel-badge secret">Секреты</span>
                                <button id="fullscreen-before" class="office-btn office-btn-secondary" style="padding: 2px 6px; font-size: 11px;"></button>
                            </div>
                        </div>
                        <pre id="preview-before" class="preview-panel-content" style="user-select: text; cursor: text;"></pre>
                    </div>
                    
                    <div class="resize-divider" id="resize-divider"></div>
                    
                    <div class="preview-panel" id="panel-after" style="flex: 1;">
                        <div class="preview-panel-header">
                            <span class="preview-panel-title">✅ Обезличено</span>
                            <div style="display: flex; align-items: center; gap: 6px;">
                                <span class="preview-panel-badge placeholder">Замены</span>
                                <button id="fullscreen-after" class="office-btn office-btn-secondary" style="padding: 2px 6px; font-size: 11px;">⛶</button>
                            </div>
                        </div>
                        <pre id="preview-after" class="preview-panel-content"></pre>
                    </div>
                </div>
            </div>
        </div>

        <div id="audit-area" class="hidden" style="flex: 1; padding: 16px; overflow-y: auto;">
            <div class="office-panel">
                <div class="office-panel-header">Журнал аудита</div>
                <div class="office-panel-body">
                    <div id="audit-list" class="audit-list"></div>
                </div>
            </div>
        </div>

        <div id="fullscreen-modal" class="hidden" style="position: fixed; inset: 0; background: rgba(0,0,0,0.8); z-index: 50; display: flex; align-items: center; justify-content: center; padding: 32px;">
            <div style="background: white; border-radius: 12px; width: 100%; height: 100%; display: flex; flex-direction: column;">
                <div style="display: flex; align-items: center; justify-content: space-between; padding: 16px; border-bottom: 1px solid #e2e8f0;">
                    <h3 id="fullscreen-title" style="margin: 0; font-size: 16px; font-weight: 700;"></h3>
                    <button id="close-fullscreen" class="office-btn office-btn-danger">Закрыть</button>
                </div>
                <pre id="fullscreen-content" style="flex: 1; padding: 24px; overflow: auto; font-size: 13px; white-space: pre-wrap; margin: 0;"></pre>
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
    const themeToggle = document.getElementById('theme-toggle');
    const savedTheme = localStorage.getItem('incognito_theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    if (themeToggle) {
        themeToggle.textContent = savedTheme === 'dark' ? '☀️' : '🌙';
    }
    
    if (themeToggle) {
        themeToggle.addEventListener('click', () => {
            const current = document.documentElement.getAttribute('data-theme');
            const next = current === 'dark' ? 'light' : 'dark';
            document.documentElement.setAttribute('data-theme', next);
            localStorage.setItem('incognito_theme', next);
            themeToggle.textContent = next === 'dark' ? '☀️' : '🌙';
        });
    }

    document.getElementById('logout-btn').addEventListener('click', () => {
        localStorage.removeItem('incognito_token');
        localStorage.removeItem('incognito_user');
        authToken = null;
        currentUser = null;
        render();
    });

    document.getElementById('tab-document').addEventListener('click', () => {
        document.getElementById('main-content').style.display = 'flex';
        document.getElementById('audit-area').classList.add('hidden');
        document.getElementById('tab-document').classList.add('active');
        document.getElementById('tab-audit').classList.remove('active');
    });

    document.getElementById('tab-audit').addEventListener('click', () => {
        document.getElementById('main-content').style.display = 'none';
        document.getElementById('audit-area').classList.remove('hidden');
        document.getElementById('tab-audit').classList.add('active');
        document.getElementById('tab-document').classList.remove('active');
        loadAudit();
    });

    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    dropZone.addEventListener('click', () => fileInput.click());
    dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragging'); });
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
        if (file) document.getElementById('file-name').textContent = file.name;
    });

    document.getElementById('process-btn').addEventListener('click', async () => {
        const file = fileInput.files[0];
        if (!file) { alert('Сначала выберите файл'); return; }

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
            currentResultId = data.result_id;

            if (data.scan_detected) {
                statusMsg.innerHTML = `
                    <div class="message warning">
                        ⚠️ <strong>PDF без текстового слоя.</strong> Это сканированный документ.
                        Для извлечения текста установите Tesseract OCR или конвертируйте через ABBYY FineReader.
                    </div>
                `;
            } else {
                statusMsg.innerHTML = `<div class="message success">✅ Готово! Замен: ${data.replacements}</div>`;
            }

            const processBtn = document.getElementById('process-btn');
            if (processBtn) {
                processBtn.classList.add('processing');
                setTimeout(() => processBtn.classList.remove('processing'), 3000);
            }

            const manualEditsSection = document.getElementById('manual-edits-section');
            if (manualEditsSection) {
                manualEditsSection.style.display = 'block';
            }

            const resultArea = document.getElementById('result-area');
            resultArea.innerHTML = `
                <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 12px;">
                    <a href="${API_BASE}/api/download/${data.result_id}?token=${encodeURIComponent(authToken)}" class="office-btn office-btn-primary office-btn-lg">
                        ⬇ Скачать файл
                    </a>
                    <a href="${API_BASE}/api/anonymize/${data.result_id}/mapping?token=${encodeURIComponent(authToken)}&format=json" class="office-btn office-btn-secondary" style="padding: 8px 14px; font-size: 12px;">
                         Маппинг (JSON)
                    </a>
                    <a href="${API_BASE}/api/anonymize/${data.result_id}/mapping?token=${encodeURIComponent(authToken)}&format=csv" class="office-btn office-btn-secondary" style="padding: 8px 14px; font-size: 12px;">
                        📊 Маппинг (CSV)
                    </a>
                </div>
            `;

            if (data.mapping && data.mapping.length > 0) {
                renderMappingTable(data.mapping);
            } else if (data.scan_detected) {
                document.getElementById('mapping-area').innerHTML = `
                    <div style="margin-top: 12px; padding: 16px; background: #fef9ec; border: 1px solid #fcd34d; border-radius: 6px;">
                        <p style="margin: 0; font-size: 13px; color: #92400e;">
                            ⚠️ <strong>Маппинг пуст.</strong> Для скан-PDF необходимо сначала извлечь текст через OCR.
                            Установите Tesseract OCR или конвертируйте PDF через ABBYY FineReader в формат .docx.
                        </p>
                    </div>
                `;
            }

            document.getElementById('preview-area').classList.remove('hidden');
            
            const beforePanel = document.getElementById('preview-before');
            const afterPanel = document.getElementById('preview-after');
            
            if (data.scan_detected || !data.preview_before) {
                beforePanel.innerHTML = '<div style="padding: 20px; text-align: center; color: #64748b; font-size: 13px;">📄 <strong>Превью недоступно</strong><br><br>Это сканированный PDF без текстового слоя.<br><br>Для просмотра содержимого:<br>• Скачайте обезличенный файл<br>• Откройте через ABBYY FineReader<br>• Или установите Tesseract OCR</div>';
                afterPanel.innerHTML = '<div style="padding: 20px; text-align: center; color: #64748b; font-size: 13px;">✅ <strong>Файл обработан</strong><br><br>Скачайте файл чтобы увидеть результат.<br>Таблица маппинга выше показывает все замены.</div>';
            } else {
                beforePanel.innerHTML = highlightSecrets(data.preview_before, data.mapping || []);
                afterPanel.innerHTML = highlightPlaceholders(data.preview_after);
            }

            attachPreviewHandlers();

        } catch (err) {
            statusMsg.innerHTML = `<div class="message error">❌ Ошибка: ${err.message}</div>`;
        }
    });

    const manualAddBtn = document.getElementById('manual-add-btn');
    const manualValueInput = document.getElementById('manual-value-input');
    const manualCategorySelect = document.getElementById('manual-category-select');
    
    if (manualAddBtn) {
        manualAddBtn.addEventListener('click', async () => {
            const value = manualValueInput ? manualValueInput.value.trim() : '';
            const category = manualCategorySelect ? manualCategorySelect.value : 'PERSON';
            
            if (!value) { alert('Введите текст сущности'); return; }
            if (!currentResultId) { alert('Сначала обработайте документ'); return; }
            
            try {
                const formData = new FormData();
                formData.append('token', authToken);
                formData.append('category', category);
                formData.append('original_value', value);
                
                const response = await fetch(`${API_BASE}/api/anonymize/${currentResultId}/entity`, {
                    method: 'POST', body: formData
                });
                
                if (!response.ok) {
                    const err = await response.json();
                    throw new Error(err.detail || 'Ошибка добавления');
                }
                
                if (manualValueInput) manualValueInput.value = '';
                
                const fileInput = document.getElementById('file-input');
                if (fileInput && fileInput.files[0]) {
                    document.getElementById('process-btn').click();
                }
            } catch (err) {
                alert('Ошибка: ' + err.message);
            }
        });
    }

    if (manualValueInput) {
        manualValueInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && manualAddBtn) manualAddBtn.click();
        });
    }

    attachResizeHandlers();
}

function renderMappingTable(mapping) {
    const mappingArea = document.getElementById('mapping-area');
    const rows = mapping.map((e, i) => {
        const key = `${e.category}:${e.original_value}`;
        const color = e.color || getColor(e.category);
        return `
        <tr class="mapping-row" data-index="${i}" data-key="${key}">
            <td>
                <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background-color: ${color}; margin-right: 6px; vertical-align: middle;"></span>
                ${CATEGORY_RU[e.category] || e.category}
            </td>
            <td style="font-family: monospace;">${e.original_value}</td>
            <td><span class="ph-badge" style="background-color: ${color}20; color: ${color}; border: 1px solid ${color};">${e.placeholder}</span></td>
            <td>${e.occurrences}</td>
            <td>
                <select class="mode-select" data-key="${key}">
                    <option value="placeholder" ${e.mode === 'placeholder' ? 'selected' : ''}>Плейсхолдер</option>
                    <option value="mask" ${e.mode === 'mask' ? 'selected' : ''}>Маска (***)</option>
                    <option value="delete" ${e.mode === 'delete' ? 'selected' : ''}>Удалить</option>
                </select>
            </td>
            <td>
                <button class="delete-entity-btn" data-key="${key}" title="Удалить">🗑️</button>
            </td>
        </tr>
        `;
    }).join('');
    
    mappingArea.innerHTML = `
        <div style="margin-top: 12px;">
            <h3 style="font-weight: 700; color: #334155; margin: 0 0 10px 0; font-size: 13px;">Найдено сущностей: ${mapping.length}</h3>
            <table class="office-table">
                <thead>
                    <tr>
                        <th>Категория</th>
                        <th>Оригинал</th>
                        <th>Плейсхолдер</th>
                        <th>Вхождений</th>
                        <th>Режим</th>
                        <th>Действия</th>
                    </tr>
                </thead>
                <tbody>${rows}</tbody>
            </table>
        </div>
    `;

    mappingArea.querySelectorAll('.mapping-row').forEach(row => {
        row.addEventListener('click', (e) => {
            if (e.target.tagName === 'BUTTON' || e.target.tagName === 'SELECT' || e.target.tagName === 'OPTION') return;
            const index = parseInt(row.dataset.index);
            const entity = mapping[index];
            highlightInText(entity.original_value, entity.placeholder);
        });
    });

    mappingArea.querySelectorAll('.delete-entity-btn').forEach(btn => {
        btn.addEventListener('click', async (e) => {
            e.stopPropagation();
            const key = btn.dataset.key;
            if (!currentResultId) return;
            if (!confirm('Удалить эту сущность?')) return;
            
            try {
                const response = await fetch(`${API_BASE}/api/anonymize/${currentResultId}/entity/${encodeURIComponent(key)}?token=${encodeURIComponent(authToken)}`, {
                    method: 'DELETE'
                });
                if (!response.ok) {
                    const err = await response.json();
                    throw new Error(err.detail || 'Ошибка удаления');
                }
                const fileInput = document.getElementById('file-input');
                if (fileInput && fileInput.files[0]) {
                    document.getElementById('process-btn').click();
                }
            } catch (err) {
                alert('Ошибка: ' + err.message);
            }
        });
    });

    mappingArea.querySelectorAll('.mode-select').forEach(select => {
        select.addEventListener('change', async (e) => {
            e.stopPropagation();
            const key = select.dataset.key;
            const mode = select.value;
            if (!currentResultId) return;
            
            try {
                const formData = new FormData();
                formData.append('token', authToken);
                formData.append('mode', mode);
                
                const response = await fetch(`${API_BASE}/api/anonymize/${currentResultId}/entity/${encodeURIComponent(key)}`, {
                    method: 'PATCH', body: formData
                });
                if (!response.ok) {
                    const err = await response.json();
                    throw new Error(err.detail || 'Ошибка изменения режима');
                }
                const fileInput = document.getElementById('file-input');
                if (fileInput && fileInput.files[0]) {
                    document.getElementById('process-btn').click();
                }
            } catch (err) {
                alert('Ошибка: ' + err.message);
            }
        });
    });
}

function highlightInText(originalValue, placeholder) {
    const beforePanel = document.getElementById('preview-before');
    const afterPanel = document.getElementById('preview-after');
    
    const beforeHtml = beforePanel.innerHTML;
    const escaped = originalValue.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(escaped, 'gi');
    beforePanel.innerHTML = beforeHtml.replace(regex, (m) => `<mark>${m}</mark>`);
    
    const afterHtml = afterPanel.innerHTML;
    const placeholderRegex = new RegExp(placeholder.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
    afterPanel.innerHTML = afterHtml.replace(placeholderRegex, (m) => `<mark>${m}</mark>`);
    
    const mark = beforePanel.querySelector('mark');
    if (mark) mark.scrollIntoView({ behavior: 'smooth', block: 'center' });
    
    setTimeout(() => {
        beforePanel.innerHTML = highlightSecrets(beforePanel.textContent, currentMapping);
        afterPanel.innerHTML = highlightPlaceholders(afterPanel.textContent);
    }, 3000);
}

function attachPreviewHandlers() {
    document.getElementById('fullscreen-before').addEventListener('click', () => {
        openFullscreen('Оригинал', document.getElementById('preview-before').innerHTML);
    });
    document.getElementById('fullscreen-after').addEventListener('click', () => {
        openFullscreen('Обезличено', document.getElementById('preview-after').innerHTML);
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
    
    if (!divider || !panelBefore || !panelAfter || !container) return;
    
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
    const sorted = [...mapping].sort((a, b) => b.original_value.length - a.original_value.length);
    
    for (const e of sorted) {
        const needle = e.original_value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        if (!needle) continue;
        const re = new RegExp(needle, 'gi');
        const color = e.color || getColor(e.category);
        html = html.replace(re, (m) => `<span class="secret-highlight" style="background-color: ${color}20; color: ${color}; border-color: ${color};">${m}</span>`);
    }
    return html;
}

function highlightPlaceholders(text) {
    return text
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/(\[[A-ZА-ЯЁ_]+\d+\])/g, '<span class="placeholder-highlight" style="background-color: #dcfce7; color: #166534; border-color: #86efac;">$1</span>');
}

async function loadAudit() {
    try {
        const response = await fetch(`${API_BASE}/api/audit?token=${encodeURIComponent(authToken)}`);
        if (!response.ok) return;
        const entries = await response.json();
        const auditList = document.getElementById('audit-list');
        auditList.innerHTML = entries.map(entry => `
            <div class="audit-entry">
                <div style="display: flex; align-items: flex-start; justify-content: space-between; gap: 12px;">
                    <div>
                        <p style="font-size: 13px; color: var(--color-text); margin: 0;">
                            <strong>${entry.username}</strong> обработал <strong style="color: var(--color-primary);">${entry.filename}</strong>
                        </p>
                        <p style="font-size: 11px; color: var(--color-text-muted); margin: 3px 0 0 0;">
                            Замен: ${entry.replacements} | ${new Date(entry.timestamp * 1000).toLocaleString('ru-RU')}
                        </p>
                    </div>
                    ${entry.status === 'failure' 
                        ? '<span style="display: inline-block; padding: 3px 8px; border-radius: 10px; font-size: 10px; font-weight: 700; background: #fee2e2; color: #dc2626;">[' + entry.error_code + ']</span>' 
                        : '<span style="display: inline-block; padding: 3px 8px; border-radius: 10px; font-size: 10px; font-weight: 700; background: #dcfce7; color: #166534;">УСПЕХ</span>'}
                </div>
            </div>
        `).join('');
    } catch (err) {
        console.error('Ошибка загрузки журнала:', err);
    }
}

render();
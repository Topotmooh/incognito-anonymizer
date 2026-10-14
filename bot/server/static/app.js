// Логика фронтенда: логин, загрузка файла, отображение результата

const API_BASE = '';

let authToken = localStorage.getItem('anonlex_token');
let currentUser = localStorage.getItem('anonlex_user');

// Показываем нужный экран
if (authToken && currentUser) {
    showApp();
} else {
    showLogin();
}

// Логин
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('username').value;
    const password = document.getElementById('password').value;

    const formData = new FormData();
    formData.append('username', username);
    formData.append('password', password);

    try {
        const response = await fetch(`${API_BASE}/api/login`, {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            throw new Error('Неверный логин или пароль');
        }

        const data = await response.json();
        authToken = data.token;
        currentUser = data.username;
        localStorage.setItem('anonlex_token', authToken);
        localStorage.setItem('anonlex_user', currentUser);

        showApp();
    } catch (err) {
        document.getElementById('login-error').textContent = err.message;
    }
});

// Загрузка файла
document.getElementById('upload-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fileInput = document.getElementById('file');
    const file = fileInput.files[0];

    if (!file) return;

    const status = document.getElementById('status');
    const result = document.getElementById('result');
    status.textContent = 'Обработка...';
    result.innerHTML = '';

    const formData = new FormData();
    formData.append('file', file);
    formData.append('token', authToken);

    try {
        const response = await fetch(`${API_BASE}/api/anonymize`, {
            method: 'POST',
            body: formData,
        });

        if (!response.ok) {
            throw new Error('Ошибка обработки файла');
        }

        const mapping = response.headers.get('X-Mapping');
        const replacements = response.headers.get('X-Replacements');

        // Скачиваем файл
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `anon_${file.name}`;
        a.textContent = `Скачать обезличенный файл (${replacements} замен)`;
        result.appendChild(a);

        status.textContent = `Готово! Замен: ${replacements}`;

        // Показываем маппинг
        if (mapping) {
            const mappingData = JSON.parse(mapping);
            const mappingDiv = document.createElement('div');
            mappingDiv.style.marginTop = '16px';
            mappingDiv.style.fontSize = '14px';
            mappingDiv.style.color = 'var(--ink-dim)';
            mappingDiv.innerHTML = '<strong>Маппинг:</strong><pre>' + JSON.stringify(mappingData, null, 2) + '</pre>';
            result.appendChild(mappingDiv);
        }
    } catch (err) {
        status.textContent = 'Ошибка: ' + err.message;
    }
});

function showLogin() {
    document.getElementById('login-screen').style.display = 'block';
    document.getElementById('app-screen').style.display = 'none';
    document.getElementById('audit-screen').style.display = 'none';
}

function showApp() {
    document.getElementById('login-screen').style.display = 'none';
    document.getElementById('app-screen').style.display = 'block';
    document.getElementById('audit-screen').style.display = 'block';
    loadAudit();
}

async function loadAudit() {
    try {
        const response = await fetch(`${API_BASE}/api/audit?token=${authToken}`);
        if (!response.ok) return;

        const entries = await response.json();
        const auditList = document.getElementById('audit-list');
        auditList.innerHTML = entries.map(entry => `
            <div class="audit-entry">
                <strong>${entry.username}</strong> обработал <strong>${entry.filename}</strong><br>
                Замен: ${entry.replacements} | ${new Date(entry.timestamp * 1000).toLocaleString()}
            </div>
        `).join('');
    } catch (err) {
        console.error('Ошибка загрузки журнала:', err);
    }
}
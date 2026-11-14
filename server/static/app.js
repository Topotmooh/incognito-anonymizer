/* ЛАСТИК — клиент. Полная сборка спринтов 5b–11.0. Стили инжектятся сами. */
(function () {
'use strict';

const API = '';
let authToken = localStorage.getItem('lastik_token') || '';
let currentUser = localStorage.getItem('lastik_user') || '';
let resultId = null, mapping = [], files = [];
let activeTab = 'anon';
let categories = [];
let enabledCats = new Set();
let presets = [];
let cases = [];
let currentCase = '';
let currentPreset = '';
let dictRules = [];

/* ============================ СТИЛИ ==================================== */
function injectStyles(){
  if(document.getElementById('lastik-style'))return;
  const css = `
  :root{--bg:#f1f5f9;--surface:#fff;--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;
    --primary:#16a34a;--primary-d:#15803d;--accent:#2563eb;--danger:#dc2626;--warn:#d97706;
    --purple:#7c3aed;}
  *{box-sizing:border-box}
  body{margin:0;font-family:'Segoe UI',system-ui,Arial,sans-serif;background:var(--bg);color:var(--ink);font-size:14px}
  .topbar{display:flex;align-items:center;gap:12px;padding:10px 18px;background:var(--surface);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:30}
  .logo{width:34px;height:34px;border-radius:8px;background:var(--primary);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:18px}
  .brand{font-weight:700;font-size:15px;line-height:1.2}
  .brand small{display:block;font-weight:400;color:var(--muted);font-size:11px}
  .spacer{flex:1}
  .tabs{display:flex;gap:6px;padding:10px 18px 0}
  .tab{padding:8px 16px;border:1px solid var(--line);border-bottom:none;border-radius:8px 8px 0 0;background:#e2e8f0;cursor:pointer;font-size:13px;font-weight:600;color:var(--muted)}
  .tab.active{background:var(--surface);color:var(--ink)}
  .layout{display:flex;gap:16px;padding:16px 18px;align-items:stretch;min-height:calc(100vh - 140px)}
  .sidebar{width:300px;flex-shrink:0;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:14px;max-height:calc(100vh - 160px);overflow-y:auto}
  .content{flex:1;background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px;min-height:0;overflow-y:auto;max-height:calc(100vh - 160px)}
  .sec-title{font-size:11px;font-weight:700;letter-spacing:.06em;color:var(--muted);text-transform:uppercase}
  .drop{border:2px dashed var(--line);border-radius:10px;padding:18px;text-align:center;cursor:pointer;color:var(--muted);font-size:12px;transition:.15s}
  .drop:hover,.drop.over{border-color:var(--primary);background:#f0fdf4;color:var(--primary-d)}
  .drop .ico{font-size:26px;display:block;margin-bottom:6px}
  select,input[type=text],input[type=password],input[type=email]{width:100%;padding:8px 10px;border:1px solid var(--line);border-radius:8px;font-size:13px;background:#fff}
  .btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:9px 14px;border:none;border-radius:8px;font-size:13px;font-weight:600;cursor:pointer;text-decoration:none;color:#fff}
  .btn-primary{background:var(--primary)}.btn-primary:hover{background:var(--primary-d)}
  .btn-secondary{background:#475569}.btn-secondary:hover{background:#334155}
  .btn-danger{background:var(--danger)}
  .btn-ghost{background:#e2e8f0;color:var(--ink)}
  .btn-purple{background:var(--purple)}
  .btn:disabled{opacity:.5;cursor:not-allowed}
  .row{display:flex;gap:8px;align-items:center}
  .chk{display:flex;gap:8px;align-items:center;font-size:12px;color:var(--muted)}
  .steps{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}
  .step{padding:6px 14px;border-radius:20px;font-size:12px;font-weight:600;background:#e2e8f0;color:var(--muted)}
  .step.done{background:#dcfce7;color:#166534}.step.now{background:#dbeafe;color:#1d4ed8}
  table{width:100%;border-collapse:collapse;font-size:13px;margin-top:10px}
  th,td{padding:8px 10px;border:1px solid var(--line);text-align:left}
  th{background:#f8fafc;font-weight:700;font-size:12px}
  .badge{padding:2px 8px;border-radius:10px;font-size:11px;font-weight:700}
  .b-ok{background:#dcfce7;color:#166534}.b-fail{background:#fee2e2;color:#dc2626}.b-warn{background:#fef9c3;color:#854d0e}
  .previews{display:flex;gap:14px;margin-top:14px}
  .pv{flex:1;border:1px solid var(--line);border-radius:10px;overflow:hidden}
  .pv h4{margin:0;padding:8px 12px;font-size:12px;background:#f8fafc;border-bottom:1px solid var(--line)}
  .pv pre{margin:0;padding:12px;height:300px;overflow:auto;font-size:12px;white-space:pre-wrap;font-family:Consolas,monospace;line-height:1.5}
  .hl{background:#fef08a;border-radius:3px;padding:0 2px}
  .ph{background:#dcfce7;color:#166534;border-radius:3px;padding:0 2px;font-weight:600}
  .verify{margin-top:14px;padding:12px 14px;border-radius:10px;font-size:13px;font-weight:600}
  .v-clean{background:#dcfce7;color:#166534}.v-review{background:#fef9c3;color:#854d0e}.v-susp{background:#fee2e2;color:#dc2626}
  .exp{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
  .authwrap{max-width:420px;margin:8vh auto;background:var(--surface);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:0 10px 30px rgba(15,23,42,.08)}
  .authhead{background:var(--primary);color:#fff;padding:22px 24px}
  .authhead h1{margin:0;font-size:26px;letter-spacing:.02em}
  .authhead p{margin:4px 0 0;font-size:12px;opacity:.9}
  .authbody{padding:22px 24px}
  .authbody label{display:block;font-size:12px;color:var(--muted);margin:12px 0 4px}
  .authlinks{margin-top:16px;text-align:center;font-size:12px}
  .authlinks a{color:var(--accent);cursor:pointer;text-decoration:none;margin:0 6px}
  .err{color:var(--danger);font-size:12px;margin-top:10px;min-height:16px}
  .toast{position:fixed;top:16px;right:16px;padding:12px 16px;border-radius:10px;color:#fff;font-size:13px;font-weight:600;z-index:60;box-shadow:0 6px 18px rgba(0,0,0,.15);opacity:0;transition:.25s}
  .toast.show{opacity:1}.t-ok{background:var(--primary)}.t-err{background:var(--danger)}.t-info{background:var(--accent)}
  .dict-item{display:flex;align-items:center;gap:6px;font-size:12px;padding:4px 0;border-bottom:1px solid #f1f5f9}
  .dict-item input[type=checkbox]{margin:0}
  .dict-item .lbl{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .dict-item .x{color:var(--danger);cursor:pointer;font-size:14px}
  .muted{color:var(--muted);font-size:12px}
  .modal{position:fixed;inset:0;background:rgba(15,23,42,.45);display:flex;align-items:center;justify-content:center;z-index:50}
  .modal-box{background:#fff;border-radius:12px;padding:20px;max-width:640px;width:90%;max-height:80vh;overflow:auto}
  .modal-box h3{margin:0 0 12px}
  .cat-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:6px}
  .cat-item{display:flex;align-items:center;gap:8px;padding:6px 8px;border:1px solid var(--line);border-radius:8px;font-size:12px}
  .log{background:#0f172a;color:#e2e8f0;border-radius:10px;padding:12px;font-family:Consolas,monospace;font-size:11px;max-height:200px;overflow:auto;margin-top:10px}
  .log .info{color:#93c5fd}.log .warn{color:#fcd34d}.log .error{color:#fca5a5}.log .ok{color:#86efac}
  .stats{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}
  .stat{flex:1;min-width:120px;border:1px solid var(--line);border-radius:10px;padding:10px;text-align:center}
  .stat b{display:block;font-size:20px;color:var(--primary)}
  .stat span{font-size:11px;color:var(--muted)}
  .filelist{display:flex;flex-direction:column;gap:4px;font-size:12px}
  .filelist .f{display:flex;justify-content:space-between;padding:4px 8px;background:#f8fafc;border-radius:6px}
  .filelist .f .rm{color:var(--danger);cursor:pointer}
  .support{font-size:11px;color:var(--muted);line-height:1.5}
  `;
  const s=document.createElement('style');s.id='lastik-style';s.textContent=css;document.head.appendChild(s);
}

/* ============================ УТИЛИ ==================================== */
function esc(t){return String(t==null?'':t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function toast(m,t='info'){const e=document.createElement('div');e.className='toast t-'+t;e.textContent=m;document.body.appendChild(e);requestAnimationFrame(()=>e.classList.add('show'));setTimeout(()=>{e.classList.remove('show');setTimeout(()=>e.remove(),300);},3500);}
async function api(path,opts={}){const r=await fetch(API+path,opts);
  const authCall=/^\/api\/(login|register|reset-password)/.test(path);
  if(!authCall && r.status===401){logout();throw new Error('Сессия истекла');}
  if(!r.ok){const e=await r.json().catch(()=>({detail:r.statusText}));throw new Error(e.detail||('Ошибка '+r.status));}
  return r;}
function hl(text,m){let o=esc(text);(m||[]).slice().sort((a,b)=>b.original_value.length-a.original_value.length).forEach(e=>{const re=new RegExp('(?<!\\w)'+e.original_value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?!\\w)','gi');o=o.replace(re,x=>'<span class="hl">'+x+'</span>');});return o;}
function ph(text,m){let o=esc(text);(m||[]).slice().sort((a,b)=>b.original_value.length-a.original_value.length).forEach(e=>{const re=new RegExp('(?<!\\w)'+e.original_value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?!\\w)','gi');o=o.replace(re,'<span class="ph">'+e.placeholder+'</span>');});return o;}

/* ============================ ВХОД ===================================== */
function renderLogin(){
  document.getElementById('app').innerHTML=`
  <div class="authwrap">
    <div class="authhead"><h1>ЛАСТИК</h1><p>Платформа анонимизации документов и экспертизы</p></div>
    <div class="authbody">
      <h3 style="margin:0 0 6px">Вход в систему</h3>
      <label>Логин</label><input id="lu" type="text" value="admin" autocomplete="username">
      <label>Пароль</label><input id="lp" type="password" autocomplete="current-password">
      <div class="err" id="le"></div>
      <button class="btn btn-primary" id="lg" style="width:100%;margin-top:8px">Войти</button>
      <div class="authlinks"><a id="lr">Регистрация</a>|<a id="lf">Забыли пароль?</a></div>
    </div>
  </div>`;
  document.getElementById('lg').onclick=doLogin;
  document.getElementById('lp').addEventListener('keydown',e=>{if(e.key==='Enter')doLogin();});
  document.getElementById('lr').onclick=()=>formAuth('register');
  document.getElementById('lf').onclick=()=>formAuth('reset');
}
async function doLogin(){const fd=new FormData();fd.append('username',document.getElementById('lu').value.trim());fd.append('password',document.getElementById('lp').value);
  try{const d=await(await api('/api/login',{method:'POST',body:fd})).json();authToken=d.token;currentUser=d.username;
    localStorage.setItem('lastik_token',authToken);localStorage.setItem('lastik_user',currentUser);
    toast('Добро пожаловать, '+d.username,'ok');render();}catch(e){document.getElementById('le').textContent=e.message;}}
function formAuth(mode){
  const isReg=mode==='register';
  document.getElementById('app').innerHTML=`
  <div class="authwrap">
    <div class="authhead"><h1>ЛАСТИК</h1><p>${isReg?'Регистрация нового пользователя':'Восстановление пароля'}</p></div>
    <div class="authbody">
      <label>Логин</label><input id="au" type="text">
      <label>Email</label><input id="ae" type="email">
      <label>Пароль (мин. 8 символов)</label><input id="ap" type="password">
      <div class="err" id="ae2"></div>
      <button class="btn btn-primary" id="ab" style="width:100%;margin-top:8px">${isReg?'Зарегистрироваться':'Сменить пароль'}</button>
      <div class="authlinks"><a id="abk">← Вернуться ко входу</a></div>
    </div>
  </div>`;
  document.getElementById('abk').onclick=renderLogin;
  document.getElementById('ab').onclick=async()=>{const fd=new FormData();
    fd.append('username',document.getElementById('au').value.trim());
    fd.append('email',document.getElementById('ae').value.trim());
    if(isReg)fd.append('password',document.getElementById('ap').value);
    else fd.append('new_password',document.getElementById('ap').value);
    try{const d=await(await api(isReg?'/api/register':'/api/reset-password',{method:'POST',body:fd})).json();
      toast(d.message,'ok');renderLogin();}catch(e){document.getElementById('ae2').textContent=e.message;}};
}
function logout(){authToken='';currentUser='';localStorage.removeItem('lastik_token');localStorage.removeItem('lastik_user');render();}

/* ============================ РОУТЕР =================================== */
function render(){injectStyles();
  if(!authToken){renderLogin();return;}
  const app=document.getElementById('app');
  app.innerHTML=`
  <div class="topbar">
    <div class="logo">Л</div>
    <div class="brand">ЛАСТИК<small>Платформа анонимизации документов и экспертизы</small></div>
    <div class="spacer"></div>
    <button class="btn btn-ghost" id="thm">☀️</button>
    <span class="muted">${esc(currentUser)}</span>
    <button class="btn btn-secondary" id="lgo">Выйти</button>
  </div>
  <div class="tabs">
    <div class="tab ${activeTab==='anon'?'active':''}" data-t="anon">Анонимизация</div>
    <div class="tab ${activeTab==='metrics'?'active':''}" data-t="metrics">Качество и метрики</div>
    <div class="tab ${activeTab==='audit'?'active':''}" data-t="audit">Журнал аудита</div>
  </div>
  <div id="view"></div>`;
  document.getElementById('lgo').onclick=logout;
  document.getElementById('thm').onclick=()=>{document.body.style.filter=document.body.style.filter?'':'invert(.92) hue-rotate(180deg)';};
  app.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{activeTab=t.dataset.t;render();});
  if(activeTab==='anon')renderAnon();
  else if(activeTab==='metrics')renderMetrics();
  else renderAudit();
}

/* ============================ АНОНИМИЗАЦИЯ ============================= */
async function renderAnon(){
  const v=document.getElementById('view');
  v.innerHTML=`
  <div class="layout">
    <aside class="sidebar">
      <div class="sec-title">Действия</div>
      <div class="drop" id="drop"><span class="ico">📄</span>Нажмите для выбора<br>
        <span class="muted">.docx, .doc, .pdf, .xlsx (до 20 МБ, можно несколько)</span>
        <input type="file" id="file" accept=".docx,.doc,.pdf,.xlsx" multiple hidden></div>
      <div id="flist" class="filelist"></div>

      <div class="sec-title">Пресет (отрасль)</div>
      <select id="preset"><option value="">— По умолчанию —</option></select>

      <div class="sec-title">Категории (по умолчанию: <span id="catcount">…</span> из 37)</div>
      <button class="btn btn-ghost" id="catbtn">⚙ Настроить категории</button>
      <div class="muted">37 категорий ПДн: включайте и выключайте нужные. Выбор сохраняется.</div>

      <div class="sec-title">Дела (сквозной маппинг)</div>
      <select id="case"><option value="">— Вне дела —</option></select>
      <div class="row"><input id="case-new" type="text" placeholder="Новое дело...">
        <button class="btn btn-secondary" id="case-add" style="padding:8px 12px">+</button></div>
      <div class="muted">В деле один человек = один плейсхолдер во всех документах.</div>

      <label class="chk"><input type="checkbox" id="scrub" checked>Очистить метаданные</label>
      <button class="btn btn-primary" id="run">▶ Обработать</button>

      <div class="sec-title">Словарь организации</div>
      <div id="dict"><span class="muted">Загрузка...</span></div>
      <input id="rule-name" type="text" placeholder="Название правила...">
      <select id="rule-cat"></select>
      <input id="rule-regex" type="text" placeholder="Regex, напр: №\\d?/\\w+/2023">
      <button class="btn btn-primary" id="rule-add">+ Добавить правило</button>

      <div class="sec-title">Поддержка</div>
      <div class="support">.docx — полная поддержка + чёрные плашки (redaction)<br>
        .doc — конвертация<br>.pdf — текстовый слой + OCR + визуальные плашки<br>
        .xlsx — листы и общие строки</div>
    </aside>
    <section class="content" id="doc">
      <h3 style="margin:0 0 14px">Документ</h3>
      <div class="steps"><span class="step now" id="s1">1. Файл 📥</span>
        <span class="step" id="s2">2. Обработка</span><span class="step" id="s3">3. Верификация</span>
        <span class="step" id="s4">4. Экспорт</span></div>
      <div id="result" class="muted">Выберите файл слева и нажмите «Обработать».</div>
    </section>
  </div>`;

  const drop=document.getElementById('drop'),file=document.getElementById('file');
  drop.onclick=()=>file.click();
  file.onchange=()=>{if(file.files.length){files=Array.from(file.files);renderFileList();step('s1','done');}};
  ['dragover','dragenter'].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add('over');}));
  ['dragleave','drop'].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove('over');}));
  drop.addEventListener('drop',e=>{if(e.dataTransfer.files.length){files=Array.from(e.dataTransfer.files);renderFileList();step('s1','done');}});
  document.getElementById('run').onclick=runAnon;
  document.getElementById('catbtn').onclick=openCategoriesModal;
  document.getElementById('case-add').onclick=async()=>{const n=document.getElementById('case-new').value.trim();if(!n)return;
    try{await api('/api/cases',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:n,token:authToken})});
      document.getElementById('case-new').value='';await loadCases();toast('Дело создано','ok');}catch(e){toast(e.message,'err');}};
  document.getElementById('rule-add').onclick=addRule;
  document.getElementById('rule-cat').innerHTML=categories.map(c=>`<option value="${c.code}">${esc(c.label_ru)}</option>`).join('')||'<option value="COMPANY">Организация</option>';

  await Promise.all([loadCategories(),loadPresets(),loadCases(),loadDict()]);
}
function renderFileList(){const b=document.getElementById('flist');if(!b)return;
  b.innerHTML=files.map((f,i)=>`<div class="f"><span>${esc(f.name)} <span class="muted">(${(f.size/1024).toFixed(0)} КБ)</span></span><span class="rm" data-i="${i}">✕</span></div>`).join('');
  b.querySelectorAll('.rm').forEach(x=>x.onclick=()=>{files.splice(+x.dataset.i,1);renderFileList();});}
function step(id,cls){const e=document.getElementById(id);if(e)e.className='step '+cls;}

async function loadCategories(){
  try{const d=await(await api(`/api/categories?token=${encodeURIComponent(authToken)}`)).json();
    categories=d.categories||d||[];
    if(enabledCats.size===0)categories.forEach(c=>{if(c.default_on)enabledCats.add(c.code);});
    document.getElementById('catcount').textContent=enabledCats.size;}catch(e){categories=[];}
}
async function loadPresets(){
  try{const d=await(await api(`/api/presets?token=${encodeURIComponent(authToken)}`)).json();
    presets=d.presets||d||[];
    const s=document.getElementById('preset');
    s.innerHTML='<option value="">— По умолчанию —</option>'+presets.map(p=>`<option value="${p.code}">${esc(p.name)}</option>`).join('');
    s.onchange=()=>currentPreset=s.value;}catch(e){presets=[];}
}
async function loadCases(){
  try{const d=await(await api(`/api/cases?token=${encodeURIComponent(authToken)}`)).json();
    cases=d.cases||d||[];const s=document.getElementById('case');
    s.innerHTML='<option value="">— Вне дела —</option>'+cases.map(c=>`<option value="${c.id}">${esc(c.name)}</option>`).join('');
    s.onchange=()=>currentCase=s.value;}catch(e){cases=[];}
}
async function loadDict(){
  try{const d=await(await api(`/api/org-dict?token=${encodeURIComponent(authToken)}`)).json();
    dictRules=d.rules||d||[];const box=document.getElementById('dict');
    box.innerHTML=dictRules.map(r=>`<div class="dict-item">
      <input type="checkbox" data-id="${r.id}" ${r.enabled?'checked':''}>
      <span class="lbl">${esc(r.name)}</span>
      <span class="x" data-id="${r.id}">🗑</span></div>`).join('')||'<span class="muted">Правила не заданы</span>';
    box.querySelectorAll('input[type=checkbox]').forEach(c=>c.onchange=async()=>{
      try{await api(`/api/org-dict/${c.dataset.id}?token=${encodeURIComponent(authToken)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:c.checked})});}catch(e){toast(e.message,'err');}});
    box.querySelectorAll('.x').forEach(x=>x.onclick=async()=>{
      try{await api(`/api/org-dict/${x.dataset.id}?token=${encodeURIComponent(authToken)}`,{method:'DELETE'});await loadDict();}catch(e){toast(e.message,'err');}});
  }catch(e){document.getElementById('dict').innerHTML='<span class="muted">Словарь недоступен</span>';}
}
async function addRule(){
  const name=document.getElementById('rule-name').value.trim();
  const cat=document.getElementById('rule-cat').value;
  const regex=document.getElementById('rule-regex').value.trim();
  if(!name||!regex){toast('Заполните название и regex','err');return;}
  try{await api('/api/org-dict',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name,category:cat,regex,token:authToken})});
    document.getElementById('rule-name').value='';document.getElementById('rule-regex').value='';
    await loadDict();toast('Правило добавлено','ok');}catch(e){toast(e.message,'err');}
}

function openCategoriesModal(){
  const m=document.createElement('div');m.className='modal';
  m.innerHTML=`<div class="modal-box"><h3>Категории ПДн (${enabledCats.size}/37)</h3>
    <div class="cat-grid">${categories.map(c=>`<label class="cat-item">
      <input type="checkbox" data-code="${c.code}" ${enabledCats.has(c.code)?'checked':''}>
      <span>${esc(c.label_ru)} <span class="muted">${c.code}</span></span></label>`).join('')}</div>
    <div class="row" style="margin-top:14px">
      <button class="btn btn-ghost" id="cat-all">Все</button>
      <button class="btn btn-ghost" id="cat-def">По умолчанию</button>
      <button class="btn btn-ghost" id="cat-none">Ничего</button>
      <div class="spacer"></div>
      <button class="btn btn-primary" id="cat-ok">Применить</button></div></div>`;
  document.body.appendChild(m);
  const close=()=>m.remove();
  m.onclick=e=>{if(e.target===m)close();};
  m.querySelector('#cat-all').onclick=()=>m.querySelectorAll('input').forEach(i=>i.checked=true);
  m.querySelector('#cat-none').onclick=()=>m.querySelectorAll('input').forEach(i=>i.checked=false);
  m.querySelector('#cat-def').onclick=()=>m.querySelectorAll('input').forEach(i=>{const c=categories.find(x=>x.code===i.dataset.code);i.checked=!!(c&&c.default_on);});
  m.querySelector('#cat-ok').onclick=()=>{enabledCats=new Set([...m.querySelectorAll('input:checked')].map(i=>i.dataset.code));
    document.getElementById('catcount').textContent=enabledCats.size;close();};
}

async function runAnon(){
  if(!files.length){toast('Выберите файл','err');return;}
  const btn=document.getElementById('run');btn.disabled=true;btn.textContent='⏳ Обработка...';
  try{
    if(files.length===1)await processOne(files[0]);
    else await processBatch(files);
  }catch(e){toast(e.message,'err');}
  finally{btn.disabled=false;btn.textContent='▶ Обработать';}
}

async function processOne(f){
  step('s2','now');
  const fd=new FormData();fd.append('file',f);fd.append('token',authToken);
  fd.append('clean_metadata',document.getElementById('scrub').checked?'true':'false');
  if(currentPreset)fd.append('preset',currentPreset);
  if(currentCase)fd.append('case_id',currentCase);
  if(enabledCats.size&&enabledCats.size<categories.length)fd.append('categories',[...enabledCats].join(','));
  const d=await(await api('/api/anonymize',{method:'POST',body:fd})).json();
  resultId=d.result_id;mapping=d.mapping||[];
  step('s2','done');step('s3','done');step('s4','now');
  showResult(d);toast('Готово: '+d.replacements+' замен','ok');
}

async function processBatch(fs){
  step('s2','now');
  const fd=new FormData();fs.forEach(f=>fd.append('files',f));
  fd.append('token',authToken);
  fd.append('clean_metadata',document.getElementById('scrub').checked?'true':'false');
  if(currentPreset)fd.append('preset',currentPreset);
  if(currentCase)fd.append('case_id',currentCase);
  const r=await api('/api/anonymize/batch',{method:'POST',body:fd});
  step('s2','done');step('s3','done');step('s4','done');
  const blob=await r.blob();const url=URL.createObjectURL(blob);
  const a=document.createElement('a');a.href=url;a.download='lastik_batch.zip';a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
  document.getElementById('result').innerHTML=`<div class="verify v-clean">✅ Пакетная обработка: ${fs.length} файлов → ZIP скачан</div>`;
  toast('Пакет готов','ok');
}

function showResult(d){
  const r=document.getElementById('result');
  const verdict=(d.verdict||'CLEAN').toUpperCase();
  const vcls=verdict==='CLEAN'?'v-clean':verdict==='REVIEW'?'v-review':'v-susp';
  const vtxt=verdict==='CLEAN'?'🛡 ЧИСТО':verdict==='REVIEW'?'⚠ ТРЕБУЕТ ПРОВЕРКИ':'🚨 ПОДОЗРИТЕЛЬНО';
  const rows=mapping.map(e=>`<tr><td>${esc(e.category)}</td><td><code>${esc(e.original_value).slice(0,40)}</code></td>
    <td>${esc(e.placeholder)}</td><td>${e.occurrences}</td>
    <td>${e.manual?'<span class="badge b-warn">вручную</span>':'<span class="muted">авто</span>'}</td></tr>`).join('');
  const log=(d.log||[]).map(l=>`<div class="${l.level}">${esc(l.msg)}</div>`).join('');
  const st=d.stats||{};
  r.innerHTML=`
  <div class="verify ${vcls}">${vtxt} · проверено ${d.rules_checked||0} правил · ${st.elapsed||'?'} с</div>
  ${d.scan_detected?`<div class="verify v-review">⚠️ ${esc(d.message||'Скан без текстового слоя — включите OCR')}</div>`:''}
  <div class="exp">
    <a class="btn btn-primary" href="${API}/api/download/${d.result_id}?token=${encodeURIComponent(authToken)}">⬇ Скачать</a>
    <a class="btn btn-secondary" target="_blank" href="${API}/api/act/${d.result_id}?token=${encodeURIComponent(authToken)}&format=html">📜 Акт (HTML)</a>
    <a class="btn btn-secondary" href="${API}/api/act/${d.result_id}?token=${encodeURIComponent(authToken)}&format=json">📜 Акт (JSON)</a>
    <a class="btn btn-secondary" href="${API}/api/anonymize/${d.result_id}/mapping?token=${encodeURIComponent(authToken)}&format=json">📊 Маппинг (JSON)</a>
    <a class="btn btn-secondary" href="${API}/api/anonymize/${d.result_id}/mapping?token=${encodeURIComponent(authToken)}&format=csv">📊 Маппинг (CSV)</a>
    ${currentUser==='admin'?`<button class="btn btn-danger" id="deanon">🔓 Деанонимизация</button>`:''}
  </div>
  <h4 style="margin:18px 0 4px">Выявленные сущности (${mapping.length})</h4>
  <table><thead><tr><th>Категория</th><th>Оригинал</th><th>Плейсхолдер</th><th>Вхождений</th><th>Режим</th></tr></thead>
  <tbody>${rows||'<tr><td colspan=5 class=muted>Сущностей не найдено</td></tr>'}</tbody></table>
  <div class="previews">
    <div class="pv"><h4>Оригинал (подсветка)</h4><pre>${hl(d.preview_before||'',mapping)}</pre></div>
    <div class="pv"><h4>Обезличено</h4><pre>${ph(d.preview_after||d.preview_before||'',mapping)}</pre></div>
  </div>
  ${log?`<h4 style="margin:18px 0 4px">Журнал операции</h4><div class="log">${log}</div>`:''}
  <div class="stats">
    <div class="stat"><b>${d.replacements||0}</b><span>замен</span></div>
    <div class="stat"><b>${mapping.length}</b><span>сущностей</span></div>
    <div class="stat"><b>${st.categories_touched||0}</b><span>категорий</span></div>
    <div class="stat"><b>${st.elapsed||'—'}</b><span>секунд</span></div>
  </div>`;
  const de=document.getElementById('deanon');
  if(de)de.onclick=async()=>{const reason=prompt('Причина деанонимизации (для аудита):')||'—';
    try{const d2=await(await api(`/api/deanon/${resultId}?token=${encodeURIComponent(authToken)}&reason=${encodeURIComponent(reason)}`)).json();
      alert('Восстановлено:\n'+(d2.mapping||[]).map(e=>`${e.placeholder} → ${e.original_value}`).join('\n'));
    }catch(e){toast(e.message,'err');}};
}

/* ============================ МЕТРИКИ ================================== */
async function renderMetrics(){
  const v=document.getElementById('view');
  v.innerHTML=`<div class="layout"><section class="content">
    <h3 style="margin:0 0 12px">Качество и метрики</h3>
    <button class="btn btn-primary" id="runbench">▶ Запустить бенчмарк</button>
    <div id="metrics" class="muted" style="margin-top:14px">Бенчмарк ещё не запускался. Нажмите кнопку.</div>
  </section></div>`;
  document.getElementById('runbench').onclick=async()=>{
    document.getElementById('metrics').innerHTML='<span class="muted">⏳ Считаем...</span>';
    try{const d=await(await api(`/api/metrics/benchmark?token=${encodeURIComponent(authToken)}`)).json();
      const by=d.by_category||{};
      document.getElementById('metrics').innerHTML=`
      <div class="stats">
        <div class="stat"><b>${(d.precision*100).toFixed(1)}%</b><span>precision</span></div>
        <div class="stat"><b>${(d.recall*100).toFixed(1)}%</b><span>recall</span></div>
        <div class="stat"><b>${(d.f1*100).toFixed(1)}%</b><span>F1</span></div>
        <div class="stat"><b>${d.documents||0}</b><span>документов</span></div>
      </div>
      <table><thead><tr><th>Категория</th><th>TP</th><th>FN</th><th>FP</th></tr></thead>
      <tbody>${Object.entries(by).map(([c,m])=>`<tr><td>${esc(c)}</td><td>${m.tp}</td><td>${m.fn}</td><td>${m.fp}</td></tr>`).join('')}</tbody></table>`;
    }catch(e){document.getElementById('metrics').innerHTML=`<div class="verify v-susp">❌ ${esc(e.message)}</div>`;}
  };
}

/* ============================ АУДИТ ==================================== */
async function renderAudit(){
  const v=document.getElementById('view');
  v.innerHTML=`<div class="layout"><section class="content">
    <h3 style="margin:0 0 12px">Журнал аудита</h3><div id="audit" class="muted">Загрузка...</div>
  </section></div>`;
  try{const d=await(await api(`/api/audit?token=${encodeURIComponent(authToken)}`)).json();
    document.getElementById('audit').innerHTML=`<table><thead><tr><th>Время</th><th>Пользователь</th>
      <th>Файл</th><th>Замен</th><th>Статус</th></tr></thead><tbody>`+
      (d.length?d.map(e=>`<tr><td>${new Date(e.timestamp*1000).toLocaleString('ru-RU')}</td><td>${esc(e.username)}</td>
      <td>${esc(e.filename)}</td><td>${e.replacements}</td>
      <td>${e.status==='failure'?`<span class="badge b-fail">${esc(e.error_code||'ERR')}</span>`:`<span class="badge b-ok">УСПЕХ</span>`}</td></tr>`).join('')
      :'<tr><td colspan=5 class=muted>Пусто</td></tr>')+'</tbody></table>';
  }catch(e){document.getElementById('audit').textContent=e.message;}
}

/* ============================ СТАРТ ==================================== */
function boot(){injectStyles();render();}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot);else boot();
})();
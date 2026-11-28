'use strict';
/* Matemática Passo a Passo — interface (JS puro, sem dependências).
   Todo texto vindo do servidor é inserido com createTextNode/textContent (sem innerHTML). */

const app = document.getElementById('app');
const state = { me: null, ai: false, tree: [], flat: {}, task: null, fb: null, done: null };
let ui = {};

/* ---------- utilidades ---------- */
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

function rc(el, ...kids) { el.replaceChildren(...kids.flat(Infinity).filter(k => k != null && k !== false)); }

async function api(path, method = 'GET', body) {
  const opt = { method, headers: {}, credentials: 'same-origin' };
  if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
  let r;
  try { r = await fetch(path, opt); } catch { throw Object.assign(new Error('Sem conexão com o servidor.'), { status: 0, data: {} }); }
  let data = {};
  try { data = await r.json(); } catch { /* sem corpo */ }
  if (!r.ok) {
    if (r.status === 401 && data.auth && state.me) { state.me = null; renderAuth(); }
    throw Object.assign(new Error(data.error || 'Algo deu errado.'), { status: r.status, data });
  }
  return data;
}

function toast(msg) {
  const t = h('div', { class: 'toast', role: 'status' }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), 3800);
}

const norm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

const logoSvg = () => {
  const ns = 'http://www.w3.org/2000/svg';
  const s = document.createElementNS(ns, 'svg'); s.setAttribute('viewBox', '0 0 64 64');
  const p = document.createElementNS(ns, 'path');
  p.setAttribute('d', 'M10 46h14l14-28h16'); p.setAttribute('fill', 'none'); p.setAttribute('stroke', '#e5202e');
  p.setAttribute('stroke-width', '7'); p.setAttribute('stroke-linecap', 'round'); p.setAttribute('stroke-linejoin', 'round');
  s.append(p); return s;
};
const brand = () => h('div', { class: 'brand' }, h('div', { class: 'mark' }, logoSvg()), h('span', { class: 't' }, 'Passo a Passo'));

/* ---------- autenticação ---------- */
function renderAuth() {
  let mode = 'login';
  const err = h('div', { class: 'err', role: 'alert' });
  const form = h('form', { novalidate: true });
  const tabs = h('div', { class: 'tabs', role: 'tablist' });

  function draw() {
    err.textContent = '';
    rc(tabs, 
      h('button', { type: 'button', class: mode === 'login' ? 'on' : '', onclick: () => { mode = 'login'; draw(); } }, 'Entrar'),
      h('button', { type: 'button', class: mode === 'register' ? 'on' : '', onclick: () => { mode = 'register'; draw(); } }, 'Criar conta'));
    const field = (id, label, type, ph, auto) => h('div', { class: 'field' },
      h('label', { for: id }, label), h('input', { id, name: id, type, placeholder: ph, autocomplete: auto, required: true }));
    rc(form, 
      mode === 'login'
        ? [field('login', 'E-mail ou nome de usuário', 'text', 'voce@exemplo.com', 'username'),
           field('password', 'Senha', 'password', '••••••••', 'current-password')]
        : [field('username', 'Nome de usuário', 'text', 'joao_silva', 'username'),
           field('email', 'E-mail', 'email', 'voce@exemplo.com', 'email'),
           field('password', 'Senha (mínimo 8 caracteres)', 'password', '••••••••', 'new-password')],
      err,
      h('button', { class: 'btn primary', type: 'submit', style: null, id: 'authbtn' }, mode === 'login' ? 'Entrar' : 'Criar minha conta'));
    form.querySelector('input').focus();
  }

  form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const btn = form.querySelector('#authbtn');
    const v = Object.fromEntries(new FormData(form));
    btn.disabled = true; err.textContent = '';
    try {
      const r = await api(mode === 'login' ? '/api/login' : '/api/register', 'POST', v);
      state.me = r.user; await bootShell();
    } catch (e) { err.textContent = e.message; } finally { btn.disabled = false; }
  });

  rc(app, h('div', { class: 'auth' },
    h('section', { class: 'auth-hero' },
      brand(),
      h('h1', {}, 'Não dou só a resposta. ', h('em', {}, 'Ensino o caminho.')),
      h('p', {}, 'Digite a conta ou escolha um tema: você vê cada passo explicado com os seus números, e depois treina com 3 atividades parecidas para fixar de verdade.'),
      h('div', { class: 'eq-demo', 'aria-hidden': 'true' },
        h('div', {}, '3x² − 27 = 0'), h('div', {}, '3x² = ', h('b', {}, '27')), h('div', {}, 'x² = 27 ÷ 3 = ', h('b', {}, '9')),
        h('div', {}, 'x = ± √9  →  ', h('b', {}, 'x = 3  ou  x = −3')))),
    h('section', { class: 'auth-card' }, tabs, form)));
  draw();
}

/* ---------- casca do app ---------- */
async function bootShell() {
  const me = await api('/api/me');
  state.me = me.user; state.ai = me.ai_enabled;
  await Promise.all([loadTree(), loadTask()]);
  buildShell();
  if (!location.hash) location.hash = '#/';
  route();
}

async function loadTree() {
  const r = await api('/api/topics');
  state.tree = r.tree; state.flat = {};
  (function walk(ns) { for (const n of ns) n.children ? walk(n.children) : (state.flat[n.id] = n); })(r.tree);
}
async function loadTask() { state.task = (await api('/api/task')).task; }

function buildShell() {
  ui.search = h('input', { type: 'search', id: 'q', placeholder: 'Pesquise um tema ou digite a conta (ex.: 3x² − 27 = 0)', autocomplete: 'off', 'aria-label': 'Pesquisar tema ou digitar uma conta' });
  ui.suggest = h('div', { class: 'suggest hidden', role: 'listbox' });
  ui.side = h('aside', { class: 'side', 'aria-label': 'Temas' });
  ui.main = h('main', { class: 'main', id: 'main' });
  setupSearch();
  const searchIcon = (() => {
    const ns = 'http://www.w3.org/2000/svg'; const s = document.createElementNS(ns, 'svg');
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('fill', 'none'); s.setAttribute('stroke', 'currentColor'); s.setAttribute('stroke-width', '2');
    const c = document.createElementNS(ns, 'circle'); c.setAttribute('cx', '11'); c.setAttribute('cy', '11'); c.setAttribute('r', '7');
    const l = document.createElementNS(ns, 'path'); l.setAttribute('d', 'm20 20-3.5-3.5'); l.setAttribute('stroke-linecap', 'round');
    s.append(c, l); return s;
  })();
  rc(app, 
    h('header', { class: 'top' },
      h('button', { class: 'btn small ghost menu-btn', 'aria-label': 'Abrir lista de temas', onclick: () => ui.side.classList.toggle('open') }, '☰ Temas'),
      h('a', { href: '#/', style: null, class: 'brand-link', 'aria-label': 'Início' }, brand()),
      h('div', { class: 'search' }, searchIcon, ui.search, ui.suggest),
      h('div', { class: 'user' },
        h('div', { class: 'avatar', 'aria-hidden': 'true' }, state.me.username[0]),
        h('span', { class: 'name' }, state.me.username),
        h('button', { class: 'btn small ghost', onclick: logout }, 'Sair'))),
    h('div', { class: 'shell' }, ui.side, ui.main));
  document.querySelector('.brand-link').style.textDecoration = 'none';
  document.querySelector('.brand-link').style.color = 'inherit';
}

async function logout() {
  try { await api('/api/logout', 'POST', {}); } catch { /* ignora */ }
  state.me = null; state.task = null; location.hash = ''; renderAuth();
}

function renderSide(activeId) {
  const locked = !!state.task;
  ui.side.classList.toggle('locked', locked);
  const node = n => {
    if (n.children) {
      return h('details', { class: 'group', open: true }, h('summary', {}, n.name), h('div', { class: 'kids' }, n.children.map(node)));
    }
    return h('a', { class: 'leaf' + (n.id === activeId ? ' on' : ''), href: '#/topic/' + n.id },
      h('span', {}, n.name), n.done ? h('span', { class: 'tick', title: 'Você já dominou este tema' }, '✓') : null);
  };
  rc(ui.side, 
    locked ? h('div', { class: 'lockbox' }, h('b', {}, 'Temas bloqueados. '),
      `Termine as atividades de “${state.task.topic.name}” (${state.task.correct}/${state.task.total}) para liberar os outros.`,
      h('br'), h('a', { href: '#/atividades' }, 'Ir para as atividades →')) : null,
    h('h4', {}, 'Matérias e temas'),
    state.tree.map(node));
}

/* ---------- roteamento ---------- */
async function route() {
  if (!state.me) return;
  const hash = location.hash || '#/';
  ui.side.classList.remove('open');
  try { await loadTask(); } catch { /* sessão pode ter expirado */ if (!state.me) return; }
  const inTask = hash.startsWith('#/resolucao') || hash.startsWith('#/atividades');
  if (state.task && !inTask) { toast('Termine as 3 atividades para liberar outros temas.'); location.hash = '#/atividades'; return; }
  if (!state.task && inTask && !state.done) { location.hash = '#/'; return; }
  const m = hash.match(/^#\/topic\/([a-z0-9_]+)/);
  renderSide(m ? m[1] : null);
  window.scrollTo(0, 0);
  if (m) return renderTopic(m[1]);
  if (hash.startsWith('#/resolucao')) return renderSolution();
  if (hash.startsWith('#/atividades')) return renderActivities();
  return renderHome();
}
window.addEventListener('hashchange', route);

/* ---------- busca ---------- */
function looksLikeProblem(q) {
  if (/[=;%]/.test(q) || /desconto|aumento|acr[eé]scimo|quantos?\s*%/i.test(q)) return true;
  return /^[\d\s()+\-−×*÷:/.,^²³xy]+$/i.test(q) && /\d/.test(q) && /[+\-−×*÷:/]/.test(q) && /\d\s*[+\-−×*÷:/xy]/i.test(q);
}
function matchTopics(q) {
  const words = norm(q).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  const out = [];
  for (const t of Object.values(state.flat)) {
    const name = norm(t.name), hay = norm(`${t.name} ${t.path.join(' ')} ${t.keywords}`);
    let sc = 0;
    for (const w of words) { if (name.includes(w)) sc += 3; else if (hay.includes(w)) sc += 1; else { sc = -1; break; } }
    if (sc > 0) out.push([sc, t]);
  }
  return out.sort((a, b) => b[0] - a[0]).slice(0, 6).map(x => x[1]);
}

function setupSearch() {
  let items = [], idx = -1;
  const close = () => { ui.suggest.classList.add('hidden'); idx = -1; };
  const go = t => { close(); ui.search.value = ''; location.hash = '#/topic/' + t.id; };
  const solveFromSearch = async q => {
    rc(ui.suggest, h('div', { class: 'hint' }, 'Resolvendo…'));
    try { await doSolve(null, { text: q }); ui.search.value = ''; close(); }
    catch (e) { rc(ui.suggest, h('div', { class: 'hint', role: 'alert' }, e.message)); ui.suggest.classList.remove('hidden'); }
  };
  const draw = () => {
    const q = ui.search.value.trim();
    if (!q) return close();
    items = [];
    const kids = [];
    if (looksLikeProblem(q)) {
      items.push({ run: () => solveFromSearch(q) });
      kids.push(h('button', { type: 'button', role: 'option', onclick: () => solveFromSearch(q) }, h('div', {}, 'Resolver passo a passo: ', h('span', { class: 'mono' }, q)), h('div', { class: 'p' }, 'Reconheço o tipo de conta automaticamente')));
    }
    for (const t of matchTopics(q)) {
      items.push({ run: () => go(t) });
      kids.push(h('button', { type: 'button', role: 'option', onclick: () => go(t) }, h('div', {}, t.name), h('div', { class: 'p' }, t.path.join(' › '))));
    }
    if (!kids.length) kids.push(h('div', { class: 'hint' }, 'Nenhum tema encontrado. Para resolver uma conta, digite-a inteira (ex.: 3x² − 27 = 0).'));
    rc(ui.suggest, ...kids);
    ui.suggest.classList.remove('hidden');
    idx = -1;
  };
  const mark = () => [...ui.suggest.querySelectorAll('button')].forEach((b, i) => b.classList.toggle('on', i === idx));
  ui.search.addEventListener('input', draw);
  ui.search.addEventListener('focus', draw);
  ui.search.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowDown') { ev.preventDefault(); idx = Math.min(idx + 1, items.length - 1); mark(); }
    else if (ev.key === 'ArrowUp') { ev.preventDefault(); idx = Math.max(idx - 1, 0); mark(); }
    else if (ev.key === 'Escape') close();
    else if (ev.key === 'Enter') { ev.preventDefault(); if (items.length) items[Math.max(idx, 0)].run(); }
  });
  document.addEventListener('click', ev => { if (!ev.target.closest('.search')) close(); });
}

/* ---------- resolver ---------- */
async function doSolve(hint, inputs) {
  try {
    const r = await api('/api/solve', 'POST', { topic: hint, inputs });
    state.task = r.task; state.fb = null; state.done = null;
    await loadTree();
    if (location.hash === '#/resolucao') route(); else location.hash = '#/resolucao';
  } catch (e) {
    if (e.data && e.data.locked) { location.hash = '#/atividades'; throw new Error('Termine as atividades primeiro para liberar novos temas.'); }
    throw e;
  }
}

function renderSteps(steps) {
  return h('ol', { class: 'steps' }, steps.map((s, i) =>
    h('li', { class: 'stp' },
      h('div', { class: 'num', 'aria-hidden': 'true' }, i + 1),
      h('div', {},
        h('h3', {}, s.title),
        s.text ? h('p', {}, s.text) : null,
        s.math && s.math.length ? h('div', { class: 'math' }, s.math.join('\n')) : null))));
}

function aiBox() {
  if (!state.ai) return null;
  const ta = h('textarea', { placeholder: 'Ex.: Por que dividimos os dois lados por 3?', maxlength: 500, 'aria-label': 'Sua dúvida' });
  const out = h('div', { class: 'ai-out hidden' });
  const btn = h('button', { class: 'btn', type: 'button' }, 'Perguntar ao tutor de IA');
  btn.addEventListener('click', async () => {
    const q = ta.value.trim(); if (!q) return;
    btn.disabled = true; out.classList.remove('hidden'); out.textContent = 'Pensando…';
    try { out.textContent = (await api('/api/ai/ask', 'POST', { question: q })).answer; }
    catch (e) { out.textContent = e.message; } finally { btn.disabled = false; }
  });
  return h('div', { class: 'card ai' }, h('h3', {}, 'Ficou com dúvida em algum passo?'),
    h('p', { class: 'muted' }, 'O tutor explica de outro jeito, mas não entrega a resposta das atividades.'), ta, h('div', { style: null }, btn), out);
}

function renderHome() {
  const done = Object.values(state.flat).filter(t => t.done).length, total = Object.keys(state.flat).length;
  const ta = h('input', { type: 'text', placeholder: 'Ex.: 3x*x − 27 = 0', 'aria-label': 'Digite a conta', autocomplete: 'off', spellcheck: 'false' });
  const err = h('div', { class: 'err', role: 'alert' });
  const btn = h('button', { class: 'btn primary', type: 'submit' }, 'Ensinar passo a passo');
  const form = h('form', { class: 'solve-row', onsubmit: async ev => {
    ev.preventDefault(); err.textContent = ''; btn.disabled = true;
    try { await doSolve(null, { text: ta.value }); } catch (e) { err.textContent = e.message; } finally { btn.disabled = false; }
  } }, ta, btn);
  const chips = ['3x² − 27 = 0', '2x + 3 = x + 7', 'x² − 5x + 6 = 0', 'x + y = 10 ; x − y = 2', '1/2 + 3/4', '20% de 150']
    .map(x => h('button', { type: 'button', class: 'chip', onclick: () => { ta.value = x; ta.focus(); } }, x));
  rc(ui.main, 
    h('section', { class: 'hero-home' },
      h('h1', {}, `Olá, ${state.me.username}.`),
      h('p', { class: 'muted' }, 'Digite uma conta ou equação abaixo. Eu reconheço o tipo, mostro o passo a passo com os seus números e depois você treina com 3 atividades.'),
      form, err, h('div', { class: 'chips' }, chips)),
    h('div', { class: 'card' }, h('h3', {}, 'Como funciona'),
      h('div', { class: 'how' },
        h('div', {}, h('b', {}, '01'), 'Você manda a conta ou escolhe um tema na coluna ao lado.'),
        h('div', {}, h('b', {}, '02'), 'Eu mostro cada passo, explicado, usando os seus valores.'),
        h('div', {}, h('b', {}, '03'), 'Você resolve 3 atividades parecidas. Só depois libero outro tema.'))),
    h('div', { class: 'card accent' }, h('b', {}, `${done} de ${total} temas dominados`),
      h('p', { class: 'muted', style: null }, 'Um tema conta como dominado quando você termina as 3 atividades dele.')));
}

async function renderTopic(id) {
  rc(ui.main, h('p', { class: 'muted' }, 'Carregando…'));
  let t;
  try { t = (await api('/api/topic/' + id)).topic; }
  catch (e) {
    if (e.data && e.data.locked) { location.hash = '#/atividades'; return; }
    rc(ui.main, h('div', { class: 'card' }, e.message)); return;
  }
  const err = h('div', { class: 'err', role: 'alert' });
  const btn = h('button', { class: 'btn primary', type: 'submit' }, 'Ensinar passo a passo');
  let body, collect, fill;
  if (t.form) {
    const inputs = t.form.map(f => f.type === 'select'
      ? h('div', { class: 'field' }, h('label', { for: 'f_' + f.name }, f.label), h('select', { id: 'f_' + f.name, name: f.name }, f.options.map(o => h('option', { value: o[0] }, o[1]))))
      : h('div', { class: 'field' }, h('label', { for: 'f_' + f.name }, f.label), h('input', { type: 'text', id: 'f_' + f.name, name: f.name, placeholder: f.placeholder || '', autocomplete: 'off' })));
    body = h('div', { class: 'form-grid' }, inputs);
    collect = () => Object.fromEntries(t.form.map(f => [f.name, document.getElementById('f_' + f.name).value]));
    fill = null;
  } else {
    const inp = h('input', { type: 'text', id: 'f_text', placeholder: t.placeholder, autocomplete: 'off', spellcheck: 'false', 'aria-label': 'Digite a conta' });
    body = h('div', { class: 'field' }, h('label', { for: 'f_text' }, 'Digite a sua conta'), inp);
    collect = () => ({ text: inp.value });
    fill = x => { inp.value = x; inp.focus(); };
  }
  const hintFor = t.form ? t.id : null;
  const form = h('form', { onsubmit: async ev => {
    ev.preventDefault(); err.textContent = ''; btn.disabled = true;
    try { await doSolve(hintFor, collect()); } catch (e) { err.textContent = e.message; } finally { btn.disabled = false; }
  } }, body, err, btn);
  rc(ui.main, 
    h('div', { class: 'crumbs' }, t.path.join(' › ')),
    h('h1', {}, t.name),
    h('div', { class: 'card accent' }, h('h3', {}, 'Antes de começar'), h('p', { class: 'muted', style: null }, t.summary),
      fill ? h('div', { class: 'chips' }, t.examples.map(x => h('button', { type: 'button', class: 'chip', onclick: () => fill(x) }, x))) : null),
    h('div', { class: 'card' }, form));
  const first = ui.main.querySelector('input'); if (first) first.focus();
}

function renderSolution() {
  const task = state.task, sol = task.solution;
  rc(ui.main, 
    h('div', { class: 'crumbs' }, 'Reconhecido como: ' + (state.flat[task.topic.id] ? state.flat[task.topic.id].path.join(' › ') : task.topic.name)),
    h('h1', {}, 'Vamos resolver juntos'),
    h('div', { class: 'problem' }, sol.problem),
    renderSteps(sol.steps),
    h('div', { class: 'answer' }, h('span', { class: 'lbl' }, 'Resposta'), h('span', { class: 'val' }, sol.answer)),
    h('div', { class: 'card accent' }, h('div', { class: 'cta' },
      h('div', {}, h('h3', {}, 'Agora é a sua vez'),
        h('p', { class: 'muted', style: null }, 'Resolva 3 atividades parecidas para fixar. Enquanto não terminar, os outros temas ficam bloqueados.')),
      h('a', { class: 'btn primary', href: '#/atividades' }, 'Começar as atividades →'))),
    aiBox());
}

function renderActivities() {
  if (state.done) {
    rc(ui.main, h('div', { class: 'card celebrate' },
      h('div', { class: 'big' }, '3 / 3'), h('h1', {}, 'Tema dominado!'),
      h('p', { class: 'muted' }, `Você terminou as atividades de “${state.done}”. Os outros temas foram liberados.`),
      h('a', { class: 'btn primary', href: '#/', onclick: () => { state.done = null; } }, 'Escolher o próximo tema')));
    renderSide(null);
    return;
  }
  const task = state.task;
  const cur = task.activities.find(a => a.status !== 'correct');
  const fb = state.fb;
  const input = h('input', { type: 'text', id: 'ans', placeholder: 'Sua resposta', autocomplete: 'off', spellcheck: 'false', 'aria-label': 'Sua resposta' });
  const btn = h('button', { class: 'btn primary', type: 'submit' }, 'Verificar');
  const hintBox = h('div', { class: 'fb good hidden' }, 'Dica: ' + task.topic.hint);
  const form = h('form', { class: 'solve-row', onsubmit: async ev => {
    ev.preventDefault(); if (!input.value.trim()) return; btn.disabled = true;
    try {
      const r = await api('/api/task/answer', 'POST', { activity_id: cur.id, answer: input.value });
      state.task = r.task;
      if (r.unlocked) { state.done = r.task.topic.name; state.task = null; state.fb = null; await loadTree(); renderActivities(); return; }
      if (r.correct) state.fb = { good: true, msg: 'Correto! Próxima atividade.' };
      else state.fb = { good: false, msg: r.message, left: r.attempts_left, revealed: r.revealed };
      renderActivities();
    } catch (e) { state.fb = { good: false, msg: e.message }; renderActivities(); }
  } }, input, btn);

  rc(ui.main, 
    h('div', { class: 'crumbs' }, 'Atividades obrigatórias'),
    h('h1', {}, task.topic.name),
    h('div', { class: 'dots', role: 'img', 'aria-label': `${task.correct} de ${task.total} atividades concluídas` },
      task.activities.map(a => h('div', { class: 'dot' + (a.status === 'correct' ? ' done' : a === cur ? ' cur' : '') }))),
    h('div', { class: 'card accent' },
      h('div', { class: 'muted' }, `Atividade ${task.correct + 1} de ${task.total}`),
      h('div', { class: 'q' }, cur.question),
      form,
      fb ? h('div', { class: 'fb ' + (fb.good ? 'good' : 'bad'), role: 'status' }, fb.msg + (fb.left != null ? ` (${fb.left} ${fb.left === 1 ? 'tentativa restante' : 'tentativas restantes'} antes de mostrarmos a resolução)` : '')) : null,
      hintBox,
      h('div', { style: null }, h('button', { type: 'button', class: 'btn small ghost', onclick: () => hintBox.classList.toggle('hidden') }, 'Ver dica')),
      fb && fb.revealed ? h('div', { class: 'reveal' }, h('h3', {}, 'Resolução da questão anterior'),
        h('div', { class: 'problem' }, fb.revealed.question), renderSteps(fb.revealed.steps),
        h('div', { class: 'answer' }, h('span', { class: 'lbl' }, 'Resposta'), h('span', { class: 'val' }, fb.revealed.answer))) : null),
    h('details', { class: 'fold' }, h('summary', {}, 'Rever a resolução do tema'), h('div', {},
      h('div', { class: 'problem' }, task.solution.problem), renderSteps(task.solution.steps))),
    aiBox());
  input.focus();
}

/* ---------- início ---------- */
(async function init() {
  try { await bootShell(); }
  catch { state.me = null; renderAuth(); }
})();

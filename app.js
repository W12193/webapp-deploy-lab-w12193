'use strict';

const state = { tasks: [], filter: 'all' };

const el = (id) => document.getElementById(id);

async function api(url, options = {}) {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) {
    let message = `请求失败 (${response.status})`;
    try {
      const body = await response.json();
      if (body.error) message = body.error;
    } catch (_) { /* 忽略非 JSON 响应 */ }
    throw new Error(message);
  }
  if (response.status === 204) return null;
  return response.json();
}

let toastTimer;
function toast(message) {
  const node = el('toast');
  node.textContent = message;
  node.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('show'), 2200);
}

async function loadMeta() {
  try {
    const [meta, health] = await Promise.all([api('/api/meta'), api('/health')]);
    el('metaPlatform').textContent = meta.platform;
    el('metaStorage').textContent = meta.storage === 'file' ? '文件持久化' : '内存（临时）';
    el('metaVersion').textContent = `v${meta.version}`;
    el('metaHealth').textContent = health.status === 'ok' ? '正常 ✓' : health.status;
    el('metaHealth').style.color = 'var(--success)';
    el('platformBadge').textContent = `当前平台：${meta.platform}`;
  } catch (error) {
    el('metaHealth').textContent = '不可用';
    toast(`无法读取元信息：${error.message}`);
  }
}

async function loadTasks() {
  try {
    const data = await api('/api/tasks');
    state.tasks = data.items;
    render();
  } catch (error) {
    toast(`加载任务失败：${error.message}`);
  }
}

function render() {
  const list = el('taskList');
  const visible = state.tasks.filter((task) => {
    if (state.filter === 'active') return !task.done;
    if (state.filter === 'done') return task.done;
    return true;
  });

  list.innerHTML = visible.map((task) => `
    <li class="task-item ${task.done ? 'done' : ''}" data-id="${escapeHtml(task.id)}">
      <input type="checkbox" ${task.done ? 'checked' : ''} aria-label="切换完成状态" />
      <span class="task-title">${escapeHtml(task.title)}</span>
      <span class="task-id">${escapeHtml(task.id)}</span>
      <button class="delete-btn" type="button" title="删除任务" aria-label="删除任务">×</button>
    </li>
  `).join('');

  el('emptyState').hidden = visible.length > 0;
  const done = state.tasks.filter((task) => task.done).length;
  el('taskCount').textContent = `${done}/${state.tasks.length} 已完成`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);
}

el('addForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const input = el('taskInput');
  const title = input.value.trim();
  if (!title) return;
  try {
    await api('/api/tasks', { method: 'POST', body: JSON.stringify({ title }) });
    input.value = '';
    await loadTasks();
    toast('任务已添加');
  } catch (error) {
    toast(error.message);
  }
});

el('taskList').addEventListener('click', async (event) => {
  const item = event.target.closest('.task-item');
  if (!item) return;
  const id = item.dataset.id;
  const task = state.tasks.find((entry) => entry.id === id);
  if (!task) return;

  try {
    if (event.target.classList.contains('delete-btn')) {
      await api(`/api/tasks/${encodeURIComponent(id)}`, { method: 'DELETE' });
      toast('任务已删除');
    } else if (event.target.type === 'checkbox') {
      await api(`/api/tasks/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: JSON.stringify({ done: event.target.checked }),
      });
    } else {
      return;
    }
    await loadTasks();
  } catch (error) {
    toast(error.message);
    await loadTasks();
  }
});

document.querySelectorAll('.filter').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.filter').forEach((item) => item.classList.remove('active'));
    button.classList.add('active');
    state.filter = button.dataset.filter;
    render();
  });
});

loadMeta();
loadTasks();

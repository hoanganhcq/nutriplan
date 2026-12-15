const statusLabels = {
  not_run: 'Chưa chạy', running: 'Đang chạy', passed: 'Đạt', failed: 'Lỗi',
  warning: 'Cảnh báo', skipped: 'Bỏ qua', blocked: 'Bị chặn', cancelled: 'Đã hủy',
};
const statusLabel = (status) => statusLabels[status] ?? statusLabels.not_run;
const state = { registry: null, section: 'data_kb', node: null, active: null, report: null,
  secondary: null, busy: false, loading: false, selectedHistory: null };
const main = document.querySelector('#main');
const errorBox = document.querySelector('#error');
const view = document.querySelector('#view');
const activeView = document.querySelector('#active-run');
const navigation = document.querySelector('#navigation');
const runAll = document.querySelector('#run-all');
const dateFormat = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'short', timeStyle: 'short' });
const numbers = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 });
const formatDate = (seconds) => dateFormat.format(new Date(seconds * 1000));
let poll = null;

function element(tag, className, content) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (typeof content === 'string' || typeof content === 'number') node.textContent = content;
  else if (content) node.append(...content.filter(Boolean));
  return node;
}

function button(label, action, id, options = {}) {
  const node = element('button', options.className ?? 'button', label);
  node.type = 'button';
  node.disabled = Boolean(options.disabled);
  node.dataset.focus = `${action}:${id}`;
  node.addEventListener('click', () => actions[action](id));
  return node;
}

function dot(status) {
  const mark = element('span', `dot status ${status}`);
  mark.setAttribute('aria-hidden', 'true');
  return mark;
}

function badge(status = 'not_run') {
  return element('span', `badge status ${status}`, [dot(status), document.createTextNode(statusLabel(status))]);
}

function showError(message = '') {
  errorBox.hidden = !message;
  errorBox.textContent = message;
}

async function api(path, body) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) Object.assign(headers, {
    'Content-Type': 'application/json', 'X-NutriPlan-Testing': '1',
  });
  const response = await fetch(`./${path}`, {
    headers, method: body === undefined ? 'GET' : 'POST',
    body: body === undefined ? undefined : JSON.stringify(body), cache: 'no-store',
  });
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) throw new Error(data?.error?.message ?? 'Không đọc được kết quả từ backend.');
  return data;
}

function isRunning() {
  return state.busy || Boolean(state.active?.status === 'running');
}

function currentNode(id) {
  const entry = state.registry.nodes[id];
  const progress = state.active?.results[id];
  return { ...entry, latest: progress && progress.status !== 'not_run' ? progress : entry.latest };
}

function groupStatus(group) {
  return group.sections.some(([, ids]) => ids.some((id) => state.active?.results[id]?.status === 'running'))
    ? 'running' : group.status;
}

function header(title, detail, status, action) {
  return element('header', 'page-header', [
    element('div', '', [element('div', 'heading-line', [element('h1', '', title), status && badge(status)]),
      element('p', 'muted', detail)]), action,
  ]);
}

function runButton(title, target, disabled = false) {
  return button(title, 'run', target, { className: 'button primary', disabled: disabled || isRunning() });
}

function treeRow(id) {
  const entry = currentNode(id);
  const node = button('', 'node', id, { className: 'node' });
  node.setAttribute('aria-pressed', String(state.node === id));
  node.append(dot(entry.latest.status), element('span', '', [
    element('strong', 'mono', entry.id), element('small', '', entry.title_vi),
  ]));
  return element('li', 'leaf', [node]);
}

function resultDetails(result) {
  const content = [];
  if (result.seconds !== undefined) content.push(element('p', 'muted',
    `${numbers.format(result.seconds)} giây${result.exit_code === undefined ? '' : ` · Mã thoát ${result.exit_code}`}`));
  if (result.reason) content.push(element('p', 'flag', result.reason));
  if (result.counts) {
    content.push(element('div', 'counts', Object.entries(result.counts).map(([status, amount]) =>
      element('span', `badge status ${status}`, `${amount} ${statusLabel(status).toLowerCase()}`))));
  }
  if (result.cases?.length) {
    content.push(table(['Ca kiểm thử', 'Kết quả', 'Giây'], result.cases.map((entry) => [
      element('span', '', [element('code', '', entry.name),
        entry.locations.length ? element('small', 'source mono', entry.locations.join(' · ')) : null]),
      badge(entry.status), numbers.format(entry.seconds),
    ])));
  }
  if (result.metrics && Object.keys(result.metrics).length) {
    content.push(table(['Chỉ số', 'Giá trị'], Object.entries(result.metrics).map(([key, value]) =>
      [element('code', '', key), numbers.format(value)])));
  }
  return content;
}

function table(labels, rows) {
  const headerRow = element('tr', '', labels.map((label) => element('th', '', label)));
  const body = element('tbody', '', rows.map((row) => element('tr', '', row.map((cell) =>
    element('td', '', typeof cell === 'string' ? cell : [cell])))));
  return element('div', 'table-wrap', [element('table', '', [element('thead', '', [headerRow]), body])]);
}

function flowCard(flow, internal = false) {
  return element('section', 'panel flow', [
    element('div', 'section-head', [element('div', '', [element('h2', '', flow.title_vi),
      element('p', 'muted', flow.description_vi)]),
    runButton(internal ? 'Chạy luồng nội bộ' : 'Chạy luồng', flow.id)]),
    element('ol', 'steps', flow.steps.map(([label, id]) => element('li', '', [
      element('strong', '', label), badge(currentNode(id).latest.status),
    ]))),
  ]);
}

function groupPage(group) {
  const entry = currentNode(state.node);
  const nodes = element('ul', 'tree', [element('li', '', [
    element('strong', 'tree-root mono', [dot(groupStatus(group)),
      document.createTextNode(`${group.id}${group.port ? ` :${group.port}` : ''}`)]),
    element('ul', '', group.sections.map(([title, ids]) => element('li', 'branch', [
      element('span', '', title), element('ul', '', ids.map(treeRow)),
    ]))),
  ])]);
  const latest = entry.latest;
  const summary = element('section', 'panel detail', [
    element('div', 'section-head', [element('h2', 'mono', entry.id), badge(latest.status)]),
    element('p', 'muted', entry.description_vi), element('code', 'source mono', entry.file_path),
    element('p', 'muted', `Tầng ${entry.tier} · Tối đa ${entry.timeout_s} giây`),
    element('code', 'source mono', entry.runner.command),
    entry.blocked_reason ? element('p', 'flag', entry.blocked_reason) : null,
    element('div', 'button-row', [runButton('Chạy ô này', entry.id, Boolean(entry.blocked_reason)),
      button('Lịch sử ô', 'nodeHistory', entry.id),
      latest.run_id ? button('Xem lượt chạy', 'report', latest.run_id) : null]),
    element('div', 'subsection', resultDetails(latest)),
  ]);
  return [header(group.title_vi, group.description_vi, groupStatus(group), runButton('Chạy cả nhóm', group.id)),
    element('div', 'layout', [element('section', 'panel', [element('h2', '', 'Cây thành phần'), nodes]), summary]),
    flowCard(state.registry.flows.find((flow) => flow.id === group.flow), true),
  ];
}

function benchmarkCard(entry) {
  const metrics = entry.metrics.map((metric) => {
    const value = metric.value === null ? '—' : `${numbers.format(metric.value)}${metric.archived ? ' · lưu trữ' : ''}`;
    return [metric.title_vi, element('span', `metric ${metric.passed === null ? '' : metric.passed ? 'good' : 'bad'}`, value),
      metric.gate ? `${metric.gate[0]} ${numbers.format(metric.gate[1])}` : '—', trend(metric.trend)];
  });
  const providers = Object.entries(entry.providers);
  return element('section', 'panel', [
    element('div', 'section-head', [element('h2', '', entry.title_vi), badge(entry.status)]),
    element('p', 'muted', entry.description_vi), element('code', 'source mono', entry.source),
    entry.blocked_reason ? element('p', 'flag', entry.blocked_reason) : null,
    table(['Chỉ số', 'Giá trị', 'Ngưỡng', 'Xu hướng'], metrics),
    providers.length ? table(['Provider trong dataset card', 'Số mẫu', 'Xu hướng tỷ lệ (%)'], providers.map(([provider, count]) =>
      [provider, numbers.format(count), trend(entry.provider_trends?.[provider] ?? [])])) : null,
    element('div', 'button-row', [runButton('Chạy kiểm thử', entry.target, !entry.runnable),
      entry.latest_run_id ? button('Xem lượt chạy', 'report', entry.latest_run_id) : null]),
  ]);
}

function trend(points) {
  if (points.length < 2) return '—';
  const max = Math.max(1, ...points.map((point) => point.value));
  const caption = points.map((point) => `${formatDate(point.at)} · ${numbers.format(point.value)}`).join('\n');
  const bars = points.map((point) => {
    const bar = element('progress');
    bar.max = max;
    bar.value = point.value;
    bar.setAttribute('aria-hidden', 'true');
    return bar;
  });
  const chart = element('span', 'trend', bars);
  chart.setAttribute('role', 'img');
  chart.setAttribute('aria-label', caption);
  chart.title = caption;
  return chart;
}

function gatePage(data) {
  return [header('Release Gate', `Nguồn ngưỡng và quy trình · ${data.source}`,
    data.passed ? 'passed' : 'blocked', runButton('Chạy Release Gate', data.target)),
  element('div', 'cards', data.stages.map((stage) => element('section', 'panel', [
    element('div', 'section-head', [element('h2', '', stage.title_vi), badge(stage.status)]),
    ...stage.nodes.map((id) => element('code', 'mono source', id)),
    ...stage.reasons.map((reason) => element('p', 'flag', reason)),
  ])))];
}

function renderReport() {
  const entry = state.report;
  const logs = element('ol', 'log', entry.log.map((log) => element('li', '', [
    element('time', '', formatDate(log.at)), element('span', '', log.message),
  ])));
  return [header('Kết quả lượt kiểm thử', `${entry.target} · ${formatDate(entry.started_at)}`, entry.status),
    element('div', 'layout', [
      element('section', 'panel', [element('h2', '', 'Kết quả từng ô'), ...Object.entries(entry.results).map(([id, result]) =>
        element('details', 'subsection', [element('summary', 'heading-line', [element('code', '', id), badge(result.status)]),
          ...resultDetails(result)]))]), element('section', 'panel', [element('h2', '', 'Nhật ký lượt chạy'), logs]),
    ]),
  ];
}

function historyPage() {
  const title = state.selectedHistory ? `Lịch sử · ${state.selectedHistory}` : 'Lịch sử kiểm thử';
  return [header(title, 'Các lượt kiểm thử được lưu tại backend.'), element('section', 'panel',
    state.secondary?.length ? state.secondary.map((entry) => element('div', 'history-row', [
      element('div', '', [element('code', '', entry.target), element('p', 'timestamp', formatDate(entry.started_at))]),
      badge(entry.status), button('Xem kết quả', 'report', entry.run_id),
    ])) : [element('p', 'empty', 'Chưa có lượt kiểm thử.')])];
}

function activeRun() {
  const run = state.active;
  activeView.hidden = !run;
  if (!run) return;
  const results = Object.values(run.results);
  const finished = results.filter(({ status }) => !['running', 'not_run'].includes(status)).length;
  const progress = element('progress');
  progress.max = results.length;
  progress.value = finished;
  progress.setAttribute('aria-label', 'Tiến độ lượt kiểm thử');
  const current = Object.entries(run.results).find(([, result]) => result.status === 'running');
  const suffix = current ? ` · ${state.registry.nodes[current[0]]?.title_vi ?? current[0]}` : '';
  activeView.replaceChildren(element('div', 'section-head', [
    element('div', '', [element('div', 'heading-line', [element('strong', '', 'Lượt kiểm thử'), badge(run.status)]),
      element('p', 'muted', `${finished}/${results.length} ô đã xử lý${suffix}`)]),
    element('div', 'button-row', [button('Xem kết quả', 'report', run.run_id),
      run.status === 'running' ? button(run.cancel_requested ? 'Đang hủy…' : 'Hủy lượt chạy', 'cancel', run.run_id,
        { className: 'button danger', disabled: run.cancel_requested }) : null]),
  ]), progress);
}

function render() {
  if (!state.registry) return;
  const focus = document.activeElement?.dataset.focus;
  const group = state.registry.groups.find((item) => item.id === state.section);
  const nav = [...state.registry.groups, null, { id: 'flows', title_vi: 'Luồng toàn hệ thống' },
    { id: 'benchmarks', title_vi: 'Benchmark' }, { id: 'gate', title_vi: 'Release Gate' },
    { id: 'history', title_vi: 'Lịch sử kiểm thử' }];
  navigation.replaceChildren(...nav.map((entry) => {
    if (!entry) return element('hr', 'nav-separator');
    const node = button('', 'section', entry.id, { className: 'nav-item' });
    if (state.section === entry.id) node.setAttribute('aria-current', 'page');
    node.append(element('span', '', [document.createTextNode(entry.title_vi),
      entry.status ? element('small', '', `${entry.id}${entry.port ? ` :${entry.port}` : ''}`) : null]),
    entry.status ? dot(groupStatus(entry)) : element('span'));
    return node;
  }));
  main.setAttribute('aria-busy', String(state.loading));
  runAll.disabled = isRunning();
  activeRun();
  let content;
  if (group) content = groupPage(group);
  else if (state.section === 'flows') content = [header('Luồng toàn hệ thống', 'Các bước gắn với bộ kiểm thử hiện có.'),
    ...state.registry.flows.filter((flow) => flow.system).map((flow) => flowCard(flow))];
  else if (state.loading) content = [element('p', 'empty', 'Đang đọc kết quả…')];
  else if (state.section === 'benchmarks' && state.secondary) content = [
    header('Benchmark', `Ngưỡng mục tiêu · ${state.secondary[0].threshold_source}`),
    element('div', 'cards', state.secondary.map(benchmarkCard)),
  ];
  else if (state.section === 'gate' && state.secondary) content = gatePage(state.secondary);
  else if (state.section === 'history') content = historyPage();
  else if (state.section === 'report' && state.report) content = renderReport();
  else content = [element('p', 'empty', 'Chưa có kết quả.')];
  view.replaceChildren(...content);
  if (focus) [...document.querySelectorAll('[data-focus]')].find((item) => item.dataset.focus === focus)?.focus({ preventScroll: true });
}

async function select(section, nodeId = null) {
  state.section = section;
  state.selectedHistory = nodeId;
  state.secondary = null;
  state.report = null;
  showError();
  const group = state.registry.groups.find((item) => item.id === section);
  if (group) state.node = group.sections[0][1][0];
  const fetchers = {
    benchmarks: () => Promise.all(state.registry.benchmarks.map((id) => api(`benchmarks/${id}/latest`))),
    gate: () => api('gate'),
    history: () => api(`history${nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : ''}`),
  };
  const load = fetchers[section];
  state.loading = Boolean(load);
  render();
  if (load) {
    try {
      const data = await load();
      if (state.section === section && state.selectedHistory === nodeId) state.secondary = data;
    } catch (error) { showError(error.message); }
    finally { state.loading = false; render(); }
  }
}

async function follow(id) {
  clearTimeout(poll);
  try {
    state.active = await api(`runs/${id}`);
    if (state.report?.run_id === id) state.report = state.active;
    render();
    if (state.active.status === 'running') poll = setTimeout(() => follow(id), 800);
    else {
      state.registry = await api('registry');
      if (['history', 'gate', 'benchmarks'].includes(state.section)) await select(state.section, state.selectedHistory);
      else render();
    }
  } catch (error) {
    showError(error.message);
    poll = setTimeout(() => follow(id), 2500);
  }
}

const actions = {
  section: select,
  node(id) { state.node = id; render(); },
  nodeHistory(id) { return select('history', id); },
  async run(target) {
    if (isRunning()) return;
    state.busy = true;
    showError();
    render();
    try {
      const { run_id: id } = await api('run', { target });
      await follow(id);
    } catch (error) { showError(error.message); }
    finally { state.busy = false; render(); }
  },
  async cancel(id) {
    try { await api(`runs/${id}/cancel`, {}); await follow(id); }
    catch (error) { showError(error.message); }
  },
  async report(id) {
    try {
      state.report = await api(`runs/${id}`);
      state.section = 'report';
      render();
    } catch (error) { showError(error.message); }
  },
};

runAll.addEventListener('click', () => actions.run('all'));
try {
  state.registry = await api('registry');
  await select(state.registry.groups[0].id);
  if (state.registry.active_run_id) await follow(state.registry.active_run_id);
} catch (error) {
  main.setAttribute('aria-busy', 'false');
  view.replaceChildren(element('p', 'empty', 'Không thể tải danh mục kiểm thử.'));
  showError(error.message);
}

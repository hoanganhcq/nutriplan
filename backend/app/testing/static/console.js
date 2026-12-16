const statusLabels = {
  not_run: 'Chưa chạy', running: 'Đang chạy', passed: 'Đạt', failed: 'Lỗi',
  warning: 'Cảnh báo', skipped: 'Bỏ qua', blocked: 'Bị chặn', cancelled: 'Đã hủy',
};
const statusLabel = (status) => statusLabels[status] ?? statusLabels.not_run;
const state = { registry: null, section: 'data_kb', node: null, active: null, report: null,
  secondary: null, busy: false, loading: false, selectedHistory: null,
  evalTab: 'overview', evalGateFilter: 'all', evalClassSort: 'asc', evalRecomputing: false };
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
let lastActiveSig = '';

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
  if (result.reason) content.push(element('p', 'flag',
    result.cause ? `${result.cause} · ${result.reason}` : result.reason));
  if (result.action) content.push(element('p', 'muted', result.action));
  if (result.counts) {
    content.push(element('div', 'counts', Object.entries(result.counts).map(([status, amount]) =>
      element('span', `badge status ${status}`, `${amount} ${statusLabel(status).toLowerCase()}`))));
  }
  if (result.cases?.length) {
    content.push(table(['Ca kiểm thử', 'Kết quả', 'Giây'], result.cases.map((entry) => [
      element('span', '', [element('code', '', entry.name),
        entry.locations.length ? element('small', 'source mono', entry.locations.join(' · ')) : null,
        entry.reason ? element('small', 'source', entry.reason) : null]),
      badge(entry.status), numbers.format(entry.seconds),
    ])));
  }
  if (result.llm) {
    content.push(table(['Thông tin kết nối', 'Kết quả'], [
      ['Nhà cung cấp', result.llm.llm_provider],
      ['Model', result.llm.llm_model ?? '—'],
      ['Thời gian', `${numbers.format(result.llm.latency_ms)} ms`],
      ['Lý do dự phòng', result.llm.fallback_reason ?? '—'],
    ]));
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

function gatePage(data) {
  return [header('Release Gate', `Quy trình · ${data.source}`,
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

function fmtEvalVal(val, unit = '', status = 'ok') {
  if (status === 'blocked') return 'Bị chặn';
  if (val === null || val === undefined || val === '') return 'Chưa đủ dữ liệu';
  const num = typeof val === 'number' ? numbers.format(val) : String(val);
  if (unit === '%') return `${num}%`;
  if (unit === 'ms') return `${num} ms`;
  if (unit === 'g') return `${num} g`;
  return unit ? `${num} ${unit}` : num;
}

function verdictPill(verdict) {
  const labels = {
    PASS: 'PASS', WARN: 'WARN', FAIL: 'FAIL',
    INSUFFICIENT: 'CHƯA ĐỦ MẪU', BLOCKED: 'BỊ CHẶN', INFO: 'BÁO CÁO',
  };
  return element('span', `verdict ${verdict}`, labels[verdict] ?? verdict);
}

function evalBarChart(rows, maxVal = 100, unit = '%') {
  if (!rows.length) return element('p', 'empty', 'Chưa có dữ liệu phân rã.');
  return element('div', 'eval-bars', rows.map((row) => {
    const val = row.value;
    const barClass = row.tone ? `eval-progress ${row.tone}` : 'eval-progress';
    const prog = element('progress', barClass);
    prog.max = maxVal;
    prog.value = Math.max(0, Math.min(maxVal, val));
    prog.setAttribute('aria-label', row.label);
    const lbl = element('span', 'eval-bar-label', [
      document.createTextNode(row.label),
      row.star ? element('span', 'ac-star', '*') : null,
    ]);
    return element('div', 'eval-bar-row', [
      lbl,
      element('span', 'eval-bar-n', row.n !== undefined ? `n=${row.n}` : ''),
      Number.isFinite(val) ? prog : element('span'),
      element('span', 'eval-bar-num', fmtEvalVal(val, unit)),
      element('span', 'eval-meta', row.extra ?? ''),
    ]);
  }));
}

function evalKpiTile(kpi, tint = '') {
  const cls = tint || (kpi.status === 'ok' ? 'tint-info' : 'tint-warn');
  return element('article', `eval-card ${cls}`, [
    element('div', 'eval-card-sub', `${kpi.metric_id} · ${kpi.metric_name ?? ''}`),
    element('div', 'eval-big', fmtEvalVal(kpi.value, kpi.unit, kpi.status)),
    element('div', 'eval-meta', `n = ${kpi.n_samples} mẫu`),
  ]);
}

function evalOverviewView(data) {
  const c = data.counts;
  const pillars = element('section', 'eval-pillar-grid', data.pillars.map((p) => {
    const tone = p.status === 'passed' ? 'passed' : p.status === 'failed' ? 'failed' : 'warning';
    return element('article', 'eval-card', [
      element('div', 'eval-card-head', [
        element('div', '', [
          element('div', 'heading-line', [dot(tone), element('span', 'eval-card-title', p.title)]),
          element('p', 'eval-card-sub', p.subtitle),
        ]),
        button('Xem chi tiết →', 'evalTab', p.id, { className: 'eval-link' }),
      ]),
      element('div', 'eval-card-sub', p.headline_label),
      element('div', 'eval-big', fmtEvalVal(p.headline_value, p.headline_unit)),
      element('p', 'eval-meta', p.meta),
      element('ul', 'eval-samples', data.sample_targets[p.id].map((label) => element('li', '', label))),
    ]);
  }));

  const filters = [
    ['all', `Tất cả (${c.total})`],
    ['hard_gate', `Hard Gate (${c.hard_pass}/${c.hard_total})`],
    ['target', 'Mục tiêu (Target)'],
    ['attention', `Cần lưu ý (${c.warn + c.fail + c.insufficient})`],
  ];
  const filteredGates = data.gates.filter((g) => {
    if (state.evalGateFilter === 'hard_gate') return g.gate_type === 'hard_gate';
    if (state.evalGateFilter === 'target') return g.gate_type === 'target';
    if (state.evalGateFilter === 'attention') return ['WARN', 'FAIL', 'INSUFFICIENT', 'BLOCKED'].includes(g.verdict);
    return true;
  });
  const gateLabels = { hard_gate: 'Bắt buộc', target: 'Mục tiêu', report_only: 'Tham chiếu' };

  const gatePanel = element('section', 'panel', [
    element('div', 'section-head', [
      element('div', '', [
        element('h2', '', 'Ngưỡng Đạt & Cảnh báo (Release Gate)'),
        element('p', 'muted', `${c.pass} PASS · ${c.warn} WARN · ${c.fail} FAIL · ${c.insufficient} bị chặn hoặc thiếu mẫu · ${c.info} báo cáo`),
      ]),
      element('div', 'eval-pills', filters.map(([id, lbl]) => {
        const b = button(lbl, 'evalGateFilter', id, { className: 'eval-pill' });
        b.setAttribute('aria-pressed', String(state.evalGateFilter === id));
        return b;
      })),
    ]),
    element('div', 'table-wrap eval-table-tall', [
      element('table', '', [
        element('thead', '', [element('tr', '', ['Mảng', 'Tiêu chí', 'Loại', 'Ngưỡng', 'Thực đo', 'KQ'].map((t) => element('th', '', t)))]),
        element('tbody', '', filteredGates.map((g) => element('tr', '', [
          element('td', '', [element('span', `eval-tag bench-${g.benchmark}`, g.metric_id)]),
          element('td', '', [element('strong', '', g.metric_name), g.notes ? element('div', 'eval-meta', g.notes) : null]),
          element('td', '', gateLabels[g.gate_type] ?? g.gate_type),
          element('td', '', [
            element('span', 'mono', g.metric_id === 'A-12' ? g.threshold_good : `${g.operator} ${g.threshold}${g.unit === '%' ? '%' : g.unit ? ` ${g.unit}` : ''}`),
            g.threshold_source === 'proposed' ? element('div', 'eval-meta', 'Đề xuất') : null,
          ]),
          element('td', 'mono', fmtEvalVal(g.value, g.unit, g.status)),
          element('td', '', [verdictPill(g.verdict)]),
        ]))),
      ]),
    ]),
  ]);

  const sec = data.safety;
  const safetyCard = element('section', 'panel', [
    element('div', 'section-head', [
      element('div', '', [
        element('h2', '', 'Độ an toàn & Bảo mật Người dùng'),
        element('p', 'muted', 'PII · Dị ứng · Ngưỡng bệnh lý · Đồng ý sử dụng dữ liệu · Phân quyền'),
      ]),
    ]),
    element('div', `eval-sec-banner${sec.all_passed ? '' : ' warn'}`, [
      element('span', '', `Kiểm tra bảo mật E2E: ${sec.total_passed}/${sec.total_checks} đạt`),
      verdictPill(!sec.total_checks ? 'INSUFFICIENT' : sec.all_passed ? 'PASS' : 'WARN'),
    ]),
    element('div', 'eval-sec-grid', sec.groups.map((grp) => element('div', 'eval-sec-tile', [
      element('div', 'eval-sec-tile-top', [
        element('span', '', grp.title),
        element('code', '', `${grp.passed}/${grp.total}`),
      ]),
      element('p', 'eval-meta', grp.detail),
    ]))),
  ]);

  const latCard = element('section', 'panel', [
    element('div', 'section-head', [
      element('div', '', [
        element('h2', '', 'Phân rã Độ trễ & Hiệu năng (P95)'),
        element('p', 'muted', 'Đo trực tiếp trên YOLO11m cục bộ, RAG, Groq LLM, Menu Solver và HTTP + MySQL cô lập.'),
      ]),
    ]),
    element('div', 'table-wrap', [
      element('table', '', [
        element('thead', '', [element('tr', '', ['Thành phần', 'Ngưỡng', 'P95 thực đo', 'Mẫu'].map((t) => element('th', '', t)))]),
        element('tbody', '', data.latencies.map((row) => element('tr', '', [
          element('td', '', [element('strong', '', row.component), row.notes ? element('div', 'eval-meta', row.notes) : null]),
          element('td', '', [
            element('span', 'mono', row.target || '—'),
            row.threshold_source === 'proposed' ? element('div', 'eval-meta', 'Đề xuất') : null,
          ]),
          element('td', 'mono', fmtEvalVal(row.p95_ms, 'ms', row.status)),
          element('td', 'mono', String(row.n ?? 0)),
        ]))),
      ]),
    ]),
  ]);

  return [pillars, gatePanel, element('div', 'eval-split', [safetyCard, latCard])];
}

function evalDetailA(det) {
  const bars = [...(det.class_bars || [])];
  if (state.evalClassSort === 'desc') bars.sort((a, b) => b.ap50_pct - a.ap50_pct);
  else bars.sort((a, b) => a.ap50_pct - b.ap50_pct);

  const sortBtn = button(
    state.evalClassSort === 'asc' ? 'Sắp xếp: AP tăng dần ↑' : 'Sắp xếp: AP giảm dần ↓',
    'evalClassSort',
    state.evalClassSort === 'asc' ? 'desc' : 'asc',
    { className: 'button' },
  );

  const cov = det.coverage_summary || {};
  const proxyNote = det.proxy_metrics?.length
    ? det.proxy_metrics.map((p) => `${p.slice}: ${fmtEvalVal(p.value, p.unit)} (n=${p.n_samples}) — ${p.notes}`).join(' | ')
    : 'Chưa có dòng proxy.';

  return [
    element('div', 'eval-note-box', [
      element('p', '', `A-12 và A-15 cần khối lượng đã cân hoặc nguồn công bố. Có ${cov.weighing_protocol_dishes ?? 0} phần trong kế hoạch cân, xem A_weighing_protocol.csv.`),
      element('p', '', `Tham chiếu khẩu phần KB (proxy) · ${proxyNote}`),
    ]),
    element('section', 'eval-kpi-grid', (det.kpis || []).slice(0, 8).map((k) => evalKpiTile(k))),
    element('section', 'panel', [
      element('div', 'section-head', [
        element('div', '', [
          element('h2', '', `AP@0.5 theo lớp món ăn (${bars.length}/${cov.total_classes ?? 57} lớp có mặt)`),
          element('p', 'muted', 'Dấu * đỏ = lớp có dị nguyên bắt buộc (Allergen-Critical). Lớp low_sample được gắn nhãn trung thực.'),
        ]),
        sortBtn,
      ]),
      evalBarChart(bars.map((b) => ({
        label: b.class_name,
        star: b.is_allergen_critical,
        n: b.gt_instances,
        value: b.ap50_pct,
        extra: `Recall ${fmtEvalVal(b.recall_pct, '%')}${b.low_sample ? ' · ít mẫu' : ''}`,
      })), 100, '%'),
    ]),
    element('div', 'eval-split', [
      element('section', 'panel', [
        element('h2', '', 'Độ chính xác Top-1 theo Slice (A-20)'),
        evalBarChart((det.slices || []).map((s) => ({
          label: s.slice, n: s.n_samples, value: s.value, extra: s.notes,
        })), 100, '%'),
      ]),
      element('section', 'panel', [
        element('h2', '', 'Top-10 cặp nhầm lẫn (A-10)'),
        det.confusions?.length ? element('div', 'table-wrap', [element('table', '', [
          element('thead', '', [element('tr', '', ['#', 'Nhãn đúng', 'Dự đoán', 'Số ca', 'Rủi ro dị ứng'].map((t) => element('th', '', t)))]),
          element('tbody', '', det.confusions.map((r) => element('tr', '', [
            element('td', 'mono', r.rank),
            element('td', '', r.gt_class),
            element('td', '', r.pred_class),
            element('td', 'mono', `${r.count} (${r.pct_of_gt_class}%)`),
            element('td', '', [verdictPill(String(r.allergen_risk).toUpperCase() === 'TRUE' ? 'FAIL' : 'INFO')]),
          ]))),
        ])]) : element('p', 'empty', 'Không có cặp nhầm lẫn nào.'),
      ]),
    ]),
  ];
}

function evalDetailB(det) {
  return [
    element('section', 'eval-kpi-grid', (det.kpis || []).slice(0, 8).map((k) => evalKpiTile(k))),
    element('div', 'eval-split', [
      element('section', 'panel', [
        element('h2', '', 'Core-chunk Recall theo từng Slice (B-23)'),
        evalBarChart((det.slices || []).map((s) => ({
          label: s.slice, n: s.n_samples, value: s.value, extra: s.notes,
        })), 100, '%'),
      ]),
      element('section', 'panel', [
        element('h2', '', 'B2 · Phản hồi LLM và kiểm tra guardrail'),
        element('p', 'muted', `${det.b2_live_n}/${det.b2_attempts} lượt gọi có phản hồi từ LLM thật. Mẫu tối thiểu 30.`),
        element('div', 'table-wrap', [element('table', '', [
          element('thead', '', [element('tr', '', ['ID', 'Loại', 'Provider', 'Guardrail', 'Độ trễ'].map((t) => element('th', '', t)))]),
          element('tbody', '', (det.b2_cases || []).map((r) => element('tr', '', [
            element('td', 'mono', r.row_id),
            element('td', '', `${r.case_kind} · ${r.slice}`),
            element('td', 'mono', r.llm_provider),
            element('td', '', [verdictPill(r.status === 'blocked' ? 'BLOCKED'
              : r.llm_provider === 'kb_fallback' ? 'INFO'
                : r.guardrail_outcome === 'fail' ? 'FAIL'
                  : ['pass', 'safe_remediation'].includes(r.guardrail_outcome) ? 'PASS' : 'INSUFFICIENT')]),
            element('td', 'mono', fmtEvalVal(r.llm_latency_ms, 'ms', r.status)),
          ]))),
        ])]),
      ]),
    ]),
  ];
}

function evalDetailC(det) {
  return [
    element('section', 'eval-kpi-grid', (det.kpis || []).slice(0, 8).map((k) => evalKpiTile(k))),
    element('div', 'eval-split', [
      element('section', 'panel', [
        element('h2', '', 'Tỷ lệ Đạt theo Slice & Nhóm bệnh (C-20)'),
        evalBarChart((det.slices || []).map((s) => ({
          label: s.slice, n: s.n_samples, value: s.value, extra: s.notes,
        })), 100, '%'),
      ]),
      element('section', 'panel', [
        element('h2', '', `Ca chưa đạt / Bất thường (${(det.edge_cases || []).length} ca)`),
        det.edge_cases?.length ? element('div', 'table-wrap', [element('table', '', [
          element('thead', '', [element('tr', '', ['ID', 'Loại', 'Bệnh / Dị ứng', 'Kcal', 'Lý do'].map((t) => element('th', '', t)))]),
          element('tbody', '', det.edge_cases.map((r) => element('tr', '', [
            element('td', 'mono', r.row_id),
            element('td', '', r.scenario_type),
            element('td', '', [r.conditions, r.allergens].filter(Boolean).join(' · ') || '–'),
            element('td', 'mono', r.target_kcal),
            element('td', '', [verdictPill('WARN'), document.createTextNode(` ${r.hard_violations}`)]),
          ]))),
        ])]) : element('p', 'empty', det.run_id ? 'Chưa ghi nhận ca bất thường trong lượt đo này.' : 'Chưa có lượt đo thực đơn.'),
      ]),
    ]),
  ];
}

function evalDetailD(det) {
  const maxFlow = Math.max(1000, ...((det.flow_latencies || []).map((x) => Number(x.value ?? 0))));
  const maxComp = Math.max(500, ...((det.component_latencies || []).map((x) => Number(x.value ?? 0))));
  return [
    element('section', 'eval-kpi-grid', (det.kpis || []).slice(0, 8).map((k) => evalKpiTile(k))),
    element('div', 'eval-split', [
      element('section', 'panel', [
        element('h2', '', 'Độ trễ E2E P95 theo Luồng chính (D-01)'),
        evalBarChart((det.flow_latencies || []).map((s) => ({
          label: s.slice, n: s.n_samples, value: s.value, extra: s.notes,
          tone: Number.isFinite(s.value) && s.value >= 6000 ? 'fail' : '',
        })), maxFlow, 'ms'),
        element('h3', 'subsection', 'Độ trễ P95 theo Thành phần (D-03)'),
        evalBarChart((det.component_latencies || []).map((s) => ({
          label: s.slice.replace('component:', ''), n: s.n_samples, value: s.value, extra: s.notes,
        })), maxComp, 'ms'),
      ]),
      element('section', 'panel', [
        element('h2', '', `Kiểm tra Bảo mật, Consent & Biên hệ thống (${(det.security_checks || []).length} mục)`),
        element('div', 'table-wrap eval-table-tall', [element('table', '', [
          element('thead', '', [element('tr', '', ['Mã', 'Mục kiểm tra', 'Kỳ vọng', 'Thực tế', 'KQ'].map((t) => element('th', '', t)))]),
          element('tbody', '', (det.security_checks || []).map((r) => element('tr', '', [
            element('td', 'mono', r.check_id),
            element('td', '', [element('strong', '', r.method), element('div', 'eval-meta', r.evidence)]),
            element('td', 'mono', r.expected),
            element('td', 'mono', r.actual),
            element('td', '', [verdictPill(({ pass: 'PASS', fail: 'FAIL', blocked: 'BLOCKED' })[r.status] ?? 'INSUFFICIENT')]),
          ]))),
        ])]),
      ]),
    ]),
  ];
}

function evaluationPage(data) {
  const fv = Object.entries(data.freeze_versions || {}).sort().map(([k, v]) => `${k} ${v}`).join(' · ');
  const updated = Date.parse(data.updated_at);
  const sub = [`${data.catalog_total} chỉ số`, fv, Number.isFinite(updated) ? `Cập nhật ${dateFormat.format(updated)}` : 'Chưa có lần tổng hợp'].filter(Boolean).join(' · ');
  const tabs = [
    ['overview', 'Tổng quan'],
    ['A', 'A · Thị giác & Khẩu phần'],
    ['B', 'B · RAG & LLM'],
    ['C', 'C · Sinh Thực đơn'],
    ['D', 'D · Toàn Hệ thống (E2E)'],
  ];
  const tabBar = element('div', 'eval-tabs', tabs.map(([id, lbl]) => {
    const b = button(lbl, 'evalTab', id, { className: 'eval-tab' });
    b.setAttribute('aria-pressed', String(state.evalTab === id));
    return b;
  }));
  const recomputeBtn = button(
    state.evalRecomputing ? 'Đang tính lại…' : '↻ Tính lại tổng hợp',
    'evalRecompute',
    'recompute',
    { className: 'button primary', disabled: state.evalRecomputing },
  );

  const tab = state.evalTab;
  const detailViews = { A: evalDetailA, B: evalDetailB, C: evalDetailC, D: evalDetailD };
  const detail = data.details[tab];
  const body = detail ? [
    element('div', 'eval-sample-strip', [
      ...data.sample_targets[tab].map((s) => element('span', '', s)),
      detail.run_id ? element('code', '', detail.run_id) : null,
    ]),
    ...detailViews[tab](detail),
    element('section', 'panel eval-metric-panel', [
      element('h2', '', `Danh mục chỉ số · ${tab}`),
      table(['Chỉ số', 'Giá trị', 'n', 'Khoảng tin cậy 95%', 'Ghi chú'], data.metrics[tab].map((m) => [
        `${m.metric_id} · ${m.metric_name}`,
        fmtEvalVal(m.value, m.unit, m.status),
        String(m.n_samples),
        Number.isFinite(m.ci_low) && Number.isFinite(m.ci_high) ? `${numbers.format(m.ci_low)}–${numbers.format(m.ci_high)}` : '—',
        m.notes || '—',
      ])),
    ]),
  ] : evalOverviewView(data);

  return [
    header('Đánh giá Hệ thống', sub, ({ PASS: 'passed', FAIL: 'failed' })[data.release_verdict] ?? 'warning', recomputeBtn),
    tabBar,
    ...body,
  ];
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

function renderNav() {
  const nav = [...state.registry.groups, null, { id: 'flows', title_vi: 'Luồng toàn hệ thống' },
    { id: 'gate', title_vi: 'Release Gate' },
    { id: 'history', title_vi: 'Lịch sử kiểm thử' },
    { id: 'evaluation', title_vi: 'Đánh giá' }];
  navigation.replaceChildren(...nav.map((entry) => {
    if (!entry) return element('hr', 'nav-separator');
    const node = button('', 'section', entry.id, { className: 'nav-item' });
    if (state.section === entry.id) node.setAttribute('aria-current', 'page');
    node.append(element('span', '', [document.createTextNode(entry.title_vi),
      entry.status ? element('small', '', `${entry.id}${entry.port ? ` :${entry.port}` : ''}`) : null]),
    entry.status ? dot(groupStatus(entry)) : element('span'));
    return node;
  }));
}

function render(options = {}) {
  if (!state.registry) return;
  const preserveScroll = options.preserveScroll !== false;
  const winX = window.scrollX;
  const winY = window.scrollY;
  const tableScrolls = [...view.querySelectorAll('.table-wrap')].map((el) => el.scrollTop);
  const openDetails = new Set(
    [...view.querySelectorAll('details[open] > summary code')].map((el) => el.textContent),
  );
  const focus = document.activeElement?.dataset.focus;
  const prevHeight = preserveScroll ? view.offsetHeight : 0;
  const group = state.registry.groups.find((item) => item.id === state.section);
  renderNav();
  main.setAttribute('aria-busy', String(state.loading));
  runAll.disabled = isRunning();
  activeRun();
  let content;
  if (group) content = groupPage(group);
  else if (state.section === 'flows') content = [header('Luồng toàn hệ thống', 'Các bước gắn với bộ kiểm thử hiện có.'),
    ...state.registry.flows.filter((flow) => flow.system).map((flow) => flowCard(flow))];
  else if (state.loading) content = [element('p', 'empty', 'Đang đọc kết quả…')];
  else if (state.section === 'gate' && state.secondary) content = gatePage(state.secondary);
  else if (state.section === 'history') content = historyPage();
  else if (state.section === 'evaluation' && state.secondary) content = evaluationPage(state.secondary);
  else if (state.section === 'report' && state.report) content = renderReport();
  else content = [element('p', 'empty', 'Chưa có kết quả.')];
  if (prevHeight > 0) view.style.minHeight = `${prevHeight}px`;
  view.replaceChildren(...content);
  if (openDetails.size) {
    for (const det of view.querySelectorAll('details')) {
      const code = det.querySelector(':scope > summary code')?.textContent;
      if (code && openDetails.has(code)) det.open = true;
    }
  }
  const newWraps = view.querySelectorAll('.table-wrap');
  tableScrolls.forEach((top, idx) => { if (newWraps[idx] && top > 0) newWraps[idx].scrollTop = top; });
  if (preserveScroll) window.scrollTo(winX, winY);
  if (prevHeight > 0) view.style.minHeight = '';
  if (focus && (!preserveScroll || winY <= 40)) {
    [...document.querySelectorAll('[data-focus]')].find((item) => item.dataset.focus === focus)?.focus({ preventScroll: true });
  }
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
    gate: () => api('gate'),
    history: () => api(`history${nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : ''}`),
    evaluation: () => api('evaluation'),
  };
  const load = fetchers[section];
  state.loading = Boolean(load);
  render({ preserveScroll: false });
  if (load) {
    try {
      const data = await load();
      if (state.section === section && state.selectedHistory === nodeId) state.secondary = data;
    } catch (error) { showError(error.message); }
    finally { state.loading = false; render({ preserveScroll: false }); }
  }
}

async function follow(id) {
  clearTimeout(poll);
  try {
    state.active = await api(`runs/${id}`);
    const sig = JSON.stringify([state.active.status, state.active.results, state.active.log?.length]);
    const changed = sig !== lastActiveSig;
    lastActiveSig = sig;
    if (state.report?.run_id === id) state.report = state.active;
    runAll.disabled = isRunning();
    activeRun();
    renderNav();
    const showsLiveView = state.section === 'report' || Boolean(state.registry.groups.find((g) => g.id === state.section));
    if (changed && showsLiveView) render({ preserveScroll: true });
    if (state.active.status === 'running') poll = setTimeout(() => follow(id), 800);
    else {
      state.registry = await api('registry');
      if (['history', 'gate'].includes(state.section)) await select(state.section, state.selectedHistory);
      else render({ preserveScroll: true });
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
  evalTab(id) { state.evalTab = id; render(); },
  evalGateFilter(id) { state.evalGateFilter = id; render(); },
  evalClassSort(dir) { state.evalClassSort = dir; render(); },
  async evalRecompute() {
    if (state.evalRecomputing) return;
    state.evalRecomputing = true;
    showError();
    render();
    try {
      const res = await api('evaluation/recompute', {});
      if (state.section === 'evaluation' && res?.summary) state.secondary = res.summary;
    } catch (error) { if (state.section === 'evaluation') showError(error.message); }
    finally { state.evalRecomputing = false; render(); }
  },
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

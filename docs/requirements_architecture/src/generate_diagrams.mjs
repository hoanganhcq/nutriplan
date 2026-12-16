import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SRC_DIR = path.resolve(__dirname, '../diagrams/src');
const OUT_DIR = path.resolve(__dirname, '../diagrams/out');
fs.mkdirSync(SRC_DIR, { recursive: true });
fs.mkdirSync(OUT_DIR, { recursive: true });

const W = 1200;
const H = 760;

const C = {
  navy: '#1B3B6F',
  ink: '#1E293B',
  muted: '#475569',
  clientFill: '#EAF3FF',
  clientBorder: '#2B6CB0',
  clientTitle: '#1E4E8C',
  beFill: '#EEF9F3',
  beBorder: '#2F855A',
  beTitle: '#1E563B',
  aiFill: '#FFF7ED',
  aiBorder: '#C05621',
  aiTitle: '#9C4221',
  dataFill: '#F3EFFE',
  dataBorder: '#6B46C1',
  dataTitle: '#44337A',
  extFill: '#FDF2F4',
  extBorder: '#C53030',
  extTitle: '#9B2C2C',
  qaFill: '#F1F5F9',
  qaBorder: '#475569',
  qaTitle: '#334155',
  planFill: '#F8FAFC',
  planBorder: '#94A3B8',
  fallback: '#C05621',
  async: '#6B46C1',
  blocked: '#DC2626',
  primary: '#334155',
};

function esc(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function svgDoc(title, subtitle, body, width = W, height = H) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${esc(title)}">
  <defs>
    <style>
      text { font-family: 'Segoe UI', 'Arial', 'Tahoma', sans-serif; }
      .title { font-size: 20.5px; font-weight: 700; fill: ${C.navy}; }
      .subtitle { font-size: 13.5px; font-weight: 400; fill: ${C.muted}; }
      .layer-title { font-size: 15.5px; font-weight: 700; }
      .box-title { font-size: 14.5px; font-weight: 700; fill: ${C.ink}; }
      .box-sub { font-size: 13.2px; font-weight: 400; fill: ${C.muted}; }
      .box-ref { font-size: 12.8px; font-weight: 600; fill: ${C.navy}; }
      .arrow-label { font-size: 13px; font-weight: 600; fill: ${C.ink}; }
      .legend-text { font-size: 13px; fill: ${C.ink}; }
      .small-bold { font-size: 13.5px; font-weight: 700; }
      .plan-text { font-size: 13px; font-style: italic; fill: #64748B; }
    </style>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.2" markerHeight="7.2" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="${C.primary}" />
    </marker>
    <marker id="arr-fb" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.2" markerHeight="7.2" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="${C.fallback}" />
    </marker>
    <marker id="arr-async" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.2" markerHeight="7.2" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="${C.async}" />
    </marker>
    <marker id="arr-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.2" markerHeight="7.2" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="${C.blocked}" />
    </marker>
    <filter id="shadow" x="-3%" y="-3%" width="106%" height="110%">
      <feDropShadow dx="0" dy="1.5" stdDeviation="1.8" flood-color="#0F172A" flood-opacity="0.08" />
    </filter>
  </defs>
  <rect x="0" y="0" width="${width}" height="${height}" fill="#FFFFFF" />
  <rect x="14" y="10" width="${width - 28}" height="52" rx="8" fill="#F4F7FB" stroke="#CBD5E1" stroke-width="1" />
  <text x="28" y="34" class="title">${esc(title)}</text>
  <text x="28" y="53" class="subtitle">${esc(subtitle)}</text>
${body}
</svg>
`;
}

function layerBox(x, y, w, h, title, fill, border, titleColor, dashed = false, badgeText = '') {
  const dashAttr = dashed ? ' stroke-dasharray="7,5"' : '';
  let out = `  <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="${fill}" stroke="${border}" stroke-width="1.8"${dashAttr} />\n`;
  out += `  <text x="${x + 14}" y="${y + 23}" class="layer-title" fill="${titleColor}">${esc(title)}</text>\n`;
  if (badgeText) {
    const bw = Math.max(90, badgeText.length * 7.6 + 18);
    out += `  <rect x="${x + w - bw - 10}" y="${y + 7}" width="${bw}" height="22" rx="11" fill="#FFFFFF" stroke="${border}" stroke-width="1.1" />\n`;
    out += `  <text x="${x + w - bw / 2 - 10}" y="${y + 22}" text-anchor="middle" class="box-ref" fill="${titleColor}">${esc(badgeText)}</text>\n`;
  }
  return out;
}

function compBox(x, y, w, h, title, lines = [], opts = {}) {
  const {
    border = '#475569',
    fill = '#FFFFFF',
    titleColor = C.ink,
    dashed = false,
    port = '',
    refText = '',
    accentBar = '',
    titleSize = null,
    subSize = null,
  } = opts;
  const dashAttr = dashed ? ' stroke-dasharray="6,4"' : '';
  let out = `  <g filter="url(#shadow)">\n`;
  out += `    <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${fill}" stroke="${border}" stroke-width="1.6"${dashAttr} />\n`;
  if (accentBar) {
    out += `    <rect x="${x}" y="${y}" width="6" height="${h}" rx="3" fill="${accentBar}" />\n`;
  }
  const cx = x + w / 2 + (accentBar ? 3 : 0);
  const totalLines = 1 + lines.length + (refText ? 1 : 0);
  const lineGap = lines.length >= 4 ? 17 : 17.5;
  const blockH = (totalLines - 1) * lineGap;
  let ty = y + (h - blockH) / 2 + 5;
  if (port) ty += 4.5;
  const tsAttr = titleSize ? ` style="font-size:${titleSize}px"` : '';
  const ssAttr = subSize ? ` style="font-size:${subSize}px"` : '';
  out += `    <text x="${cx}" y="${ty}" text-anchor="middle" class="box-title" fill="${titleColor}"${tsAttr}>${esc(title)}</text>\n`;
  for (const l of lines) {
    ty += lineGap;
    out += `    <text x="${cx}" y="${ty}" text-anchor="middle" class="${dashed ? 'plan-text' : 'box-sub'}"${ssAttr}>${esc(l)}</text>\n`;
  }
  if (refText) {
    ty += lineGap;
    out += `    <text x="${cx}" y="${ty}" text-anchor="middle" class="box-ref">${esc(refText)}</text>\n`;
  }
  if (port) {
    const pw = Math.max(54, port.length * 7.5 + 14);
    out += `    <rect x="${x + w - pw - 6}" y="${y - 8}" width="${pw}" height="17" rx="8.5" fill="${border}" />\n`;
    out += `    <text x="${x + w - pw / 2 - 6}" y="${y + 4.5}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#FFFFFF">${esc(port)}</text>\n`;
  }
  out += `  </g>\n`;
  return out;
}

function cylinder(x, y, w, h, title, lines = [], opts = {}) {
  const { border = C.dataBorder, fill = '#FFFFFF', topFill = '#EDE9FE', port = '', titleSize = null } = opts;
  const ry = 10.5;
  const rx = w / 2;
  const cx = x + rx;
  let out = `  <g filter="url(#shadow)">\n`;
  out += `    <path d="M ${x} ${y + ry} L ${x} ${y + h - ry} A ${rx} ${ry} 0 0 0 ${x + w} ${y + h - ry} L ${x + w} ${y + ry} Z" fill="${fill}" stroke="${border}" stroke-width="1.6" />\n`;
  out += `    <ellipse cx="${cx}" cy="${y + ry}" rx="${rx}" ry="${ry}" fill="${topFill}" stroke="${border}" stroke-width="1.6" />\n`;
  const totalLines = 1 + lines.length;
  const lineGap = lines.length >= 4 ? 16.5 : 17.5;
  let ty = y + ry * 2 + (h - ry * 2.5 - (totalLines - 1) * lineGap) / 2 + 4;
  const tsAttr = titleSize ? ` style="font-size:${titleSize}px"` : '';
  out += `    <text x="${cx}" y="${ty}" text-anchor="middle" class="box-title" fill="${C.dataTitle}"${tsAttr}>${esc(title)}</text>\n`;
  for (const l of lines) {
    ty += lineGap;
    out += `    <text x="${cx}" y="${ty}" text-anchor="middle" class="box-sub">${esc(l)}</text>\n`;
  }
  if (port) {
    const pw = Math.max(58, port.length * 7.5 + 14);
    out += `    <rect x="${x + w - pw - 6}" y="${y - 4}" width="${pw}" height="18" rx="9" fill="${border}" />\n`;
    out += `    <text x="${x + w - pw / 2 - 6}" y="${y + 9}" text-anchor="middle" font-size="11.8" font-weight="700" fill="#FFFFFF">${esc(port)}</text>\n`;
  }
  out += `  </g>\n`;
  return out;
}

function labelPill(x, y, text, border = '#CBD5E1', textColor = C.ink, fill = '#FFFFFF') {
  const pw = Math.max(44, text.length * 7.3 + 16);
  return (
    `  <rect x="${x - pw / 2}" y="${y - 10.5}" width="${pw}" height="20" rx="6" fill="${fill}" stroke="${border}" stroke-width="1" />\n` +
    `  <text x="${x}" y="${y + 4}" text-anchor="middle" class="arrow-label" fill="${textColor}">${esc(text)}</text>\n`
  );
}

function pathArrow(points, opts = {}) {
  const {
    style = 'primary',
    label = '',
    lx = null,
    ly = null,
    bidirectional = false,
  } = opts;
  const strokeMap = {
    primary: { color: C.primary, dash: '', marker: 'url(#arr)' },
    fallback: { color: C.fallback, dash: ' stroke-dasharray="6,4"', marker: 'url(#arr-fb)' },
    async: { color: C.async, dash: ' stroke-dasharray="3,4"', marker: 'url(#arr-async)' },
    blocked: { color: C.blocked, dash: ' stroke-dasharray="5,4"', marker: 'url(#arr-red)' },
  };
  const s = strokeMap[style] || strokeMap.primary;
  const d = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p[0]} ${p[1]}`).join(' ');
  const mStart = bidirectional ? ` marker-start="${s.marker}"` : '';
  let out = `  <path d="${d}" fill="none" stroke="${s.color}" stroke-width="1.85"${s.dash}${mStart} marker-end="${s.marker}" />\n`;
  if (label) {
    const mid = points[Math.floor(points.length / 2)];
    const prev = points[Math.max(0, Math.floor(points.length / 2) - 1)];
    const px = lx ?? (mid[0] + prev[0]) / 2;
    const py = ly ?? (mid[1] + prev[1]) / 2;
    out += labelPill(px, py, label, s.color, style === 'primary' ? C.ink : s.color);
  }
  return out;
}

function legendBar(y, items, width = W) {
  let out = `  <rect x="14" y="${y}" width="${width - 28}" height="34" rx="7" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1" />\n`;
  let cx = 26;
  const cy = y + 21;
  for (const item of items) {
    if (item.type === 'line') {
      const dash = item.dash ? ` stroke-dasharray="${item.dash}"` : '';
      out += `  <line x1="${cx}" y1="${cy - 4}" x2="${cx + 26}" y2="${cy - 4}" stroke="${item.color}" stroke-width="2.2"${dash} />\n`;
      cx += 33;
    } else if (item.type === 'box') {
      const dash = item.dash ? ` stroke-dasharray="${item.dash}"` : '';
      out += `  <rect x="${cx}" y="${cy - 12}" width="17" height="14" rx="3" fill="${item.fill}" stroke="${item.color}" stroke-width="1.5"${dash} />\n`;
      cx += 23;
    } else if (item.type === 'cyl') {
      out += `  <ellipse cx="${cx + 8.5}" cy="${cy - 10}" rx="8.5" ry="3.4" fill="#EDE9FE" stroke="${C.dataBorder}" stroke-width="1.3" />\n`;
      out += `  <path d="M ${cx} ${cy - 10} L ${cx} ${cy} A 8.5 3.4 0 0 0 ${cx + 17} ${cy} L ${cx + 17} ${cy - 10}" fill="#FFFFFF" stroke="${C.dataBorder}" stroke-width="1.3" />\n`;
      cx += 23;
    }
    out += `  <text x="${cx}" y="${cy}" class="legend-text">${esc(item.label)}</text>\n`;
    cx += item.label.length * 7.05 + 20;
  }
  return out;
}

function saveDiagram(filename, svg) {
  fs.writeFileSync(path.join(SRC_DIR, filename), svg, 'utf8');
  fs.writeFileSync(path.join(OUT_DIR, filename), svg, 'utf8');
}

// =========================================================================
// H01 — System Context
// =========================================================================
function buildH01() {
  let b = '';
  b += layerBox(18, 76, 305, 620, 'Tác nhân sử dụng & Vận hành', C.clientFill, C.clientBorder, C.clientTitle);
  b += compBox(36, 118, 269, 108, 'Người lớn tuổi có bệnh mạn tính', [
    'Tác nhân chính (Bà Trung, Ông Thanh)',
    'Chụp bữa ăn, xem lời khuyên dễ hiểu',
    'Chỉnh gram, xem thực đơn cỡ chữ lớn',
  ], { border: C.clientBorder, accentBar: C.clientBorder });
  b += compBox(36, 246, 269, 108, 'Người chăm sóc / Con cháu', [
    'Quản lý hồ sơ thành viên & đồng ý',
    'Lập thực đơn 1 ngày & mâm hộ gia đình',
    'Khóa/đổi món, xuất PDF in dán bếp',
  ], { border: C.clientBorder, accentBar: C.clientBorder });
  b += compBox(36, 374, 269, 104, 'Thành viên có nhu cầu riêng', [
    'Khai báo dị ứng (8 nhóm), kết cấu món',
    'Khẩu vị (5 vị) & mục tiêu năng lượng',
    'Tuổi <18: tự giới hạn phạm vi tư vấn',
  ], { border: C.clientBorder, accentBar: C.clientBorder });
  b += compBox(36, 504, 269, 108, 'Quản trị / QA nội bộ', [
    'Truy cập trực tiếp /internal/testing/ui',
    'Chạy 32 ô kiểm thử & 6 Release Gate',
    'Bị chặn hoàn toàn qua Frontend Proxy',
  ], { border: C.qaBorder, fill: '#F8FAFC', accentBar: C.qaBorder });
  b += compBox(36, 626, 269, 54, 'Chuyên gia dinh dưỡng (Ngoài tuyến)', [
    'Chấm T3: t3_expert_review_template.csv',
  ], { border: C.planBorder, fill: C.planFill, dashed: true, titleSize: 13.8 });

  b += layerBox(392, 112, 412, 548, 'HỆ THỐNG NUTRIPLAN', C.beFill, C.beBorder, C.beTitle, false, 'v0.1.0 · Modular Monolith');
  b += compBox(414, 156, 368, 92, 'Web Frontend SPA + API Proxy', [
    'React 18 + Vite 8 + Vercel/Dev Security Proxy',
    'UC1 Bữa ăn · UC2 Thực đơn · Nhật ký · Gia đình',
  ], { border: C.clientBorder, port: ':5173 / HTTPS' });
  b += compBox(414, 268, 368, 108, 'Backend FastAPI & Điều phối Nghiệp vụ', [
    'Auth PBKDF2 + 4 Consent + 12 HEALTH_RULE',
    'Tính dinh dưỡng xác định + Bộ sinh thực đơn 1 ngày',
    'RAG chỉ mục IDF + 6 Guardrails + Học liên tục CSV',
  ], { border: C.beBorder, port: ':8000' });
  b += compBox(414, 396, 368, 96, 'Pipeline Thị giác & Khẩu phần VietFood', [
    'YOLO11m (57/68 lớp) + FoodCNNv2 (ước lượng gram)',
    'Chạy in-process CPU hoặc Vision HTTP riêng (:8001)',
  ], { border: C.aiBorder, port: ':8001' });
  b += cylinder(414, 514, 174, 126, 'MySQL 8.4', ['23 bảng InnoDB', 'Hồ sơ · Bữa ăn', 'Thực đơn · Consent'], { port: ':3308' });
  b += cylinder(608, 514, 174, 126, 'VietFood KB & File', ['335 món (100g)', '2.680 dị nguyên', '55 clinical chunks']);

  b += layerBox(872, 76, 310, 620, 'Hệ thống & Nguồn bên ngoài', C.extFill, C.extBorder, C.extTitle);
  b += compBox(890, 118, 274, 106, 'Groq Cloud API (LLM chính)', [
    'gpt-oss-120b → failover gpt-oss-20b',
    'Diễn giải bữa ăn & chọn phương án menu',
    'Chỉ nhận dữ liệu đã lọc 31 trường PII',
  ], { border: C.extBorder, port: 'HTTPS' });
  b += compBox(890, 246, 274, 96, 'Gemini / OpenAI-Compat API', [
    'LLM dự phòng mức 2 (HTTPS NoRedirect)',
    'Hỗ trợ xoay vòng nhiều API key',
  ], { border: C.fallback, dashed: true, port: 'HTTPS' });
  b += compBox(890, 364, 274, 106, 'Local llama.cpp (Loopback)', [
    ':8081 — Text LLM dự phòng mức 3',
    ':8082 — VLM duyệt khung học liên tục',
    'Không gửi ảnh hay dữ liệu ra Internet',
  ], { border: C.aiBorder, port: ':8081 / :8082' });
  b += compBox(890, 492, 274, 94, 'Nguồn Tri thức Dinh dưỡng & Y khoa', [
    'NIN Việt Nam · USDA FDC · Calobee',
    'WHO · ADA 2026 · KDIGO 2024 · AHA · FDA',
  ], { border: C.dataBorder, titleSize: 13.8 });
  b += compBox(890, 604, 274, 76, 'Object Storage S3/R2 (Tùy chọn)', [
    'Model Registry nạp nóng trọng số YOLO',
  ], { border: C.qaBorder, dashed: true, port: 'HTTPS', titleSize: 13.8 });

  b += pathArrow([[305, 172], [358, 172], [358, 195], [414, 195]], { label: 'HTTPS', lx: 358, ly: 158 });
  b += pathArrow([[305, 300], [358, 300], [358, 212], [414, 212]]);
  b += pathArrow([[305, 426], [358, 426], [358, 228], [414, 228]]);
  b += pathArrow([[305, 558], [358, 558], [358, 326], [414, 326]], { label: 'QA Token', lx: 358, ly: 536 });

  b += pathArrow([[598, 248], [598, 268]], { bidirectional: true });
  b += pathArrow([[598, 376], [598, 396]], { bidirectional: true });
  b += pathArrow([[501, 492], [501, 514]], { bidirectional: true });
  b += pathArrow([[695, 492], [695, 514]], { bidirectional: true });

  b += pathArrow([[782, 294], [836, 294], [836, 170], [890, 170]], { label: 'HTTPS', lx: 836, ly: 154 });
  b += pathArrow([[782, 314], [890, 314]], { style: 'fallback', label: 'Fallback', lx: 836, ly: 294 });
  b += pathArrow([[782, 338], [836, 338], [836, 412], [890, 412]], { style: 'fallback', label: 'Loopback', lx: 836, ly: 394 });
  b += pathArrow([[890, 540], [782, 540]], { style: 'async', label: 'Nạp KB', lx: 836, ly: 522 });
  b += pathArrow([[890, 642], [836, 642], [836, 456], [782, 456]], { style: 'async', label: 'Sync', lx: 836, ly: 626 });

  b += legendBar(712, [
    { type: 'line', color: C.primary, label: 'Luồng đồng bộ chính' },
    { type: 'line', color: C.fallback, dash: '6,4', label: 'Đường dự phòng (Fallback)' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Nạp dữ liệu / Đồng bộ nền' },
    { type: 'cyl', label: 'Kho dữ liệu / CSDL' },
    { type: 'box', fill: C.planFill, color: C.planBorder, dash: '5,3', label: 'Tùy chọn / Ngoài tuyến' },
  ]);

  saveDiagram('H01_system_context.svg', svgDoc(
    'Hình 1: Sơ đồ Ngữ cảnh Hệ thống NutriPlan (System Context)',
    'Phạm vi hệ thống, tác nhân tương tác và các nhà cung cấp mô hình / nguồn dữ liệu bên ngoài (khớp mã nguồn nhánh VAnh)',
    b
  ));
}

// =========================================================================
// H02 — OVERALL ARCHITECTURE (Concise, 1 landscape page, 14 boxes, ZERO crossings!)
// =========================================================================
function buildH02() {
  let b = '';
  // Left stack: x=18..900 (w=882); Gutter: 900..940; Right External Providers: x=940..1182 (w=242)

  // Layer 1: Client Layer
  b += layerBox(18, 70, 882, 110, '1. Client Layer (Giao diện Web & Proxy bảo vệ)', C.clientFill, C.clientBorder, C.clientTitle, false, 'Xem Hình 3');
  b += compBox(36, 108, 384, 62, 'React 18 Web SPA (Vite 8)', [
    'UC1 Bữa ăn · UC2 Thực đơn · Nhật ký · Hồ sơ gia đình',
  ], { border: C.clientBorder, port: ':5173' });
  b += compBox(498, 108, 384, 62, 'Frontend API Proxy (Vite Dev / Vercel)', [
    'Same-Origin · 31-route Allowlist · ✕ Chặn /internal/testing',
  ], { border: C.clientBorder, port: '/api/*' });

  // Layer 2: Backend / API & Orchestration Layer
  b += layerBox(18, 204, 882, 114, '2. Backend / API & Orchestration Layer (FastAPI Modular Monolith)', C.beFill, C.beBorder, C.beTitle, false, 'Xem Hình 4');
  b += compBox(36, 242, 256, 66, 'Security, Auth & Consent Gate', [
    'Staging · CORS · Limit 42MiB',
    'PBKDF2 · 4 Opt-in Consents',
  ], { border: C.beBorder, port: ':8000' });
  b += compBox(318, 242, 294, 66, 'API Routers & Orchestrators', [
    '79 routes (15 routers) · Raw SQL Repo',
    'Meals · Profiles · Menu · Rules · Events',
  ], { border: C.beBorder });
  b += compBox(638, 242, 244, 66, 'Testing Console nội bộ (QA)', [
    '32 ô · 6 Release Gates · SSE',
    'Chỉ ở BE (/internal/testing/ui)',
  ], { border: C.qaBorder, fill: '#F8FAFC', accentBar: C.qaBorder });

  // Layer 3: AI, Rules & Recommender Modules (NOTE: RAG+LLM placed at rightmost slot so it connects DIRECTLY to Providers with ZERO crossing!)
  b += layerBox(18, 342, 882, 142, '3. AI, Rules & Recommender Modules (Tách vai: Vision ≠ Toán ≠ Luật ≠ LLM)', C.aiFill, C.aiBorder, C.aiTitle, false, 'Xem Hình 5–7');
  b += compBox(34, 380, 198, 94, 'Vision & Khẩu phần', [
    'YOLO11m (57/68 lớp)',
    'FoodCNNv2 (ước lượng g)',
  ], { border: C.aiBorder, port: ':8001 / CPU', refText: '→ Xem H5' });
  b += compBox(248, 380, 198, 94, 'Toán Dinh dưỡng & Luật', [
    '11 chỉ số (None ≠ 0)',
    '12 HEALTH_RULE + Dị ứng',
  ], { border: C.aiBorder, refText: '→ Xem H6' });
  b += compBox(462, 380, 202, 94, 'Bộ sinh Thực đơn & CL', [
    'Menu 1 ngày + Mâm chung',
    'PDF · BBox Learning CSV',
  ], { border: C.aiBorder, refText: '→ Xem H7' });
  b += compBox(680, 380, 204, 94, 'RAG + LLM + Guardrails', [
    'IDF Index (55 chunks)',
    'PII Strip · 6 luật chống bịa',
  ], { border: C.aiBorder, refText: '→ Xem H6' });

  // Layer 4: Data Layer (Cylinders)
  b += layerBox(18, 510, 882, 152, '4. Data Layer (Lưu trữ Quan hệ, Kho Tri thức & Artifacts)', C.dataFill, C.dataBorder, C.dataTitle, false, 'Xem Hình 8');
  b += cylinder(36, 544, 252, 106, 'MySQL 8.4 (InnoDB)', [
    '23 bảng nghiệp vụ (utf8mb4)',
    'Hồ sơ · Bữa · Menu · Consent · Rules',
  ], { port: ':3308 / :3306' });
  b += cylinder(332, 544, 254, 106, 'VietFood KB (File phẳng)', [
    '335 món (100g) · 2.680 dị nguyên',
    '55 chunks · 37 advice · SHA-256',
  ]);
  b += cylinder(630, 544, 252, 106, 'Model Weights & Local Store', [
    'food_detector.pt · foodcnn_v2.pt',
    'continue_learning.csv · SQLite QA',
  ]);

  // Right Column: External / Loopback Model Providers
  b += layerBox(942, 70, 240, 592, '5. Model Providers', C.extFill, C.extBorder, C.extTitle);
  b += compBox(958, 114, 208, 102, 'Groq Cloud API (Chính)', [
    'gpt-oss-120b → 20b (429)',
    'Circuit Breaker + Cache 90s',
  ], { border: C.extBorder, port: 'HTTPS' });
  b += compBox(958, 240, 208, 92, 'Gemini / OpenAI-Compat', [
    'Dự phòng mức 2 (HTTPS)',
    'Xoay vòng API key',
  ], { border: C.fallback, dashed: true, port: 'HTTPS' });
  b += compBox(958, 358, 208, 102, 'llama.cpp Cục bộ', [
    ':8081 Text LLM dự phòng',
    ':8082 VLM duyệt khung CL',
  ], { border: C.aiBorder, dashed: true, port: ':8081/:8082' });
  b += compBox(958, 486, 208, 76, 'KB Template Fallback', [
    'Lời khuyên xác định có nguồn',
    'Khi LLM lỗi / Guardrail chặn',
  ], { border: C.beBorder, fill: '#F0FDF4', dashed: true });
  b += compBox(958, 584, 208, 62, 'S3/R2 Registry (Tùy chọn)', [
    'Nạp nóng trọng số YOLO',
  ], { border: C.qaBorder, fill: C.planFill, dashed: true, titleSize: 13.8 });

  // Clean Non-Overlapping Arrows
  // Client -> Proxy
  b += pathArrow([[420, 139], [498, 139]], { label: 'REST', lx: 459, ly: 122 });
  // Proxy -> Security Gate (clean channel y=192 between Layer 1 & Layer 2; stops at Layer 2 border to avoid crossing title)
  b += pathArrow([[690, 170], [690, 192], [164, 192], [164, 204]], { label: 'HTTP / JSON / Multipart', lx: 430, ly: 192 });
  // Security Gate -> Orchestrators
  b += pathArrow([[292, 275], [318, 275]]);
  // Orchestrators -> 4 AI modules (clean bus y=329 between Layer 2 & Layer 3; stops at Layer 3 border)
  b += pathArrow([[465, 308], [465, 329], [133, 329], [133, 342]], { label: 'HTTP / In-proc', lx: 295, ly: 329 });
  b += pathArrow([[347, 329], [347, 342]]);
  b += pathArrow([[563, 329], [563, 342]]);
  b += pathArrow([[465, 329], [782, 329], [782, 342]]);

  // Layer 3 -> Data Layer (clean bus y=496 between Layer 3 & Layer 4; x=162 stops at Layer 4 border; x=520,740 clear title)
  b += pathArrow([[347, 474], [347, 496], [162, 496], [162, 510]], { label: 'SQL / TCP', lx: 232, ly: 496, bidirectional: true });
  b += pathArrow([[520, 474], [520, 544]], { label: 'Read KB', lx: 460, ly: 496 });
  b += pathArrow([[740, 474], [740, 544]], { style: 'async', label: 'Weights / CSV', lx: 740, ly: 496 });

  // RAG + LLM (rightmost slot x=884) -> External Providers (x=958) — CLEAN VERTICAL BUS x=920, ZERO BOX CROSSING!
  b += pathArrow([[884, 405], [920, 405], [920, 165], [958, 165]], { label: 'HTTPS', lx: 920, ly: 136 });
  b += pathArrow([[920, 286], [958, 286]], { style: 'fallback', label: '429', lx: 920, ly: 266 });
  b += pathArrow([[920, 405], [958, 405]], { style: 'fallback' });
  b += pathArrow([[884, 444], [920, 444], [920, 524], [958, 524]], { style: 'fallback', label: 'Fallback', lx: 920, ly: 544 });

  // Caption strip + Legend
  b += `  <rect x="14" y="672" width="1172" height="30" rx="6" fill="#EEF2FF" stroke="#C7D2FE" stroke-width="1" />\n`;
  b += `  <text x="600" y="692" text-anchor="middle" font-size="13.5" font-weight="600" fill="${C.navy}">Luồng chính: Client (React) → Proxy bảo mật → FastAPI Monolith → Vision/Rule/Menu/RAG+LLM → MySQL 8.4 + VietFood KB (mọi lỗi AI đều có Fallback an toàn).</text>\n`;

  b += legendBar(712, [
    { type: 'box', fill: C.clientFill, color: C.clientBorder, label: 'Client' },
    { type: 'box', fill: C.beFill, color: C.beBorder, label: 'Backend/Orch.' },
    { type: 'box', fill: C.aiFill, color: C.aiBorder, label: 'AI/Rules/Menu' },
    { type: 'cyl', label: 'Kho dữ liệu' },
    { type: 'box', fill: C.extFill, color: C.extBorder, label: 'Provider ngoài' },
    { type: 'line', color: C.primary, label: 'Luồng chính' },
    { type: 'line', color: C.fallback, dash: '6,4', label: 'Fallback' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Nền / Nạp tệp' },
  ]);

  saveDiagram('H02_overall_architecture.svg', svgDoc(
    'Hình 2: Kiến trúc Tổng thể Hệ thống NutriPlan (Modular Monolith — Tổng quan 1 trang)',
    '14 khối thành phần chính theo 5 lớp thực tế từ mã nguồn (không sử dụng kiến trúc Microservices tách rời từng nghiệp vụ)',
    b
  ));
}

// =========================================================================
// H03 — Client / Frontend Layer (Swapped HCI left / Services right -> ZERO crossing!)
// =========================================================================
function buildH03() {
  let b = '';
  b += layerBox(18, 72, 816, 622, 'Trình duyệt người dùng — React 18 + React Router 7 + Vite 8 SPA', C.clientFill, C.clientBorder, C.clientTitle, false, 'frontend/src/');

  b += layerBox(34, 110, 224, 238, 'Trang công khai (Public)', '#FFFFFF', '#93C5FD', C.clientTitle);
  b += compBox(48, 146, 196, 42, '/welcome · LandingPage', [], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(48, 196, 196, 42, '/dang-nhap · LoginPage', [], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(48, 246, 196, 42, '/dang-ky · RegisterPage', [], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(48, 296, 196, 42, '/dieu-khoan · TermsPage', [], { border: C.clientBorder, titleSize: 13.8 });

  b += layerBox(274, 110, 544, 238, 'Trang cần đăng nhập (<Protected> + <RequireMembers>)', '#FFFFFF', '#60A5FA', C.clientTitle);
  b += compBox(290, 146, 158, 86, 'HomePage (/)', ['Thẻ điều hướng', 'Ẩn thanh nav trên'], { border: C.clientBorder });
  b += compBox(462, 146, 174, 86, 'FamilyPage (/gia-dinh)', ['4 bệnh · 8 dị ứng', '5 vị · kết cấu · kcal'], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(650, 146, 154, 86, 'DiaryPage (/nhat-ky)', ['Lọc ngày/người', 'Mở lại nháp · Xóa'], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(290, 246, 250, 88, 'CapturePage (/chup-bua-an)', [
    'Tải 1–5 ảnh (≤3MiB) · BBox 3 màu',
    'Khoanh vùng · Sửa g · Giải thích RAG',
  ], { border: C.aiBorder, accentBar: C.aiBorder });
  b += compBox(556, 246, 248, 88, 'TodayMealsPage (/thuc-don)', [
    'MenuPage (1 ngày, khóa/đổi/PDF)',
    'HouseholdMealPage (mâm chung)',
  ], { border: C.beBorder, accentBar: C.beBorder });

  // Row 2: HCI on LEFT, Client Services on RIGHT (so Services connect straight to Proxy!)
  b += layerBox(34, 364, 304, 154, 'Thiết kế HCI & Khả năng Tiếp cận', '#FFFBEB', '#D97706', '#92400E');
  b += compBox(48, 400, 276, 102, 'Design Tokens & A11y (CSS thuần)', [
    'Font tự host WOFF2 (DM Sans, Lora)',
    'Chữ nền 18px · Nút chính ≥48px · Skip-link',
    'Modal bẫy focus · Khoanh ảnh bàn phím',
  ], { border: '#D97706', titleSize: 14 });

  b += layerBox(354, 364, 464, 154, 'Lớp Dịch vụ & Trạng thái phía Client', '#FFFFFF', '#93C5FD', C.clientTitle);
  b += compBox(368, 400, 140, 102, 'api.js / nutriplan', ['Gọi /api/* cùng gốc', '18 mã lỗi tiếng Việt', 'Xóa phiên khi 401'], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(518, 400, 140, 102, 'Session & Consent', ['localStorage session', 'runWithConsent()', 'store_health / vision'], { border: C.clientBorder, titleSize: 13.8 });
  b += compBox(668, 400, 136, 102, 'Crypto & Cache', ['SHA-256 ảnh nháp', 'DishLookup 30s', 'Vision poll 60s'], { border: C.clientBorder, titleSize: 13.8 });

  // Row 3: Honest status & security
  b += compBox(34, 534, 248, 144, 'Có mã nguồn nhưng chưa gắn UI', [
    'SuitabilityBadge.jsx (xanh/vàng/đỏ)',
    'chưa được import ở trang nào',
    'CapturePage dùng UnifiedMealNotes',
    '(Tránh / Cần lưu ý / Tham khảo)',
  ], { border: C.planBorder, fill: C.planFill, dashed: true, titleSize: 13.5 });
  b += compBox(298, 534, 250, 144, 'Kế hoạch – chưa hiện thực', [
    'PWA manifest.json & Service Worker',
    'CSS @media print (dùng PDF từ BE)',
    'Mobile-first min-width (đang max-width)',
    'Chuyển thành viên trên nháp UC1',
  ], { border: C.planBorder, fill: C.planFill, dashed: true, titleSize: 13.5 });
  b += compBox(564, 534, 254, 144, 'Ràng buộc Build & An toàn FE', [
    'vite.config.js ép VITE_API_URL=/api',
    'Cấm VITE_* chứa KEY/SECRET/TOKEN',
    'CSP strict: frame-ancestors none',
    'Không có UI học liên tục / QA',
  ], { border: C.blocked, fill: '#FEF2F2', titleSize: 13.8 });

  // Right: Proxy & Backend Boundary
  b += layerBox(862, 72, 320, 622, 'Biên Proxy & Cổng Backend', C.beFill, C.beBorder, C.beTitle);
  b += compBox(882, 120, 280, 152, 'Vercel Serverless Proxy (Staging)', [
    'frontend/server/api-proxy.js',
    'Same-origin + 31 mẫu route allowlist',
    'JSON ≤64KiB · Upload ≤4MiB (flag=1)',
    'Gắn X-NutriPlan-Staging-Token',
    'Timeout 15s / 50s · Chặn redirect 3xx',
  ], { border: C.beBorder, port: '/api/:path*', titleSize: 14 });
  b += compBox(882, 296, 280, 114, 'Vite Dev Proxy (Local)', [
    'frontend/vite.config.js',
    'Chuyển /api → DEV_API_TARGET',
    'Mặc định http://127.0.0.1:8000',
  ], { border: C.beBorder, port: ':5173' });
  b += compBox(882, 442, 280, 92, 'Ranh giới Cấm Testing Console', [
    '✕ Chặn /internal/testing/*',
    'Trả 404 PROXY_ROUTE_DENIED',
    '0 tham chiếu trong frontend/src',
  ], { border: C.blocked, fill: '#FEF2F2', titleColor: C.blocked });
  b += compBox(882, 570, 280, 104, 'FastAPI Backend', [
    'Nhận REST JSON / Multipart',
    'Kiểm tra Bearer + Consent',
  ], { border: C.beBorder, port: ':8000' });

  // Clean arrows right side of Services (x=804) -> Proxy (x=882)
  b += pathArrow([[804, 446], [848, 446], [848, 196], [882, 196]], { label: '/api/*', lx: 848, ly: 320 });
  b += pathArrow([[848, 352], [882, 352]]);
  b += pathArrow([[1022, 272], [1022, 296]], { style: 'async' });
  b += pathArrow([[1022, 410], [1022, 442]], { style: 'blocked' });
  b += pathArrow([[1162, 196], [1172, 196], [1172, 622], [1162, 622]]);
  b += pathArrow([[960, 534], [960, 570]], { label: 'HTTP / HTTPS', lx: 960, ly: 552 });

  b += legendBar(712, [
    { type: 'box', fill: '#FFFFFF', color: C.clientBorder, label: 'Màn hình / Service FE' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Biên bảo mật / Chặn QA' },
    { type: 'box', fill: C.planFill, color: C.planBorder, dash: '5,3', label: 'Kế hoạch chưa làm / Chưa gắn UI' },
    { type: 'line', color: C.primary, label: 'Luồng gọi API hợp lệ' },
    { type: 'line', color: C.blocked, dash: '5,4', label: 'Lộ trình bị từ chối' },
  ]);

  saveDiagram('H03_client_layer.svg', svgDoc(
    'Hình 3: Kiến trúc Lớp Client / Frontend (React 18, Dịch vụ, HCI & Proxy Bảo mật)',
    'Chi tiết các trang, luồng gọi /api/* cùng gốc, đặc điểm tiếp cận người lớn tuổi và cơ chế chặn /internal/testing/*',
    b
  ));
}

// =========================================================================
// H04 — Backend / API & Orchestration Layer
// =========================================================================
function buildH04() {
  let b = '';
  b += layerBox(18, 72, 1164, 114, 'Chuỗi Middleware & Bảo vệ Đầu vào (backend/app/main.py — Ngoài → Trong)', C.beFill, C.beBorder, C.beTitle, false, 'FastAPI :8000');
  b += compBox(36, 106, 212, 66, '1. StagingAccessMiddleware', ['X-NutriPlan-Staging-Token', 'Bỏ qua /health/live & ready'], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(274, 106, 200, 66, '2. CORSMiddleware', ['Exact origins (no wildcard)', 'HTTPS-only ở production'], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(500, 106, 212, 66, '3. RequestLimitMiddleware', ['Đếm stream ≤42MiB (max 64)', 'Trả 413 trước parse multipart'], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(738, 106, 206, 66, '4. Auth & DB Dependency', ['HTTPBearer → SHA-256 Session', '1 request = 1 MySQL Tx'], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(970, 106, 196, 66, '5. Exception Sanitizer', ['Ẩn password/input ở 422', 'Không log body/ảnh/PHI'], { border: C.blocked, titleSize: 13.8 });

  b += pathArrow([[248, 139], [274, 139]]);
  b += pathArrow([[474, 139], [500, 139]]);
  b += pathArrow([[712, 139], [738, 139]]);
  b += pathArrow([[944, 139], [970, 139]]);

  // Routers row
  b += layerBox(18, 202, 862, 172, '15 Routers FastAPI — 79 Endpoints (70 App + 9 QA)', '#FFFFFF', C.beBorder, C.beTitle);
  b += compBox(34, 238, 198, 122, 'Auth, Consent & Health', [
    'auth.py · sessions.py',
    'consents.py · health.py',
    'PBKDF2 600k · Lockout 5x',
    '4 opt-in consents',
  ], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(246, 238, 198, 122, 'Hộ gia đình & Danh mục', [
    'households.py · members.py',
    'profiles.py · dishes.py',
    'Kiểm tra quyền sở hữu hộ',
    '335 món chuẩn 100g',
  ], { border: C.beBorder, titleSize: 13.8 });
  b += compBox(458, 238, 200, 122, 'UC1 Bữa ăn & Giải thích', [
    'meals.py (22) · assess_exp (1)',
    'Upload 1–5 ảnh · Undo',
    'Explain RAG+LLM · Advice',
    'Vision feedback API (ẩn FE)',
  ], { border: C.aiBorder, titleSize: 13.8 });
  b += compBox(672, 238, 194, 122, 'UC2 Thực đơn & Rules', [
    'menu_plans.py (17 routes)',
    'rules.py · events.py · dev.py',
    '1 ngày + Hộ gia đình + PDF',
    'Telemetry lọc metadata',
  ], { border: C.aiBorder, titleSize: 13.8 });

  // Internal Testing Console isolated box on right
  b += layerBox(896, 202, 286, 172, 'Router QA (Cô lập)', C.qaFill, C.blocked, C.blocked, true, 'no OpenAPI');
  b += compBox(914, 238, 250, 122, 'testing.py (/internal/testing/*)', [
    'Bật khi TESTING_CONSOLE_ENABLED',
    'Basic qa:<token> / Bearer · Origin',
    'POST cần X-NutriPlan-Testing: 1',
    'SSE stream + SQLite (30 lượt)',
  ], { border: C.blocked, fill: '#FEF2F2', titleSize: 13.5, subSize: 12.8 });

  // Services + Workers row
  b += layerBox(18, 396, 862, 148, 'Lớp Services Điều phối Nghiệp vụ (backend/app/services/)', C.aiFill, C.aiBorder, C.aiTitle);
  b += compBox(34, 430, 198, 100, 'Meal & Vision Service', [
    'meal_service.py',
    'vision_service · vietfood',
    'nutrition_service.py',
  ], { border: C.aiBorder, titleSize: 13.8 });
  b += compBox(246, 430, 204, 100, 'RAG, LLM & Guardrails', [
    'meal_guidance · medical_adv',
    'llm_providers · guardrails',
    'llm_privacy · local_explain',
  ], { border: C.aiBorder, titleSize: 13.8 });
  b += compBox(464, 430, 200, 100, 'Menu & Rules Services', [
    'menu_plan_service (2.2k)',
    'household_meal_service',
    'rules_service · rule_engine',
  ], { border: C.aiBorder, titleSize: 13.8 });
  b += compBox(678, 430, 188, 100, 'Auth, Consent & CL', [
    'auth_service · consent',
    'region_learning.py',
    'continuous_learning.py',
  ], { border: C.beBorder, titleSize: 13.8 });

  b += layerBox(896, 396, 286, 148, 'Async Lifespan Workers (Nền)', '#FAF5FF', C.async, C.dataTitle);
  b += compBox(914, 430, 250, 46, 'region_learning.run_worker()', ['Poll 5s · GET_LOCK · VLM :8082 → CSV'], { border: C.async, titleSize: 13.5, subSize: 12.5 });
  b += compBox(914, 484, 250, 46, 'vision_feedback.run_worker()', ['Dev/Test only · xếp hạng biến thể'], { border: C.async, dashed: true, titleSize: 13.5, subSize: 12.5 });

  // Repositories + Data bottom
  b += layerBox(18, 566, 1164, 130, '14 Repositories (Parameterized Raw SQL — Không dùng ORM) & Giao tiếp Kho dữ liệu', C.dataFill, C.dataBorder, C.dataTitle);
  b += compBox(36, 600, 420, 82, 'backend/app/repositories/*.py (14 tệp)', [
    'account · session · household · member · consent · dish · meal',
    'assessment · menu_plan · rule · event · vision_fb · demo · health',
  ], { border: C.dataBorder, titleSize: 14 });
  b += cylinder(496, 602, 210, 84, 'MySQL 8.4', ['mysql-connector-python', 'autocommit=False · TLS opt'], { port: ':3308' });
  b += cylinder(736, 602, 206, 84, 'VietFood KB (File)', ['mtime+size auto-reload', 'Inverted IDF index']);
  b += cylinder(968, 602, 198, 84, 'QA SQLite & CL Dir', ['history.sqlite3 (30 runs)', 'continue_learning.csv']);

  // Clean arrows stopping at layer boundaries / gutters (no title crossings!)
  b += pathArrow([[440, 186], [440, 202]]);
  b += pathArrow([[1038, 186], [1038, 202]], { style: 'blocked' });
  b += pathArrow([[440, 374], [440, 396]]);
  b += pathArrow([[246, 544], [246, 566]]);
  b += pathArrow([[456, 640], [496, 640]], { bidirectional: true });
  b += pathArrow([[866, 480], [896, 480]], { style: 'async' });
  b += pathArrow([[838, 544], [838, 602]], { style: 'async' });
  b += pathArrow([[1066, 544], [1066, 602]], { style: 'async' });

  b += legendBar(712, [
    { type: 'box', fill: C.beFill, color: C.beBorder, label: 'Middleware / Router' },
    { type: 'box', fill: C.aiFill, color: C.aiBorder, label: 'Service điều phối' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Cô lập bảo mật / QA' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Worker nền bất đồng bộ' },
    { type: 'cyl', label: 'CSDL / Tệp KB / SQLite' },
  ]);

  saveDiagram('H04_backend_orchestration.svg', svgDoc(
    'Hình 4: Kiến trúc Lớp Backend / API & Điều phối (FastAPI Modular Monolith)',
    'Chuỗi Middleware bảo mật, 79 endpoint trên 15 tệp router, dịch vụ nghiệp vụ, worker nền và 14 repository raw SQL',
    b
  ));
}

// =========================================================================
// H05 — Vision & Portion Pipeline
// =========================================================================
function buildH05() {
  let b = '';
  b += layerBox(18, 72, 232, 374, '1. Tiền xử lý & Kiểm tra', C.clientFill, C.clientBorder, C.clientTitle);
  b += compBox(34, 110, 200, 94, 'Đầu vào 1–5 ảnh', [
    'FE ≤3 MiB · BE ≤8 MiB',
    'Khuyến cáo ≤2 món/ảnh',
    'POST /meals/analyze',
  ], { border: C.clientBorder });
  b += compBox(34, 222, 200, 100, 'Kiểm tra an toàn ảnh', [
    'Magic-bytes JPEG/PNG/WebP',
    'Giới hạn ≤40MP (API ≤16MP)',
    'Single-frame · EXIF chuẩn',
  ], { border: C.beBorder });
  b += compBox(34, 340, 200, 88, 'Định danh toàn vẹn', [
    'Lưu SHA-256 image_digests',
    'Đối chiếu region & feedback',
  ], { border: C.dataBorder });
  b += pathArrow([[134, 204], [134, 222]]);
  b += pathArrow([[134, 322], [134, 340]]);

  // Stage 2: Provider Routing & Models
  b += layerBox(274, 72, 548, 374, '2. Định tuyến & Suy luận Thị giác', C.aiFill, C.aiBorder, C.aiTitle, false, 'VISION_PROVIDER');
  b += compBox(294, 112, 232, 90, 'Chế độ HTTP (:8001)', [
    'http_service.py / vision_api',
    'Hợp đồng vietfood-v1 / detections',
    'Bearer · NoRedirect · Consent',
  ], { border: C.aiBorder, port: 'HTTP', titleSize: 14 });
  b += compBox(574, 112, 230, 90, 'Chế độ Local In-Process', [
    'vietfood.py → FoodAdapter (CPU)',
    'Khóa tuần tự vietfood.LOCK',
    'SHA-256 verify manifest.json',
  ], { border: C.aiBorder, port: 'CPU', titleSize: 14 });

  b += compBox(294, 236, 234, 102, 'Detector: YOLO11m', [
    'food_detector.pt (40,62 MB)',
    '640×640 · 68 → 57 lớp hỗ trợ',
    'Loại 11 lớp (Con người, Cà rốt...)',
    'conf ≥ 0,6494 · NMS IoU 0,7',
  ], { border: C.aiBorder, accentBar: C.aiBorder, titleSize: 14 });
  b += compBox(574, 236, 230, 102, 'Portion: FoodCNNv2', [
    'portion_foodcnn_v2.pt (1,74 MB)',
    'DeepWeightCNN (Nutrition5k)',
    'Cắt RGB +5% pad → 224×224',
    'Không dùng vật tham chiếu',
  ], { border: C.aiBorder, accentBar: C.aiBorder, titleSize: 14 });

  b += compBox(294, 356, 510, 74, 'Hợp đồng Đầu ra (response.schema.json v1.0.0)', [
    'nutrition_status="not_computed" · portion="unvalidated_estimate"',
    'requires_user_review=true · Không tự cộng bbox · Không dùng Cloud VLM',
  ], { border: C.blocked, fill: '#FFFDF7', titleSize: 14, subSize: 12.8 });

  // Arrows Stage 1 -> Stage 2 -> Stage 3 (zero box crossings!)
  b += pathArrow([[234, 156], [294, 156]], { label: 'http', lx: 264, ly: 138 });
  b += pathArrow([[234, 272], [262, 272], [262, 218], [689, 218], [689, 202]], { label: 'vietfood', lx: 430, ly: 218 });
  b += pathArrow([[526, 156], [574, 156]], { style: 'fallback', label: '≤8s', lx: 550, ly: 136 });
  b += pathArrow([[411, 202], [411, 236]]);
  b += pathArrow([[689, 202], [689, 236]]);
  b += pathArrow([[528, 287], [574, 287]], { label: 'BBox', lx: 551, ly: 268 });
  b += pathArrow([[411, 338], [411, 356]]);
  b += pathArrow([[689, 338], [689, 356]]);

  // Stage 3
  b += layerBox(846, 72, 336, 374, '3. Ánh xạ KB & Xác nhận Người dùng', C.beFill, C.beBorder, C.beTitle);
  b += compBox(864, 112, 300, 88, 'Ánh xạ Lớp → Ứng viên KB', [
    'model_mapping.json (57 lớp hỗ trợ)',
    'automatic_mapping = false',
    'Chống nhầm đồng âm (Cà/Cá, Ốc/Óc)',
  ], { border: C.beBorder });
  b += compBox(864, 222, 300, 102, 'Hiệu chỉnh Human-in-the-Loop', [
    'Chọn đúng biến thể trong 335 món',
    'Cảnh báo ngoại lai > 2,5× khẩu phần chuẩn',
    'Sửa gram / Bỏ gợi ý / Tìm thủ công',
  ], { border: C.beBorder, accentBar: C.beBorder });
  b += compBox(864, 344, 300, 86, 'Tính Dinh dưỡng Xác định', [
    'nutrition_service.py (chuẩn 100g)',
    '11 chỉ số · giữ None cho dữ liệu thiếu',
  ], { border: C.dataBorder });

  b += pathArrow([[804, 392], [832, 392], [832, 156], [864, 156]], { label: 'class_id', lx: 832, ly: 282 });
  b += pathArrow([[1014, 200], [1014, 222]]);
  b += pathArrow([[1014, 324], [1014, 344]]);

  // Bottom Row
  b += layerBox(18, 466, 342, 230, 'Đường Dự phòng Thủ công', '#FFFBEB', C.fallback, C.aiTitle, true);
  b += compBox(36, 506, 306, 82, 'Tìm kiếm Danh mục Thủ công', [
    'GET /dishes (326 DISH + 9 INGREDIENT)',
    '100% chuẩn 100g · Nhập gram trực tiếp',
  ], { border: C.fallback, dashed: true });
  b += compBox(36, 604, 306, 76, 'Trạng thái Vision Unavailable', [
    'UI vẫn ghi nhận món bình thường',
    'VISION_PROVIDER=mock chỉ dev/test',
  ], { border: C.planBorder, fill: C.planFill, dashed: true });

  b += layerBox(384, 466, 798, 230, 'Khoanh Món Bỏ Sót & Học Liên Tục (BBox → VLM Review → CSV — Ẩn UI đánh giá sao)', C.dataFill, C.dataBorder, C.dataTitle);
  b += compBox(402, 508, 178, 96, 'Người dùng khoanh', [
    'Chuột / 2 góc / Phím',
    'POST /portion-estimate',
    'POST /items/region',
  ], { border: C.clientBorder, titleSize: 14 });
  b += cylinder(604, 508, 178, 96, 'CL_LABEL (MySQL)', ['CONTINUOUS_LEARNING', 'Tách khỏi user/meal ID', 'Ảnh chuẩn hóa JPEG'], { titleSize: 13.8 });
  b += compBox(806, 508, 170, 96, 'VLM Reviewer', [
    'llama.cpp :8082',
    'food_only & box_ok',
    'Lỗi → giữ pending',
  ], { border: C.aiBorder, port: ':8082', titleSize: 14 });
  b += cylinder(998, 508, 168, 96, 'Dataset Xuất CSV', ['continue_learning_raw', 'continue_learning.csv', 'region_images/ (no EXIF)'], { titleSize: 13.8 });

  b += compBox(402, 622, 764, 58, 'Giới hạn trung thực: FoodCNNv2 chưa kiểm định bữa ăn Việt (WAPE proxy 30,51%) · T1/T2 chưa có tập test độc lập', [
    'Bằng chứng: docs/reports/vietfood/portion_experiment.json · detection_policy.json · benchmarks/t1_t2_vision_status.csv',
  ], { border: C.blocked, fill: '#FEF2F2', titleSize: 13.2, subSize: 12.6 });

  b += pathArrow([[134, 428], [134, 472]], { style: 'fallback', label: 'Vision lỗi', lx: 192, ly: 450 });
  b += pathArrow([[342, 546], [372, 546], [372, 456], [832, 456], [832, 272], [864, 272]], { style: 'fallback' });
  b += pathArrow([[580, 556], [604, 556]]);
  b += pathArrow([[782, 556], [806, 556]], { style: 'async' });
  b += pathArrow([[976, 556], [998, 556]], { style: 'async' });

  b += legendBar(712, [
    { type: 'line', color: C.primary, label: 'Luồng suy luận chính' },
    { type: 'line', color: C.fallback, dash: '6,4', label: 'Dự phòng (HTTP→CPU / Thủ công)' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Học liên tục bất đồng bộ' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Ranh giới an toàn / Giới hạn trung thực' },
  ]);

  saveDiagram('H05_vision_portion_pipeline.svg', svgDoc(
    'Hình 5: Pipeline Thị giác Máy tính, Ước lượng Khẩu phần & Học Liên tục (Vision & Portion)',
    'YOLO11m (57/68 lớp) + FoodCNNv2 (RGB crop, không vật tham chiếu) → Xác nhận Human-in-the-Loop → Tính dinh dưỡng xác định',
    b
  ));
}

// =========================================================================
// H06 — RAG + LLM + Guardrails + Rule Engine
// =========================================================================
function buildH06() {
  let b = '';
  b += layerBox(18, 72, 360, 622, 'A. Động cơ Xác định (Quyết định Dữ kiện)', C.beFill, C.beBorder, C.beTitle);
  b += compBox(36, 114, 324, 90, '1. Tính Dinh dưỡng Xác định', [
    'nutrition_service.py (11 chỉ số chuẩn 100g)',
    'Giữ None cho missingNutrients (không = 0)',
    'Tách riêng estimates[] tham khảo tài liệu',
  ], { border: C.beBorder });
  b += compBox(36, 224, 324, 108, '2. Rule Engine & Đối chiếu Hồ sơ', [
    'medical_advice.py · rules_service.py',
    '12 HEALTH_RULE đang bật (v2026.12.1)',
    '4 bệnh người lớn (HTN, T2DM, CKD, CVD)',
    '8 dị nguyên (contains / possible / unknown)',
  ], { border: C.beBorder, accentBar: C.beBorder });
  b += compBox(36, 352, 324, 96, '3. Kiểm tra Phạm vi An toàn', [
    'Tuổi < 18: trả out_of_scope cho luật bệnh lý',
    '(chỉ giữ cảnh báo dị ứng)',
    'Nhắc đồng mắc (4 cặp) & ngưỡng Na 2000mg',
  ], { border: C.blocked, fill: '#FEF2F2' });
  b += compBox(36, 468, 324, 100, '4. Đầu ra Xác định (clinicalOverview)', [
    'Tổng năng lượng, % macro, món đóng góp',
    'notes[] gộp gọn: Tránh / Cần lưu ý / Tham khảo',
    'Không bao giờ bị LLM ghi đè hoặc sửa số',
  ], { border: C.beBorder });
  b += compBox(36, 588, 324, 88, 'Dự phòng Mẫu KB (Template Fallback)', [
    'meal_guidance.py → generatedBy = "template"',
    'Kèm adviceId + URL nguồn + miễn trừ y khoa',
    'Kích hoạt khi LLM lỗi / 429 / Guardrail chặn',
  ], { border: C.fallback, fill: '#FFFBEB', dashed: true });

  b += pathArrow([[198, 204], [198, 224]]);
  b += pathArrow([[198, 332], [198, 352]]);
  b += pathArrow([[198, 448], [198, 468]]);

  // Right Panel
  b += layerBox(402, 72, 780, 622, 'B. Pipeline RAG + LLM + Guardrails (CHỈ DIỄN GIẢI Tự nhiên)', C.aiFill, C.aiBorder, C.aiTitle, false, 'POST /meals/{id}/explain');

  b += cylinder(420, 114, 198, 122, 'clinical_kb.json', [
    '55 chunks (4 bệnh + 8 dị ứng',
    '+ 10 đồng mắc + dinh dưỡng)',
    'Tự xóa cache theo mtime+size',
  ]);
  b += compBox(644, 114, 246, 122, '1. Truy xuất RAG Chỉ mục IDF', [
    'vietfood.py:_build_clinical_index',
    'LRU 256 · < 0,04 ms (warm)',
    'Lọc SYSTEM_V2 / dialysis / <18t',
    'Đảm bảo ≥1 chunk/bệnh & dị nguyên',
  ], { border: C.aiBorder, titleSize: 14 });
  b += compBox(914, 114, 250, 122, '2. Lọc PII & Dựng Prompt', [
    'llm_privacy.py:private_context()',
    'Xóa 31 PII & che email/SĐT/key',
    'Gửi overview gọn + top 4 chunks',
    'Phạm vi: ≥18 tuổi, không mang thai',
  ], { border: C.blocked, fill: '#FEF2F2', titleSize: 14 });

  b += pathArrow([[618, 175], [644, 175]]);
  b += pathArrow([[890, 175], [914, 175]]);

  b += layerBox(420, 260, 744, 162, '3. Bộ Định tuyến LLM (llm_providers.py · Budget ≤24s · Circuit Breaker · Cache 90s)', '#FFFFFF', C.extBorder, C.extTitle);
  b += compBox(436, 300, 224, 104, 'Ưu tiên 1: Groq Cloud', [
    'openai/gpt-oss-120b',
    '429 → xoay sang gpt-oss-20b',
    '(_MODEL_COOLDOWNS độc lập)',
    'reasoning_effort="low" · JSON',
  ], { border: C.extBorder, port: 'HTTPS' });
  b += compBox(688, 300, 214, 104, 'Ưu tiên 2: Gemini / OAI', [
    'OPENAI_BASE_URL (HTTPS)',
    'reasoning_effort="none"',
    'Hỗ trợ nhiều backup key',
    'NoRedirect · cap 128 KiB',
  ], { border: C.fallback, dashed: true, port: 'HTTPS' });
  b += compBox(930, 300, 218, 104, 'Ưu tiên 3: Local llama.cpp', [
    '127.0.0.1:8081 (Loopback)',
    'ProxyHandler({}) bỏ proxy OS',
    'TCP probe nhanh 0,35s',
    'Qwen2.5-1.5B GGUF',
  ], { border: C.aiBorder, dashed: true, port: ':8081' });

  b += pathArrow([[1039, 236], [1039, 250], [548, 250], [548, 300]]);
  b += pathArrow([[660, 352], [688, 352]], { style: 'fallback', label: 'Fail', lx: 674, ly: 332 });
  b += pathArrow([[902, 352], [930, 352]], { style: 'fallback', label: 'Fail', lx: 916, ly: 332 });

  b += compBox(420, 448, 434, 134, '4. Kiểm duyệt Hậu sinh — llm_guardrails.py (6 Luật)', [
    '① schema_and_citations (khớp định dạng & nguồn)',
    '② numeric_grounding (mọi số liệu kcal/mg/g/% trong ±2%)',
    '③ missing_data_honesty (cấm bịa dữ liệu chất thiếu)',
    '④ safety: cấm kê đơn, chỉnh thuốc, chẩn đoán, "an toàn 100%"',
    '⑤ scope & PII: chặn thai kỳ, chống lộ ID · ⑥ word_budget',
  ], { border: C.blocked, fill: '#FEF2F2', accentBar: C.blocked, titleSize: 14, subSize: 12.6 });

  b += compBox(882, 448, 282, 134, '5. Phản hồi Hợp nhất (HTTP 200)', [
    'clinicalOverview + notes[] (từ A)',
    'explanation (LLM đạt chuẩn / Template)',
    'advice[] + sources[] + retrievedChunks',
    'generatedBy · guardrails · disclaimer',
  ], { border: C.beBorder, fill: '#F0FDF4', accentBar: C.beBorder, titleSize: 14 });

  b += compBox(420, 602, 744, 72, 'Bất biến Phân vai: Rule Engine quyết định dữ kiện & cảnh báo; LLM chỉ diễn đạt tự nhiên', [
    'Mọi phản hồi vi phạm bất kỳ luật nào (1–6) đều bị hủy (remediated) và chuyển sang Template KB có nguồn.',
  ], { border: C.navy, fill: '#EEF2FF', titleSize: 13.8, subSize: 12.8 });

  b += pathArrow([[360, 518], [386, 518], [386, 248], [914, 248]], { label: 'Ngữ cảnh xác định', lx: 494, ly: 248 });
  b += pathArrow([[637, 404], [637, 448]]);
  b += pathArrow([[854, 515], [882, 515]], { label: 'Đạt 6/6', lx: 868, ly: 492 });
  b += pathArrow([[420, 548], [390, 548], [390, 632], [360, 632]], { style: 'fallback', label: 'Chặn / Lỗi', lx: 390, ly: 588 });
  b += pathArrow([[198, 676], [198, 686], [1173, 686], [1173, 515], [1164, 515]], { style: 'fallback', label: 'Template có nguồn', lx: 600, ly: 686 });

  b += legendBar(712, [
    { type: 'box', fill: C.beFill, color: C.beBorder, label: 'Động cơ xác định (Rules/Math)' },
    { type: 'box', fill: C.aiFill, color: C.aiBorder, label: 'RAG & LLM diễn giải' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Lọc PII / Guardrails 6 luật' },
    { type: 'line', color: C.fallback, dash: '6,4', label: 'Failover model / Fallback Template KB' },
  ]);

  saveDiagram('H06_rag_llm_guardrails_rules.svg', svgDoc(
    'Hình 6: Pipeline RAG + LLM + Guardrails + Rule Engine (Phân vai Xác định vs Diễn giải)',
    'Truy xuất chỉ mục IDF, loại bỏ 31 trường PII, định tuyến đa LLM có failover và kiểm duyệt hậu sinh 6 luật chống ảo giác',
    b
  ));
}

// =========================================================================
// H07 — Menu Recommender
// =========================================================================
function buildH07() {
  let b = '';
  b += layerBox(18, 72, 1164, 326, 'A. Bộ Sinh Thực Đơn Cá Nhân 1 Ngày (menu_plan_service.py — POST /menu-plans/draft | generate | confirm)', C.beFill, C.beBorder, C.beTitle, false, 'days = 1 (3 bữa)');

  b += compBox(34, 112, 198, 134, '1. Hồ sơ & Mục tiêu', [
    '4 bệnh lý · 8 dị nguyên',
    'Kết cấu (normal/soft/liquid)',
    'Kcal mục tiêu · Sở thích',
    'Chế độ: draft / verified',
  ], { border: C.clientBorder });

  b += compBox(256, 112, 224, 134, '2. Lọc Ràng Buộc Cứng (100%)', [
    'Chỉ nhận absent_in_recipe',
    'Loại contains / possible / unknown',
    'Khớp kết cấu & entity_type=DISH',
    'Đủ macro & nguồn gốc KB',
  ], { border: C.blocked, fill: '#FEF2F2', accentBar: C.blocked, titleSize: 13.8 });

  b += compBox(504, 112, 260, 134, '3. Định cỡ & Quay lui Cắt nhánh', [
    'Tỷ lệ bữa: Sáng 35% · Trưa 40% · Tối 25%',
    'Khẩu phần 0,5×–2,0× · Canh/súp ≤450g',
    'Backtracking (≤8.000 nút) + cắt nhánh',
    'Chặn lặp trưa–tối · 12 HEALTH_RULE',
  ], { border: C.aiBorder, accentBar: C.aiBorder, titleSize: 14 });

  b += compBox(788, 112, 186, 134, '4. Chấm điểm Mềm', [
    '0,40 Khớp calo (±5%)',
    '0,20 Đa dạng món',
    '0,15 Cân đối nhóm',
    '0,15 Sở thích · 0,10 Dễ nấu',
  ], { border: C.beBorder });

  b += compBox(998, 112, 168, 134, '5. Kiểm định Cuối', [
    '_validate_plan()',
    '0 rò rỉ dị nguyên',
    'Sáng/Trưa > Tối kcal',
    'Bất khả thi → từ chối',
  ], { border: C.beBorder, fill: '#F0FDF4' });

  b += compBox(34, 274, 1132, 108, '6. Vòng lặp Tương tác Người dùng trên Thực đơn (Mixed-Initiative, Kiểm soát & Xuất bản in)', [
    '• Khóa / Mở khóa món (PUT /lock)   ·   • Đổi món an toàn (GET/POST /alternatives → top 5–10 kèm nutritionDelta & softScoreDelta)',
    '• Sinh lại phần chưa khóa (POST /regenerate: all_unlocked / day / meal / item)   ·   • Hoàn tác 1–5 bước (MENU_PLAN_REVISION_HISTORY + draftHistory)',
    '• Xuất bản in PDF/HTML cỡ chữ lớn (DejaVuSans UTF-16BE, fontScale: normal 11pt / large 14pt / xlarge 18pt, kèm miễn trừ y khoa; chặn nếu PLAN_INVALID)',
  ], { border: C.navy, fill: '#F8FAFC', subSize: 12.8 });

  b += pathArrow([[232, 179], [256, 179]]);
  b += pathArrow([[480, 179], [504, 179]]);
  b += pathArrow([[764, 179], [788, 179]]);
  b += pathArrow([[974, 179], [998, 179]]);
  b += pathArrow([[1082, 246], [1082, 274]]);
  b += pathArrow([[634, 274], [634, 246]], { style: 'async', label: 'Sinh lại', lx: 682, ly: 260 });

  b += layerBox(18, 414, 1164, 282, 'B. Bộ Gợi Ý Bữa Ăn Hộ Gia Đình — "Hôm nay ăn gì?" (household_meal_service.py — POST /menu-plans/suggest-meal)', C.aiFill, C.aiBorder, C.aiTitle, false, 'Nhiều thành viên');

  b += compBox(34, 454, 198, 134, '1. Tập Thành viên Ăn chung', [
    'Chọn 1..N thành viên & buổi',
    'Khẩu vị từng người (5 vị)',
    'Bỏ qua seenDishes (≤24 món)',
    'Mục tiêu kcal tùy chỉnh',
  ], { border: C.clientBorder, titleSize: 13.8 });

  b += compBox(256, 454, 234, 134, '2. Lọc Chéo Dị Nguyên', [
    'Loại món contains dị nguyên',
    'của bất kỳ ai (chống lây chéo)',
    'Mỗi người nhận absent_in_recipe',
    'Khớp kết cấu từng thành viên',
  ], { border: C.blocked, fill: '#FEF2F2', accentBar: C.blocked, titleSize: 14 });

  b += compBox(514, 454, 240, 134, '3. Giao Tập Món & Chia Chế độ', [
    'common_ids = ∩ tập hợp lệ',
    '≠∅ → "shared" (≤4 phương án)',
    'Định cỡ khẩu phần RIÊNG từng người',
    'Xung đột → "individual" / "partial"',
  ], { border: C.aiBorder, accentBar: C.aiBorder, titleSize: 13.8 });

  b += compBox(778, 454, 200, 134, '4. Điểm Lâm sàng & Vị', [
    '≥18t: phạt mặn/chiên/đường',
    'và nội tạng; thưởng chất xơ',
    'Giảm vị xung đột bệnh (0,35→0,10)',
    'Canh ≤450g · Tô ≤650g',
  ], { border: C.beBorder, titleSize: 14, subSize: 12.6 });

  b += compBox(1002, 454, 164, 134, '5. Chọn Phương án', [
    'LLM chọn A..D + adviceId',
    'Fallback: options[0]',
    '1-click Lưu Nhật ký',
  ], { border: C.extBorder, titleSize: 14 });

  b += compBox(34, 608, 1132, 72, 'Kết quả Đo chuẩn Thực tế (2026-12-16, benchmarks/summary_after_100g_rag_fast_20261216.json & summary_after_final_20261216.json)', [
    'T4 (100 kịch bản = 80 thực đơn 1 ngày + 20 hộ gia đình): ĐẠT 100/100 (0 rò dị nguyên, 0 canh >450g, 0 lặp trưa–tối) · T5 (n=50 warm): P95 = 52,5–166,4 ms (≤ 3.000 ms)',
  ], { border: C.beBorder, fill: '#F0FDF4', titleSize: 13.6, subSize: 12.6 });

  b += pathArrow([[232, 521], [256, 521]]);
  b += pathArrow([[490, 521], [514, 521]]);
  b += pathArrow([[754, 521], [778, 521]]);
  b += pathArrow([[978, 521], [1002, 521]]);

  b += legendBar(712, [
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Ràng buộc cứng (Fail-Closed 100%)' },
    { type: 'box', fill: '#FFFFFF', color: C.aiBorder, label: 'Tối ưu tổ hợp & khẩu phần' },
    { type: 'box', fill: '#F0FDF4', color: C.beBorder, label: 'Xác minh & Kết quả đo thật' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Vòng lặp tương tác khóa/đổi/sinh lại' },
  ]);

  saveDiagram('H07_menu_recommender.svg', svgDoc(
    'Hình 7: Kiến trúc Bộ Sinh Thực Đơn Cá Nhân 1 Ngày & Gợi Ý Bữa Ăn Hộ Gia Đình (UC2)',
    'Lọc ràng buộc cứng fail-closed, tối ưu khẩu phần + quay lui cắt nhánh, hỗ trợ mâm chung/tách riêng và vòng lặp tương tác',
    b
  ));
}

// =========================================================================
// H08 — Data Layer & Actual ER Schema (Zero Sync-KB line crossing!)
// =========================================================================
function buildH08() {
  let b = '';
  b += layerBox(18, 72, 822, 622, 'MySQL 8.4 (InnoDB · utf8mb4 · backend/app/db/schema.sql — 23 Bảng thực tế)', C.dataFill, C.dataBorder, C.dataTitle, false, 'TCP :3308 / :3306');

  // Cluster 1
  b += layerBox(34, 108, 382, 220, 'Nhóm 1: Phiên, Tài khoản, Hộ & Đồng ý (6)', '#FFFFFF', '#A78BFA', C.dataTitle);
  b += compBox(46, 142, 166, 54, 'SESSION', ['PK session_id · token_hash'], { border: C.dataBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(234, 142, 168, 54, 'HOUSEHOLD', ['PK household_id · FK sess'], { border: C.dataBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(46, 206, 166, 54, 'ACCOUNT (1:1 HH)', ['PBKDF2 · lockout · terms'], { border: C.dataBorder, titleSize: 13.5, subSize: 12.4 });
  b += compBox(234, 206, 168, 54, 'MEMBER', ['4 bệnh · 8 dị ứng · ver'], { border: C.dataBorder, accentBar: C.dataBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(46, 270, 166, 46, 'CONSENT', ['PK (hh_id, type) · 4 cờ'], { border: C.beBorder, titleSize: 13.5, subSize: 12.2 });
  b += compBox(234, 270, 168, 46, 'CONSENT_HISTORY', ['Audit log cấp/thu hồi'], { border: C.beBorder, titleSize: 13, subSize: 12.2 });
  b += pathArrow([[212, 169], [234, 169]]);
  b += pathArrow([[318, 196], [318, 206]]);

  // Cluster 2
  b += layerBox(434, 108, 390, 220, 'Nhóm 2: Bữa ăn, Món ăn & Đánh giá (5)', '#FFFFFF', '#FB923C', C.aiTitle);
  b += compBox(448, 142, 172, 54, 'MEAL', ['draft/confirmed · digests'], { border: C.aiBorder, accentBar: C.aiBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(638, 142, 172, 54, 'MEAL_ITEM', ['est/conf_g · bbox JSON'], { border: C.aiBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(448, 206, 172, 54, 'MEAL_REVISION_HIST', ['Snapshot hoàn tác 1–5'], { border: C.aiBorder, titleSize: 12.8, subSize: 12.4 });
  b += compBox(638, 206, 172, 54, 'MEAL_MEMBER (M:N)', ['PK (meal_id, member_id)'], { border: C.aiBorder, titleSize: 12.8, subSize: 12.4 });
  b += compBox(448, 270, 362, 46, 'ASSESSMENT (UNIQUE meal_id, member_id)', ['suitability_level · meal_rev · profile_ver · reasons'], { border: C.aiBorder, titleSize: 13.2, subSize: 12.2 });
  b += pathArrow([[620, 169], [638, 169]]);
  b += pathArrow([[534, 196], [534, 206]]);

  // Cluster 3 (pushed down slightly to y=354 so horizontal gutter y=341 is completely empty!)
  b += layerBox(34, 354, 382, 192, 'Nhóm 3: Danh mục & Thực đơn (4)', '#FFFFFF', '#34D399', C.beTitle);
  b += compBox(46, 388, 356, 52, 'FOOD_ITEM (335 dòng đồng bộ từ VietFood KB)', ['PK food_id · UNIQUE vietfood_food_id · 100g · allergens'], { border: C.beBorder, accentBar: C.beBorder, titleSize: 13.5, subSize: 12.4 });
  b += compBox(46, 450, 170, 84, 'MENU_PLAN', ['FK member_id · 1 ngày', 'validation · soft_score'], { border: C.beBorder, titleSize: 13.8, subSize: 12.4 });
  b += compBox(232, 450, 170, 38, 'MENU_ITEM', ['portion_g · locked'], { border: C.beBorder, titleSize: 13.2, subSize: 12 });
  b += compBox(232, 496, 170, 38, 'MENU_PLAN_REV_HIST', ['Snapshot hoàn tác'], { border: C.beBorder, titleSize: 12.2, subSize: 12 });
  b += pathArrow([[216, 469], [232, 469]]);

  // Cluster 4
  b += layerBox(434, 354, 390, 326, 'Nhóm 4: Quy tắc, Đo đạc & Học Liên tục (8)', '#FFFFFF', '#94A3B8', C.qaTitle);
  b += compBox(448, 388, 172, 60, 'RULE_SOURCE', ['Tổ chức · Năm · URL', 'Áp dụng người lớn'], { border: C.beBorder, titleSize: 13.5, subSize: 12.4 });
  b += compBox(638, 388, 172, 60, 'HEALTH_RULE (12 bật)', ['CHECK enabled→source', 'v2026.12.1 · YELLOW/RED'], { border: C.beBorder, titleSize: 13.2, subSize: 12.2 });
  b += compBox(448, 460, 172, 52, 'NUTRITION_RULE', ['Legacy fail-closed'], { border: C.qaBorder, titleSize: 13.2, subSize: 12.4 });
  b += compBox(638, 460, 172, 52, 'USAGE_EVENT', ['Telemetry lọc PHI'], { border: C.qaBorder, titleSize: 13.2, subSize: 12.4 });
  b += compBox(448, 524, 172, 60, 'VISION_LABEL_FEEDBACK', ['Xếp hạng biến thể', '(dev/test only)'], { border: C.aiBorder, titleSize: 11.8, subSize: 12.2 });
  b += compBox(638, 524, 172, 60, 'VISION_TRAINING_SAMPLE', ['Verdict · rating 1–5', '(API only, ẩn FE)'], { border: C.aiBorder, titleSize: 11.8, subSize: 12.2 });
  b += compBox(448, 598, 224, 68, 'CONTINUOUS_LEARNING_LABEL', ['PK sample_id (SHA-256)', 'Độc lập: KHÔNG FK user/meal'], { border: C.blocked, fill: '#FEF2F2', titleSize: 12.2, subSize: 12.2 });
  b += compBox(684, 598, 126, 68, 'DEMO_DATASET', ['Dữ liệu mẫu', 'dev/demo'], { border: C.qaBorder, titleSize: 12.5, subSize: 12.2 });
  b += pathArrow([[620, 418], [638, 418]]);

  b += compBox(34, 558, 382, 122, 'Quản trị Schema & Diễn tập Migration', [
    'Không dùng ORM/Alembic — SQL thuần trong 14 repositories',
    'python -m app.db.schema_admin --apply (GET_LOCK advisory)',
    'python -m app.db.vietfood_catalog (nạp 335 món + 12 rules)',
    'CI xác minh idempotent (chạy --apply 2 lần liên tiếp)',
  ], { border: C.navy, fill: '#F8FAFC', titleSize: 13.8, subSize: 12.5 });

  b += pathArrow([[402, 234], [448, 169]], { style: 'async' });

  // Right Column
  b += layerBox(862, 72, 320, 622, 'Kho Tệp Phẳng, Model & SQLite Phụ trợ', '#FAF5FF', C.dataBorder, C.dataTitle);
  b += cylinder(880, 114, 284, 152, 'VietFood KB (data/knowledge_base/)', [
    'nutrition.csv: 335 món (100% chuẩn 100g)',
    'food_allergens.csv: 2.680 dòng (×8)',
    'clinical_kb.json: 55 chunks + 9 ngưỡng',
    'nutrition_advice (37) · meal_advice (6)',
    'provenance SHA-256 · estimates (229)',
  ], { titleSize: 13.6 });
  b += cylinder(880, 286, 284, 114, 'Model Artifacts (ai/models/vietfood/)', [
    'food_detector.pt (YOLO11m · 40,62 MB)',
    'portion_foodcnn_v2.pt (FoodCNNv2 · 1,74 MB)',
    'manifest.json (SHA-256) · classes.json (68)',
  ], { titleSize: 13.4 });
  b += cylinder(880, 420, 284, 116, 'Dataset Học Liên Tục (CSV + JPEG)', [
    'data/continuous_learning/vision_dataset/',
    'continue_learning_raw.csv & _learning.csv',
    'region_images/ (JPEG đã xóa EXIF)',
  ], { titleSize: 13.6 });
  b += cylinder(880, 556, 284, 120, '2 Kho SQLite 3 Phụ trợ (Ngoài App DB)', [
    '1) tests/reports/testing-console/history.sqlite3',
    '   (Bảng runs — 30 lượt QA gần nhất)',
    '2) %LOCALAPPDATA%/.../learning.sqlite3',
    '   (samples / rounds — huấn luyện YOLO offline)',
  ], { titleSize: 13.4 });

  // Sync KB routed cleanly through the empty horizontal gutter y=341!
  b += pathArrow([[880, 190], [850, 190], [850, 341], [422, 341], [422, 414], [402, 414]], { style: 'async', label: 'Sync KB', lx: 850, ly: 274 });

  b += legendBar(712, [
    { type: 'cyl', label: 'Kho tệp / CSDL phụ trợ' },
    { type: 'box', fill: '#FFFFFF', color: C.dataBorder, label: 'Bảng MySQL 8.4 (InnoDB)' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Tách định danh quyền riêng tư (không FK)' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Quan hệ liên nhóm / Đồng bộ KB' },
  ]);

  saveDiagram('H08_data_layer_er.svg', svgDoc(
    'Hình 8: Kiến trúc Lớp Dữ liệu & Mô hình Thực thể – Quan hệ (23 Bảng MySQL + VietFood KB + SQLite Phụ trợ)',
    'Lược đồ thực tế rút trực tiếp từ backend/app/db/schema.sql (khác kế hoạch ban đầu dùng SQLite cho ứng dụng)',
    b
  ));
}

// =========================================================================
// H09 — Deployment Architecture
// =========================================================================
function buildH09() {
  let b = '';
  b += layerBox(18, 72, 574, 622, 'A. Local Dev & Docker Compose', C.clientFill, C.clientBorder, C.clientTitle, false, 'docker-compose.yml');

  b += compBox(38, 110, 534, 58, 'Trình duyệt Web trên Máy người dùng / Máy demo', [
    'App: http://127.0.0.1:5173  ·  QA Console: http://127.0.0.1:8000/internal/testing/ui',
  ], { border: C.clientBorder, titleSize: 14, subSize: 12.6 });

  b += layerBox(38, 194, 534, 348, 'Mạng nội bộ Docker Compose (5 dịch vụ)', '#FFFFFF', C.beBorder, C.beTitle);
  b += compBox(56, 232, 232, 86, 'nutriplan-frontend', [
    'node:22-alpine · Vite Dev',
    'Mount ./frontend & FE_images',
    'DEV_API_TARGET → backend:8000',
  ], { border: C.clientBorder, port: ':5173', titleSize: 14, subSize: 12.6 });
  b += compBox(318, 232, 236, 86, 'nutriplan-backend', [
    'backend/Dockerfile (UID 10001)',
    'FastAPI + VietFood KB',
    'VISION_PROVIDER=http',
  ], { border: C.beBorder, port: ':8000', titleSize: 14, subSize: 12.6 });

  b += compBox(56, 356, 150, 82, 'nutriplan-db-init', [
    'One-shot khởi tạo',
    'schema_admin +',
    'vietfood_catalog',
  ], { border: C.qaBorder, dashed: true, titleSize: 13.5, subSize: 12.4 });
  b += cylinder(224, 352, 152, 90, 'nutriplan-mysql', [
    'mysql:8.4',
    'Vol: mysql_data',
  ], { port: ':3308→3306', titleSize: 13.5 });
  b += compBox(394, 356, 160, 82, 'nutriplan-vision', [
    'vision.Dockerfile',
    'PyTorch CPU · YOLO',
    '+ FoodCNNv2',
  ], { border: C.aiBorder, port: ':8001→8000', titleSize: 13.5, subSize: 12.4 });

  b += compBox(56, 456, 498, 72, 'Chế độ Chạy Trực tiếp (npm run dev / Uvicorn + Vite)', [
    'Backend (.venv) chạy in-process vietfood (CPU) nối MySQL :3308',
    'Hoặc tách Vision Local (:8001) + ngrok / cloudflared (scripts/vision/)',
  ], { border: C.qaBorder, fill: '#F8FAFC', titleSize: 13.6, subSize: 12.6 });

  b += compBox(38, 560, 534, 116, 'Dịch vụ Loopback Tùy chọn trên Host (127.0.0.1)', [
    '• llama-server (:8081) — Text LLM Qwen2.5-1.5B dự phòng (python -m app.local_llm)',
    '• llama-server (:8082) — VLM Qwen2.5-VL-3B duyệt khung (run-yolo-learning.ps1)',
    '• Dữ liệu học liên tục: ./data/continuous_learning/vision_dataset/ (volume)',
  ], { border: C.aiBorder, fill: '#FFF7ED', dashed: true, titleSize: 13.8, subSize: 12.4 });

  b += pathArrow([[172, 168], [172, 198]], { label: 'HTTP', lx: 130, ly: 182 });
  b += pathArrow([[288, 275], [318, 275]]);
  b += pathArrow([[386, 318], [300, 352]], { bidirectional: true });
  b += pathArrow([[474, 318], [474, 356]], { label: 'vietfood-v1', lx: 410, ly: 334 });
  b += pathArrow([[206, 397], [224, 397]], { style: 'async' });

  // Right: Cloud Staging / Production
  b += layerBox(612, 72, 570, 622, 'B. Cloud Staging / Production', C.beFill, C.beBorder, C.beTitle, false, 'HTTPS End-to-End');

  b += compBox(632, 110, 530, 58, 'Thiết bị Người dùng (Điện thoại / Máy tính)', [
    'Trình duyệt hiện đại · HTTPS · Same-Origin (Bearer token trong localStorage)',
  ], { border: C.clientBorder, titleSize: 14, subSize: 12.8 });

  b += compBox(632, 196, 530, 92, 'Vercel Edge + Serverless Proxy (vercel.json · api/index.js)', [
    'SPA tĩnh (dist/) + CSP strict + X-Frame-Options: DENY',
    'Serverless /api/:path* (60s): gắn Staging Token · ✕ chặn /internal/testing',
  ], { border: C.clientBorder, port: 'HTTPS :443', titleSize: 14, subSize: 12.6 });

  b += layerBox(632, 320, 530, 200, 'Railway Cloud Containers (Non-root UID 10001)', '#FFFFFF', C.beBorder, C.beTitle);
  b += compBox(650, 358, 238, 108, 'Railway: nutriplan-api', [
    'backend/Dockerfile (no PyTorch)',
    'Health: /health/ready (120s)',
    'ENVIRONMENT=production',
    'CORS HTTPS · Staging Gate',
  ], { border: C.beBorder, port: ':PORT', titleSize: 14, subSize: 12.6 });
  b += compBox(916, 358, 228, 108, 'Railway: Vision Service', [
    'deploy/vision.Dockerfile',
    'Health: /health/ready (180s)',
    'Poll S3/R2 Registry mỗi 60s',
    'Smoke gate lớp {5, 16}',
  ], { border: C.aiBorder, port: ':PORT', titleSize: 14, subSize: 12.6 });
  b += compBox(916, 474, 228, 36, 'Hoặc Vision Local qua Tunnel', [], { border: C.fallback, dashed: true, titleSize: 12.6 });

  b += cylinder(632, 560, 174, 116, 'Managed MySQL 8.4', ['TLS Cert+Host Verify', 'DATABASE_SSL_CA', 'lower_case=0 (Linux)'], { titleSize: 13.6 });
  b += compBox(824, 560, 166, 116, 'Groq & Gemini API', ['HTTPS Outbound', 'NoRedirect', 'Zero-PII Context'], { border: C.extBorder, fill: C.extFill, titleSize: 13.8 });
  b += compBox(1008, 560, 154, 116, 'S3 / R2 Registry', ['Trọng số YOLO', 'staging → prod', '(Tùy chọn)'], { border: C.qaBorder, fill: C.planFill, dashed: true, titleSize: 13.6 });

  b += pathArrow([[897, 168], [897, 196]], { label: 'HTTPS', lx: 938, ly: 182 });
  b += pathArrow([[769, 288], [769, 320]], { label: 'HTTPS + Staging Token', lx: 866, ly: 304 });
  b += pathArrow([[888, 412], [916, 412]], { label: 'Bearer', lx: 902, ly: 390 });
  b += pathArrow([[719, 466], [719, 560]], { label: 'TLS SQL', lx: 676, ly: 538, bidirectional: true });
  b += pathArrow([[840, 466], [840, 538], [907, 538], [907, 560]], { label: 'HTTPS', lx: 907, ly: 538 });
  b += pathArrow([[1085, 510], [1085, 560]], { style: 'async', label: '60s', lx: 1114, ly: 538 });

  b += legendBar(712, [
    { type: 'box', fill: '#FFFFFF', color: C.beBorder, label: 'Container / Tiến trình chính' },
    { type: 'box', fill: C.extFill, color: C.extBorder, label: 'API bên ngoài (HTTPS)' },
    { type: 'box', fill: C.planFill, color: C.qaBorder, dash: '5,3', label: 'Thành phần tùy chọn / One-shot' },
    { type: 'cyl', label: 'MySQL 8.4 (Volume / TLS)' },
  ]);

  saveDiagram('H09_deployment_architecture.svg', svgDoc(
    'Hình 9: Kiến trúc Triển khai Hệ thống (Local Docker Compose & Cloud Staging / Production)',
    'Hai mô hình triển khai thực tế: bộ 5 container Docker Compose chạy cục bộ và kiến trúc Vercel Proxy → Railway + Managed MySQL',
    b
  ));
}

// =========================================================================
// Sequence Diagram Helper
// =========================================================================
function buildSequence(title, subtitle, lifelines, steps, notes = []) {
  let b = '';
  const topY = 78;
  const botY = 696;
  const n = lifelines.length;
  const padX = 88;
  const stepX = (W - padX * 2) / (n - 1);
  const xs = lifelines.map((_, i) => Math.round(padX + i * stepX));

  lifelines.forEach((ll, i) => {
    const x = xs[i];
    b += `  <line x1="${x}" y1="${topY + 50}" x2="${x}" y2="${botY}" stroke="#94A3B8" stroke-width="1.5" stroke-dasharray="5,5" />\n`;
    b += compBox(x - 84, topY, 168, 50, ll.title, ll.sub ? [ll.sub] : [], { border: ll.color, fill: ll.fill, titleSize: 14, subSize: 12.6 });
  });

  for (const nt of notes) {
    b += `  <rect x="${nt.x}" y="${nt.y}" width="${nt.w}" height="${nt.h}" rx="7" fill="${nt.fill}" stroke="${nt.border}" stroke-width="1.4" stroke-dasharray="${nt.dash || ''}" />\n`;
    b += `  <text x="${nt.x + 12}" y="${nt.y + 18}" class="small-bold" fill="${nt.color}">${esc(nt.title)}</text>\n`;
  }

  for (const st of steps) {
    const x1 = xs[st.from];
    const x2 = xs[st.to];
    const y = st.y;
    b += pathArrow([[x1, y], [x2, y]], {
      style: st.style || 'primary',
      label: st.label,
      lx: (x1 + x2) / 2,
      ly: y - 12,
    });
  }

  b += legendBar(712, [
    { type: 'line', color: C.primary, label: 'Yêu cầu / Phản hồi đồng bộ' },
    { type: 'line', color: C.fallback, dash: '6,4', label: 'Đường dự phòng khi lỗi / bị chặn' },
    { type: 'line', color: C.async, dash: '3,4', label: 'Ghi bất đồng bộ (Học liên tục)' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, dash: '5,3', label: 'Vùng Guardrails / An toàn' },
  ]);

  return svgDoc(title, subtitle, b);
}

// =========================================================================
// H10 — Sequence UC1
// =========================================================================
function buildH10() {
  const lifelines = [
    { title: 'Người dùng', sub: 'Bà Trung / Người thân', color: C.clientBorder, fill: C.clientFill },
    { title: 'Frontend SPA', sub: 'CapturePage.jsx', color: C.clientBorder, fill: '#FFFFFF' },
    { title: 'Backend FastAPI', sub: 'meals.py / services', color: C.beBorder, fill: C.beFill },
    { title: 'Vision Pipeline', sub: 'YOLO11m+FoodCNNv2', color: C.aiBorder, fill: C.aiFill },
    { title: 'MySQL + KB', sub: '23 bảng · 335 món', color: C.dataBorder, fill: C.dataFill },
    { title: 'LLM + Guardrails', sub: 'Groq/Gemini/Local', color: C.extBorder, fill: C.extFill },
  ];
  const notes = [
    { x: 460, y: 196, w: 300, h: 82, fill: '#FFFBEB', border: C.fallback, dash: '6,4', color: C.aiTitle, title: 'Suy luận & Dự phòng Vision' },
    { x: 460, y: 454, w: 700, h: 162, fill: '#FEF2F2', border: C.blocked, dash: '6,4', color: C.blocked, title: 'Luồng Phân tích & Lời khuyên có Guardrails 6 luật (Chống ảo giác)' },
  ];
  const steps = [
    { from: 0, to: 1, y: 158, label: '1. Chọn 1–5 ảnh (≤3MiB/ảnh) & thành viên' },
    { from: 1, to: 2, y: 186, label: '2. POST /meals/analyze (multipart)' },
    { from: 2, to: 3, y: 242, label: '3. Magic-bytes → Predict' },
    { from: 3, to: 2, y: 270, style: 'fallback', label: '3b. HTTP lỗi → Fallback CPU / Thủ công' },
    { from: 2, to: 4, y: 298, label: '4. Lưu MEAL (draft) + image_digests + recognition' },
    { from: 2, to: 1, y: 326, label: '5. Trả BBox + ứng viên món + gram ước lượng' },
    { from: 0, to: 1, y: 358, label: '6. Chọn biến thể, sửa gram (hoặc khoanh vùng)' },
    { from: 1, to: 2, y: 386, label: '7. POST /items | PATCH | POST /items/region' },
    { from: 2, to: 4, y: 414, style: 'async', label: '7b. Lưu MEAL_ITEM + Revision + CL Queue (nếu bật)' },
    { from: 1, to: 2, y: 444, label: '8. GET /nutrition (11 chỉ số, giữ None) → POST /explain' },
    { from: 2, to: 4, y: 500, label: '9. Truy xuất RAG IDF (55 chunks) + 12 HEALTH_RULE' },
    { from: 2, to: 5, y: 534, label: '10. Lọc 31 PII → Groq 120b (→20b→Gemini→Local)' },
    { from: 5, to: 2, y: 568, label: '11. Kiểm duyệt 6 luật Guardrails (±2%, không kê đơn)' },
    { from: 2, to: 1, y: 604, style: 'fallback', label: '12. Trả clinicalOverview + LLM (hoặc Template KB)' },
    { from: 0, to: 1, y: 644, label: '13. Bấm "Ghi nhận bữa ăn vào nhật ký"' },
    { from: 1, to: 2, y: 672, label: '14. POST /meals/{id}/confirm → khóa bản ghi MySQL' },
  ];
  saveDiagram('H10_sequence_uc1_meal.svg', buildSequence(
    'Hình 10: Sơ đồ Trình tự UC1 — Phân tích Ảnh Bữa ăn, Hiệu chỉnh & Giải thích Y khoa',
    'Từ tải 1–5 ảnh đến xác nhận khẩu phần Human-in-the-Loop, tính dinh dưỡng, giải thích RAG+LLM+Guardrails và lưu nhật ký',
    lifelines, steps, notes
  ));
}

// =========================================================================
// H11 — Sequence UC2
// =========================================================================
function buildH11() {
  const lifelines = [
    { title: 'Người dùng', sub: 'Người chăm sóc', color: C.clientBorder, fill: C.clientFill },
    { title: 'Frontend SPA', sub: 'Menu & Household', color: C.clientBorder, fill: '#FFFFFF' },
    { title: 'Backend Router', sub: 'menu_plans.py', color: C.beBorder, fill: C.beFill },
    { title: 'Recommender', sub: 'Menu / HH Service', color: C.aiBorder, fill: C.aiFill },
    { title: 'MySQL + KB', sub: 'Rules · 335 món', color: C.dataBorder, fill: C.dataFill },
    { title: 'LLM Picker', sub: 'Groq / Fallback', color: C.extBorder, fill: C.extFill },
  ];
  const notes = [
    { x: 26, y: 140, w: 1148, h: 300, fill: '#F0FDF4', border: C.beBorder, dash: '6,4', color: C.beTitle, title: 'Luồng A: Thực đơn Cá nhân 1 Ngày (Khóa món · Đổi món · Sinh lại · Hoàn tác · Xuất PDF)' },
    { x: 26, y: 452, w: 1148, h: 236, fill: '#FFF7ED', border: C.aiBorder, dash: '6,4', color: C.aiTitle, title: 'Luồng B: Bữa ăn Hộ Gia Đình ("Hôm nay ăn gì?" — Mâm chung / Tách riêng)' },
  ];
  const steps = [
    { from: 0, to: 1, y: 192, label: '1. Chọn thành viên, ngày, mục tiêu kcal' },
    { from: 1, to: 2, y: 222, label: '2. POST /menu-plans/draft (days=1)' },
    { from: 2, to: 3, y: 252, label: '3. Kiểm tra consent store_health_profile → Lọc cứng' },
    { from: 3, to: 4, y: 282, label: '4. Đọc 326 DISH + 12 HEALTH_RULE + dị nguyên' },
    { from: 3, to: 1, y: 312, label: '5. Quay lui + điểm mềm → Bản nháp 3 bữa (≤0,2s)' },
    { from: 0, to: 2, y: 344, label: '6. Đổi món (/alternatives, PATCH) · Khóa (/lock) · Sinh lại · Undo' },
    { from: 1, to: 2, y: 376, label: '7. POST /menu-plans/confirm → Lưu MENU_PLAN & MENU_ITEM' },
    { from: 1, to: 2, y: 410, label: '8. GET /export?format=pdf&fontScale=large → Kiểm tra hợp lệ → Tải PDF' },
    { from: 0, to: 1, y: 506, label: '9. Chọn nhiều thành viên, buổi ăn & khẩu vị' },
    { from: 1, to: 3, y: 536, label: '10. POST /menu-plans/suggest-meal (seenDishes ≤24)' },
    { from: 3, to: 4, y: 566, label: '11. Lọc chéo dị nguyên → Giao tập món (shared / individual)' },
    { from: 3, to: 5, y: 598, label: '12. Gửi tối đa 4 phương án A..D → LLM chọn tối ưu' },
    { from: 5, to: 3, y: 630, style: 'fallback', label: '12b. Nếu LLM lỗi → Fallback options[0] (template)' },
    { from: 3, to: 1, y: 662, label: '13. Hiển thị khẩu phần riêng từng người · 1-click Lưu Nhật ký' },
  ];
  saveDiagram('H11_sequence_uc2_menu.svg', buildSequence(
    'Hình 11: Sơ đồ Trình tự UC2 — Sinh Thực đơn 1 Ngày & Gợi Ý Bữa Ăn Hộ Gia Đình',
    'Minh họa quy trình sinh thực đơn 1 ngày, vòng lặp tương tác khóa/đổi/hoàn tác/PDF và cơ chế mâm chung hộ gia đình',
    lifelines, steps, notes
  ));
}

// =========================================================================
// H12 — QA & Testing Architecture
// =========================================================================
function buildH12() {
  let b = '';
  b += layerBox(18, 72, 412, 622, 'Kiến trúc Kiểm thử 5 Tầng (32 Ô trong registry.py)', C.beFill, C.beBorder, C.beTitle);
  b += compBox(34, 112, 380, 92, 'Tầng 1 — Data & KB QA (5 ô)', [
    'kb_validate · vietfood_schema · kb_integrity_sha256',
    'allergen_invariants · nutrient_invariants (None ≠ 0)',
  ], { border: C.dataBorder, accentBar: C.dataBorder });
  b += compBox(34, 218, 380, 108, 'Tầng 2 — Unit, Rules, Guardrails & Lint (10 ô)', [
    'vision_contract · class_to_kb_mapping · clinical_index',
    'llm_guardrails · medical_advice_scope · nutrition_math',
    'allergen_leakage · household_meal · ruff · llm_live_smoke*',
  ], { border: C.beBorder, accentBar: C.beBorder, subSize: 12.8 });
  b += compBox(34, 340, 380, 92, 'Tầng 3 — Contract, Proxy & Build (7 ô)', [
    'ai_contract_ci (56) · vision_http_providers · api_contracts',
    'upload_security · proxy_security (26) · fe_unit (52) · fe_build',
  ], { border: C.clientBorder, accentBar: C.clientBorder, subSize: 12.6 });
  b += compBox(34, 446, 380, 108, 'Tầng 4 — MySQL Dùng một lần & Browser (8 ô)', [
    'vision_local_yolo · continuous_learning · menu_plans',
    'auth_consent · mysql_migration · backend_mysql (321)',
    'meal_flow_api · e2e_browser (Playwright 28 ca)',
  ], { border: C.aiBorder, accentBar: C.aiBorder });
  b += compBox(34, 568, 380, 108, 'Tầng 5 — Full-Stack Live E2E & Docker Linux (2 ô)', [
    'e2e_live (Playwright + VietFood + Groq + MySQL tạm: 6/6)',
    'linux_image (Docker API UID 10001 + MySQL 8.4 + readiness)',
  ], { border: C.extBorder, accentBar: C.extBorder, subSize: 12.6 });

  b += layerBox(454, 72, 376, 622, 'Testing Console', C.qaFill, C.qaBorder, C.qaTitle, false, ':8000/internal/testing/ui');
  b += compBox(472, 114, 340, 114, 'Cổng Kiểm soát Truy cập QA', [
    'Mặc định TẮT (TESTING_CONSOLE_ENABLED=false)',
    'Xác thực Basic qa:<token> / Bearer (43–256 ký tự)',
    'Same-Origin · POST cần X-NutriPlan-Testing: 1',
    'CSP strict · Omitted từ OpenAPI schema',
  ], { border: C.blocked, fill: '#FEF2F2', accentBar: C.blocked, subSize: 12.8 });

  b += compBox(472, 246, 340, 108, 'Bộ điều phối & Thực thi (runner / execution)', [
    'Single-worker executor · 6 nhóm · 9 luồng',
    'SSE live stream (/runs/{id}/stream)',
    'Phân loại L1 (Mã) / L2 (Cấu hình) / L3 (Ngoài)',
    'Hủy cây tiến trình · Xóa stdout/secret thô',
  ], { border: C.qaBorder, titleSize: 14, subSize: 12.8 });

  b += compBox(472, 372, 340, 120, '6 Cổng Release Gate (evidence.py)', [
    '① Data (kb_validate) · ② Static (ruff_backend)',
    '③ AI (ai_contract_ci) · ④ FE (proxy+unit+build)',
    '⑤ MySQL (migration + backend_mysql)',
    '⑥ Safety (llm_guardrails + allergen_leakage)',
  ], { border: C.beBorder, fill: '#F0FDF4', subSize: 12.8 });

  b += cylinder(472, 512, 340, 74, 'SQLite QA History (history.sqlite3)', [
    'Lưu tối đa 30 lượt gần nhất · 1 lượt chạy đồng thời',
  ], { titleSize: 14 });

  b += compBox(472, 602, 340, 76, 'Ranh giới Cấm Tuyệt Đối với Frontend', [
    '✕ Vite proxy & Vercel api-proxy trả 404',
    '✕ 0 tham chiếu /internal/testing trong frontend/src',
  ], { border: C.blocked, fill: '#FEF2F2', titleColor: C.blocked });

  b += layerBox(854, 72, 328, 304, 'GitHub Actions CI (ci.yml)', C.clientFill, C.clientBorder, C.clientTitle);
  b += compBox(872, 112, 292, 74, 'Job 1: frontend (Node 22)', [
    'npm test · vite build · Playwright E2E',
  ], { border: C.clientBorder });
  b += compBox(872, 200, 292, 74, 'Job 2: backend (Py 3.12 + MySQL 8.4)', [
    'Account upgrade · schema ×2 · pytest BE + AI',
  ], { border: C.beBorder, titleSize: 13.8, subSize: 12.6 });
  b += compBox(872, 288, 292, 74, 'Job 3: linux-image (Docker)', [
    'Build API · Staging gate · Readiness UP/DOWN',
  ], { border: C.aiBorder, subSize: 12.6 });

  b += layerBox(854, 392, 328, 302, 'Benchmarks Độc Lập (benchmarks/)', C.aiFill, C.aiBorder, C.aiTitle);
  b += compBox(872, 432, 292, 114, 'run_benchmarks.py (T1–T6)', [
    'Append-only CSV (t1_t2..t6_*.csv)',
    'T4: 100/100 · T5: P95 52,5–166,4 ms',
    'T6 HTTP: P95 2,57 s (LLM thật 2,72 s)',
    'T1/T2: Chưa đo (thiếu held-out / cân thật)',
  ], { border: C.aiBorder, subSize: 12.6 });
  b += compBox(872, 562, 292, 114, 'Chấm Chuyên gia & Usability', [
    'T3: t3_expert_review_template.csv (30 ca)',
    'score_t3_expert.py (Chờ chuyên gia thật)',
    'Proxy KB 30/30 ≠ Chuyên gia',
    'Usability SUS/NASA-TLX: Chưa đo',
  ], { border: C.planBorder, fill: C.planFill, dashed: true, subSize: 12.6 });

  b += pathArrow([[430, 300], [472, 300]], { bidirectional: true });
  b += pathArrow([[642, 354], [642, 372]]);
  b += pathArrow([[642, 492], [642, 512]]);
  b += pathArrow([[830, 226], [854, 226]], { style: 'async' });

  b += legendBar(712, [
    { type: 'box', fill: '#F0FDF4', color: C.beBorder, label: '31/31 ô tự động Đạt (2026-12-16) · *1 ô thủ công llm_live_smoke' },
    { type: 'box', fill: '#FEF2F2', color: C.blocked, label: 'Cách ly hoàn toàn khỏi FE' },
    { type: 'box', fill: C.planFill, color: C.planBorder, dash: '5,3', label: 'Chờ đo thực nghiệm / chuyên gia' },
  ]);

  saveDiagram('H12_qa_testing_architecture.svg', svgDoc(
    'Hình 12: Kiến trúc Đảm bảo Chất lượng 5 Tầng, Testing Console Nội bộ, CI & Benchmarks',
    '32 ô kiểm thử (31 tự động + 1 thủ công) cô lập tại backend, 6 cổng Release Gate, 3 job CI và bộ benchmark T1–T6 độc lập',
    b
  ));
}

buildH01();
buildH02();
buildH03();
buildH04();
buildH05();
buildH06();
buildH07();
buildH08();
buildH09();
buildH10();
buildH11();
buildH12();

console.log('Regenerated all 12 polished SVG diagrams.');

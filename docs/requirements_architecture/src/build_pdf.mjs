import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';
import {
  DOC_META,
  DESIGN_PRINCIPLES,
  SCOPE_GROUPS,
  USE_CASES,
  FR_GROUPS,
  NFR_GROUPS,
  DEVIATIONS,
  DIAGRAMS_META,
} from './content_data.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '../../..');
const BASE_DIR = path.resolve(__dirname, '..');
const DIAG_DIR = path.join(BASE_DIR, 'diagrams/out');
const INV_DIR = path.join(BASE_DIR, 'inventory');
const HTML_PATH = path.join(__dirname, 'document.html');
const PDF_PATH = path.join(BASE_DIR, 'NutriPlan_Requirements_Architecture.pdf');

const require = createRequire(path.join(REPO_ROOT, 'frontend/package.json'));
const { chromium } = require('playwright');

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function readCsv(filePath) {
  const raw = fs.readFileSync(filePath, 'utf8').trim();
  const lines = raw.split(/\r?\n/);
  const parseLine = (line) => {
    const out = [];
    let cur = '';
    let inQ = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') {
        if (inQ && line[i + 1] === '"') { cur += '"'; i++; }
        else inQ = !inQ;
      } else if (ch === ',' && !inQ) {
        out.push(cur); cur = '';
      } else {
        cur += ch;
      }
    }
    out.push(cur);
    return out;
  };
  const header = parseLine(lines[0]);
  return { header, rows: lines.slice(1).map(parseLine) };
}

function statusBadge(text) {
  const t = String(text || '');
  let cls = 'badge-gray';
  if (/Đã hiện thực|ĐẠT|ĐÃ XÁC MINH — ĐẠT|ĐÃ ĐO — ĐẠT/i.test(t) && !/Một phần|KHÔNG ĐẠT|LƯU Ý|GIỚI HẠN/i.test(t)) {
    cls = 'badge-green';
  } else if (/Một phần|MỘT PHẦN|LƯU Ý|GIỚI HẠN|PHÙ HỢP MVP|BE only/i.test(t)) {
    cls = 'badge-amber';
  } else if (/CHƯA ĐO|Kế hoạch|Chưa có/i.test(t)) {
    cls = 'badge-blue';
  }
  if (/KHÔNG ĐẠT/i.test(t)) cls = 'badge-red';
  return `<span class="badge ${cls}">${esc(t)}</span>`;
}

function formatNfrStatusCell(raw) {
  const s = String(raw || '').trim();
  const rules = [
    { re: /^ĐÃ ĐO — ĐẠT ĐỘ TRỄ,\s*LƯU Ý FALLBACK(?:\s*\([^)]*\))?:\s*/i, badge: 'ĐÃ ĐO — ĐẠT (Lưu ý Fallback)', cls: 'badge-amber', keepDate: true },
    { re: /^ĐÃ ĐO — ĐẠT\s*(\([^)]*\))?\s*[:.]?\s*/i, badge: 'ĐÃ ĐO — ĐẠT', cls: 'badge-green', keepParen: true },
    { re: /^ĐÃ XÁC MINH — PHÙ HỢP MVP:\s*/i, badge: 'PHÙ HỢP MVP', cls: 'badge-amber' },
    { re: /^ĐÃ XÁC MINH — GIỚI HẠN GÓI MIỄN PHÍ:\s*/i, badge: 'GIỚI HẠN GÓI MIỄN PHÍ', cls: 'badge-amber' },
    { re: /^ĐÃ XÁC MINH — ĐẠT\s*[:.]?\s*/i, badge: 'ĐÃ XÁC MINH — ĐẠT', cls: 'badge-green' },
    { re: /^ĐÃ XÁC MINH trên Chromium/i, badge: 'MỘT PHẦN (Chromium)', cls: 'badge-amber', keepFull: true },
    { re: /^MỘT PHẦN:\s*/i, badge: 'MỘT PHẦN', cls: 'badge-amber' },
    { re: /^CHƯA ĐO\s*—\s*/i, badge: 'CHƯA ĐO', cls: 'badge-blue' },
    { re: /^CHƯA ĐO\b/i, badge: /KHÔNG ĐẠT/i.test(s) ? 'CHƯA ĐO · Proxy KHÔNG ĐẠT' : 'CHƯA ĐO', cls: /KHÔNG ĐẠT/i.test(s) ? 'badge-red' : 'badge-blue', keepFull: true },
  ];
  for (const rule of rules) {
    const m = s.match(rule.re);
    if (m) {
      let detail = rule.keepFull ? s : s.slice(m[0].length).trim();
      if (rule.keepParen && m[1]) {
        detail = detail ? `${m[1]} ${detail}` : m[1];
      }
      if (rule.keepDate) {
        const dm = s.match(/\(\d{2}\/\d{2}\/\d{4}\)/);
        if (dm) detail = `${dm[0]} ${detail}`;
      }
      const badgeHtml = `<span class="badge ${rule.cls}">${esc(rule.badge)}</span>`;
      return detail ? `${badgeHtml}<div class="mt-2">${esc(detail)}</div>` : badgeHtml;
    }
  }
  return `${statusBadge(s.slice(0, 32))}<div class="mt-2">${esc(s)}</div>`;
}

function moscowBadge(m) {
  const map = { Must: 'badge-red', Should: 'badge-amber', Could: 'badge-blue' };
  return `<span class="badge ${map[m] || 'badge-gray'}">${esc(m)}</span>`;
}

const TOC_ITEMS = [
  { id: 'sec-1', level: 1, title: '1. Giới thiệu, Phạm vi Tài liệu & Quy ước' },
  { id: 'sec-2', level: 1, title: '2. Bối cảnh, Người dùng Mục tiêu & Tác nhân' },
  { id: 'sec-3', level: 1, title: '3. Phạm vi Hệ thống: In-scope / Out-of-scope' },
  { id: 'sec-4', level: 1, title: '4. Các Nguyên tắc Thiết kế Quan trọng (HCI & Kiến trúc Hệ thống)' },
  { id: 'sec-5', level: 1, title: '5. Yêu cầu Chức năng (Functional Requirements — FR)' },
  { id: 'sec-6', level: 1, title: '6. Yêu cầu Phi chức năng (Non-Functional Requirements — NFR)' },
  { id: 'sec-7', level: 1, title: '7. Kiến trúc Hệ thống NutriPlan (Suy ra từ Mã nguồn)' },
  { id: 'sec-8', level: 1, title: '8. Ma trận Truy vết Yêu cầu – Kiến trúc – Mã nguồn – Kiểm thử' },
  { id: 'sec-9', level: 1, title: '9. Đối chiếu Độ lệch giữa Kế hoạch và Hiện trạng' },
  { id: 'sec-10', level: 1, title: '10. Giả định, Rủi ro, Vấn đề Mở & Đối chiếu Đề bài BTL' },
  { id: 'sec-app', level: 1, title: 'Phụ lục A–C: Tóm tắt Kiểm kê Kỹ thuật, Thuật ngữ & Nguồn tài liệu' },
];

const TABLE_ITEMS = [
  { id: 'tbl-1', title: 'Bảng 1: Mục tiêu kỹ thuật hiện hành làm cơ sở cho NFR (T1–T6 & Usability)' },
  { id: 'tbl-2', title: 'Bảng 2: Tác nhân, nhu cầu và kịch bản sử dụng hệ thống NutriPlan' },
  { id: 'tbl-3', title: 'Bảng 3: Phân nhóm phạm vi hệ thống (4 nhóm In-scope / Out-of-scope / Mở rộng)' },
  { id: 'tbl-4', title: 'Bảng 4: Tổng hợp 11 Nguyên tắc Thiết kế Quan trọng (P1–P11) & Đánh đổi kỹ thuật' },
  { id: 'tbl-5', title: 'Bảng 5: Danh mục Use Case tổng quát (UC-01 đến UC-09)' },
  { id: 'tbl-6', title: 'Bảng 6: Đặc tả chi tiết 56 Yêu cầu Chức năng (FR) theo 9 phân hệ' },
  { id: 'tbl-7', title: 'Bảng 7: Đặc tả 51 Yêu cầu Phi chức năng (NFR) theo chuẩn ISO/IEC 25010 (12 nhóm)' },
  { id: 'tbl-8', title: 'Bảng 8: Ma trận Truy vết (Yêu cầu gốc → Nguyên tắc → FR/NFR → Kiến trúc → Code → Test)' },
  { id: 'tbl-9', title: 'Bảng 9: Bảng đối chiếu 11 độ lệch trọng yếu giữa Kế hoạch và Hiện trạng' },
  { id: 'tbl-10', title: 'Bảng 10: Danh mục công việc cần người dùng / chuyên gia thực hiện và rủi ro mở' },
  { id: 'tbl-11', title: 'Bảng 11: Tóm tắt kiểm kê 79 Endpoint API (15 Routers), 23 Bảng MySQL & Biến môi trường' },
];

function renderHtml(pageMap = {}) {
  const pg = (id) => (pageMap[id] ? String(pageMap[id]) : '—');
  const endpointsCsv = readCsv(path.join(INV_DIR, 'endpoints_inventory.csv'));
  const tablesCsv = readCsv(path.join(INV_DIR, 'tables_inventory.csv'));
  const envCsv = readCsv(path.join(INV_DIR, 'env_vars_inventory.csv'));
  const traceCsv = readCsv(path.join(INV_DIR, 'fr_nfr_traceability.csv'));

  const totalFr = FR_GROUPS.reduce((acc, g) => acc + g.rows.length, 0);
  const totalNfr = NFR_GROUPS.reduce((acc, g) => acc + g.rows.length, 0);

  // Build SVG diagram sections (each on its own clean landscape page)
  const diagramPagesHtml = DIAGRAMS_META.map((d, idx) => {
    const svgRaw = fs.readFileSync(path.join(DIAG_DIR, d.file), 'utf8')
      .replace(/<\?xml[^>]*\?>\s*/i, '');
    const subIntro = idx === 0
      ? `<div class="arch-intro"><strong>7.1 Kiến trúc Tổng thể (H2 — trình bày trước để định khung toàn hệ thống):</strong> NutriPlan được hiện thực theo mô hình <em>Modular Monolith</em> trên FastAPI (không phải Microservices tách rời từng nghiệp vụ), kết nối với React SPA thông qua lớp Proxy bảo mật, sử dụng MySQL 8.4 + tệp VietFood KB và tách dịch vụ Vision/LLM có cơ chế dự phòng đa tầng. Các hộp trong Hình 2 dẫn trực tiếp tới chi tiết ở Hình 1 và Hình 3–12.</div>`
      : '';
    return `
      <section class="landscape-page diagram-page" id="${d.id}">
        ${idx === 0 ? `<h1 id="sec-7" class="sec-h1 compact-h1">7. Kiến trúc Hệ thống NutriPlan (Suy ra từ Mã nguồn)</h1>` : ''}
        ${subIntro}
        <div class="svg-wrap">${svgRaw}</div>
        <p class="fig-caption">${esc(d.caption)}</p>
      </section>
    `;
  }).join('\n');

  // Build Scope Tables
  const scopeHtml = SCOPE_GROUPS.map((grp) => `
    <h3>${esc(grp.title)}</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th style="width:20%">Hạng mục</th>
          <th style="width:45%">Mô tả &amp; Lý do / Cách xử lý</th>
          <th style="width:15%">Nguồn</th>
          <th style="width:20%">Bằng chứng / Ghi chú</th>
        </tr>
      </thead>
      <tbody>
        ${grp.rows.map((r) => `
          <tr>
            <td><strong>${esc(r[0])}</strong></td>
            <td>${esc(r[1])}</td>
            <td>${esc(r[2])}</td>
            <td class="mono">${esc(r[3])}</td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `).join('\n');

  // Build Design Principles Table
  const principlesHtml = `
    <table class="data-table">
      <thead>
        <tr>
          <th style="width:6%">Mã</th>
          <th style="width:13%">Trụ cột</th>
          <th style="width:19%">Tên nguyên tắc</th>
          <th style="width:26%">Quy tắc &amp; Cách hiện thực trong NutriPlan</th>
          <th style="width:18%">Bằng chứng mã nguồn</th>
          <th style="width:18%">Đánh đổi thiết kế (Trade-off)</th>
        </tr>
      </thead>
      <tbody>
        ${DESIGN_PRINCIPLES.map((p) => `
          <tr>
            <td class="center"><strong>${esc(p.id)}</strong></td>
            <td>${esc(p.group)}</td>
            <td><strong>${esc(p.name)}</strong></td>
            <td>${esc(p.rule)}</td>
            <td class="mono">${esc(p.evidence)}</td>
            <td>${esc(p.tradeoff)}</td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `;

  // Build FR Tables (landscape for crisp >=8.5pt readability)
  const frHtml = FR_GROUPS.map((g) => `
    <h3 class="sub-h3">${esc(g.title)}</h3>
    <table class="data-table fr-table">
      <thead>
        <tr>
          <th style="width:8%">Mã FR</th>
          <th style="width:12%">Tên yêu cầu</th>
          <th style="width:21%">Mô tả (kiểm chứng được)</th>
          <th style="width:9%">Tác nhân</th>
          <th style="width:6%">Ưu tiên</th>
          <th style="width:19%">Tiêu chí chấp nhận (AC)</th>
          <th style="width:7%">Nguồn</th>
          <th style="width:8%">Trạng thái</th>
          <th style="width:10%">Bằng chứng</th>
        </tr>
      </thead>
      <tbody>
        ${g.rows.map((r) => `
          <tr>
            <td class="mono center"><strong>${esc(r[0])}</strong></td>
            <td><strong>${esc(r[1])}</strong></td>
            <td>${esc(r[2])}</td>
            <td>${esc(r[3])}</td>
            <td class="center">${moscowBadge(r[4])}</td>
            <td>${esc(r[5])}</td>
            <td>${esc(r[6])}</td>
            <td class="center">${statusBadge(r[7])}</td>
            <td class="mono">${esc(r[8])}</td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `).join('\n');

  // Build NFR Tables (landscape)
  const nfrHtml = NFR_GROUPS.map((g) => `
    <h3 class="sub-h3">${esc(g.title)}</h3>
    <table class="data-table nfr-table">
      <thead>
        <tr>
          <th style="width:9%">Mã NFR</th>
          <th style="width:14%">Mô tả</th>
          <th style="width:17%">Chỉ số &amp; Ngưỡng</th>
          <th style="width:18%">Cách đo (phương pháp, công cụ)</th>
          <th style="width:9%">Nguồn</th>
          <th style="width:21%">Hiện trạng (Trung thực)</th>
          <th style="width:12%">Bằng chứng</th>
        </tr>
      </thead>
      <tbody>
        ${g.rows.map((r) => `
          <tr>
            <td class="mono center"><strong>${esc(r[0])}</strong></td>
            <td><strong>${esc(r[1])}</strong></td>
            <td>${esc(r[2])}</td>
            <td>${esc(r[3])}</td>
            <td>${esc(r[4])}</td>
            <td>${formatNfrStatusCell(r[5])}</td>
            <td class="mono">${esc(r[6])}</td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `).join('\n');

  // Group endpoints summary for Appendix A (keep concise, grouped by router category)
  const epByGroup = new Map();
  for (const r of endpointsCsv.rows) {
    const grp = r[0];
    if (!epByGroup.has(grp)) epByGroup.set(grp, []);
    epByGroup.get(grp).push(r);
  }
  const epSummaryRows = [...epByGroup.entries()].map(([grp, list]) => {
    const sample = list.map((x) => `${x[1]} ${x[2]}`).join(' · ');
    const auths = [...new Set(list.map((x) => x[3]))].slice(0, 3).join('; ');
    const files = [...new Set(list.map((x) => x[5].split(':')[0]))].join(', ');
    return `<tr><td><strong>${esc(grp)}</strong></td><td class="center">${list.length}</td><td class="mono">${esc(sample)}</td><td>${esc(auths)}</td><td class="mono">${esc(files)}</td></tr>`;
  }).join('');

  // Group env vars by component (NAMES ONLY)
  const envByComp = new Map();
  for (const r of envCsv.rows) {
    if (!envByComp.has(r[0])) envByComp.set(r[0], []);
    envByComp.get(r[0]).push(r);
  }
  const envSummaryRows = [...envByComp.entries()].map(([comp, list]) => {
    const names = list.map((x) => (x[2].startsWith('Yes') ? `${x[1]}*` : x[1])).join(', ');
    return `<tr><td><strong>${esc(comp)}</strong></td><td class="center">${list.length}</td><td class="mono">${esc(names)}</td></tr>`;
  }).join('');

  return `<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<title>${esc(DOC_META.docType)} — ${esc(DOC_META.internalName)}</title>
<style>
  @page {
    size: A4 portrait;
    margin: 18mm 14mm 17mm 14mm;
    @top-left {
      content: "NutriPlan — Yêu cầu, Nguyên tắc Thiết kế & Kiến trúc Hệ thống";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 3pt;
      margin-bottom: 4pt;
    }
    @top-right {
      content: "INT2041_1 – Nhóm 10";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 700;
      color: #1B3B6F;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 3pt;
      margin-bottom: 4pt;
    }
    @bottom-left {
      content: "ĐHQGHN – Trường ĐH Công nghệ · BTL Tương tác Người – Máy";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8pt;
      color: #64748B;
      border-top: 0.5pt solid #CBD5E1;
      padding-top: 3pt;
    }
    @bottom-right {
      content: "Trang " counter(page) " / " counter(pages);
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 600;
      color: #1B3B6F;
      border-top: 0.5pt solid #CBD5E1;
      padding-top: 3pt;
    }
  }

  @page :first {
    margin: 12mm;
    @top-left { content: none; border: none; }
    @top-right { content: none; border: none; }
    @bottom-left { content: none; border: none; }
    @bottom-right { content: none; border: none; }
  }

  @page landscape {
    size: A4 landscape;
    margin: 14mm 11mm 14mm 11mm;
    @top-left {
      content: "NutriPlan — Yêu cầu, Nguyên tắc Thiết kế & Kiến trúc Hệ thống";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8pt;
      color: #64748B;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 3pt;
    }
    @top-right {
      content: "INT2041_1 – Nhóm 10";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 700;
      color: #1B3B6F;
      border-bottom: 0.5pt solid #CBD5E1;
      padding-bottom: 3pt;
    }
    @bottom-left {
      content: "ĐHQGHN – Trường ĐH Công nghệ · Tài liệu đối chiếu mã nguồn (Commit 986a59f)";
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8pt;
      color: #64748B;
      border-top: 0.5pt solid #CBD5E1;
      padding-top: 3pt;
    }
    @bottom-right {
      content: "Trang " counter(page) " / " counter(pages);
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 8.5pt;
      font-weight: 600;
      color: #1B3B6F;
      border-top: 0.5pt solid #CBD5E1;
      padding-top: 3pt;
    }
  }

  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    font-family: 'Segoe UI', 'Arial', 'Tahoma', sans-serif;
    font-size: 9.8pt;
    line-height: 1.48;
    color: #1E293B;
    background: #FFFFFF;
  }

  /* Cover Page (UET-VNU academic border style matching Bao_cao_tien_do.pdf) */
  .cover-page {
    height: 271mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    border: 3pt solid #1B3B6F;
    padding: 4mm;
    page-break-after: always;
  }
  .cover-inner {
    height: 100%;
    border: 1pt solid #1B3B6F;
    padding: 16mm 14mm 14mm 14mm;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    text-align: center;
  }
  .cover-uni {
    font-size: 13.5pt;
    font-weight: 700;
    color: #1B3B6F;
    letter-spacing: 0.4pt;
    line-height: 1.45;
  }
  .cover-emblem {
    margin: 8mm auto 6mm auto;
    width: 82px;
    height: 82px;
    border-radius: 50%;
    background: linear-gradient(135deg, #1B3B6F 0%, #2B6CB0 100%);
    color: #FFFFFF;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    border: 3px solid #D6E4F0;
    box-shadow: 0 3px 10px rgba(27,59,111,0.18);
  }
  .cover-emblem span:first-child { font-size: 16pt; letter-spacing: 1pt; }
  .cover-emblem span:last-child { font-size: 7.5pt; opacity: 0.9; }
  .cover-doc-type {
    font-size: 14.5pt;
    font-weight: 700;
    color: #1B3B6F;
    margin-top: 2mm;
  }
  .cover-course {
    font-size: 11.5pt;
    font-weight: 700;
    color: #334155;
    margin-top: 2mm;
  }
  .cover-title-box {
    margin: 7mm 0;
    padding: 7mm 8mm;
    background: #F4F8FC;
    border: 1.2pt solid #1B3B6F;
    border-radius: 5px;
  }
  .cover-title-label {
    font-size: 9.5pt;
    font-weight: 700;
    color: #475569;
    letter-spacing: 1pt;
    margin-bottom: 3mm;
  }
  .cover-title-vi {
    font-size: 14.5pt;
    font-weight: 700;
    color: #1B3B6F;
    line-height: 1.4;
    margin-bottom: 3mm;
  }
  .cover-title-en {
    font-size: 11pt;
    font-style: italic;
    color: #334155;
    line-height: 1.38;
  }
  .cover-internal {
    margin-top: 3mm;
    display: inline-block;
    padding: 2px 12px;
    border-radius: 999px;
    background: #1B3B6F;
    color: #FFFFFF;
    font-size: 9.5pt;
    font-weight: 600;
  }
  .cover-members {
    margin: 5mm auto 0 auto;
    width: 78%;
    border-collapse: collapse;
    font-size: 10.5pt;
  }
  .cover-members th {
    background: #1B3B6F;
    color: #FFFFFF;
    padding: 5px 10px;
    text-align: left;
    font-size: 9.5pt;
  }
  .cover-members td {
    padding: 5px 10px;
    border-bottom: 0.7pt solid #CBD5E1;
    text-align: left;
  }
  .cover-meta {
    margin-top: 8mm;
    font-size: 9.2pt;
    color: #475569;
  }
  .cover-date {
    font-size: 11pt;
    font-style: italic;
    font-weight: 600;
    color: #1B3B6F;
    margin-top: 4mm;
  }

  /* Headings & Sections */
  .portrait-section { page-break-before: always; }
  .landscape-page {
    page: landscape;
    page-break-before: always;
  }
  h1.sec-h1 {
    font-size: 15pt;
    font-weight: 700;
    color: #1B3B6F;
    border-bottom: 2pt solid #1B3B6F;
    padding-bottom: 3px;
    margin: 0 0 10px 0;
    page-break-after: avoid;
  }
  h1.compact-h1 {
    font-size: 13pt;
    margin-bottom: 5px;
  }
  h2 {
    font-size: 11.8pt;
    font-weight: 700;
    color: #1E4E8C;
    margin: 12px 0 6px 0;
    page-break-after: avoid;
  }
  h3, h3.sub-h3 {
    font-size: 10.2pt;
    font-weight: 700;
    color: #1B3B6F;
    margin: 10px 0 5px 0;
    page-break-after: avoid;
  }
  p { margin: 0 0 7px 0; text-align: justify; }
  ul, ol { margin: 4px 0 8px 18px; padding: 0; }
  li { margin-bottom: 3px; }

  /* TOC / LOF / LOT */
  .toc-section h1.sec-h1 { margin-bottom: 6px; font-size: 14pt; }
  .toc-section h2 { margin: 7px 0 3px 0; font-size: 10.6pt; }
  .toc-section .callout { margin: 6px 0 0 0; padding: 5.5px 9px; font-size: 8.4pt; line-height: 1.36; }
  .toc-list {
    list-style: none;
    margin: 2px 0 5px 0;
    padding: 0;
  }
  .toc-list li {
    display: flex;
    align-items: baseline;
    margin-bottom: 2px;
    font-size: 8.85pt;
    line-height: 1.3;
  }
  .toc-list a {
    color: #1E293B;
    text-decoration: none;
    flex: 0 1 auto;
  }
  .toc-list a strong { color: #1B3B6F; }
  .toc-dots {
    flex: 1 1 auto;
    border-bottom: 1px dotted #94A3B8;
    margin: 0 6px;
  }
  .toc-pg {
    font-weight: 700;
    color: #1B3B6F;
    min-width: 24px;
    text-align: right;
  }

  /* Callouts */
  .callout {
    background: #F4F8FC;
    border-left: 3.5pt solid #1B3B6F;
    padding: 7px 10px;
    margin: 8px 0 10px 0;
    border-radius: 0 5px 5px 0;
    font-size: 9.2pt;
    break-inside: avoid;
  }
  .callout-warn {
    background: #FFFBEB;
    border-left-color: #D97706;
  }
  .callout-danger {
    background: #FEF2F2;
    border-left-color: #DC2626;
  }
  .arch-intro {
    font-size: 8.8pt;
    background: #F4F8FC;
    border-left: 3pt solid #1B3B6F;
    padding: 4px 8px;
    margin-bottom: 4px;
    border-radius: 0 4px 4px 0;
  }

  /* Tables */
  table.data-table {
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 10px 0;
    font-size: 8.6pt;
    line-height: 1.36;
    table-layout: fixed;
  }
  table.fr-table, table.nfr-table {
    font-size: 8.5pt;
    line-height: 1.32;
  }
  table.data-table thead { display: table-header-group; }
  table.data-table tr { break-inside: avoid; }
  table.data-table th {
    background: #1B3B6F;
    color: #FFFFFF;
    font-weight: 700;
    padding: 5px 5px;
    border: 0.6pt solid #1B3B6F;
    text-align: left;
    vertical-align: middle;
  }
  table.data-table td {
    padding: 4.5px 5px;
    border: 0.6pt solid #CBD5E1;
    vertical-align: top;
    word-wrap: break-word;
    overflow-wrap: anywhere;
  }
  table.data-table tbody tr:nth-child(even) { background: #F8FAFC; }
  .center { text-align: center !important; }
  .mono { font-family: 'Consolas', 'Courier New', monospace; font-size: 7.9pt; color: #334155; }
  .mt-2 { margin-top: 3px; }
  .tbl-caption {
    font-size: 9pt;
    font-weight: 700;
    color: #1B3B6F;
    margin: 8px 0 3px 0;
    page-break-after: avoid;
  }

  /* Status Badges */
  .badge {
    display: inline-block;
    padding: 1.5px 5px;
    border-radius: 4px;
    font-size: 7.7pt;
    font-weight: 700;
    line-height: 1.2;
    white-space: normal;
  }
  .badge-green { background: #DCFCE7; color: #166534; border: 0.5pt solid #86EFAC; }
  .badge-amber { background: #FEF3C7; color: #92400E; border: 0.5pt solid #FCD34D; }
  .badge-blue  { background: #DBEAFE; color: #1E40AF; border: 0.5pt solid #93C5FD; }
  .badge-red   { background: #FEE2E2; color: #991B1B; border: 0.5pt solid #FCA5A5; }
  .badge-gray  { background: #F1F5F9; color: #334155; border: 0.5pt solid #CBD5E1; }

  /* Diagram pages */
  .diagram-page {
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
  }
  .svg-wrap {
    width: 100%;
    text-align: center;
    margin: 2px auto 4px auto;
  }
  .svg-wrap svg {
    width: 100%;
    height: auto;
    max-height: 158mm;
    display: block;
    margin: 0 auto;
    border: 0.6pt solid #E2E8F0;
    border-radius: 6px;
  }
  #fig-2 .svg-wrap svg {
    max-height: 138mm;
  }
  .fig-caption {
    font-size: 8.8pt;
    font-style: italic;
    color: #334155;
    text-align: center;
    margin: 4px 0 0 0;
  }

  /* Summary KPI Grid */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 8px 0 10px 0;
    break-inside: avoid;
  }
  .kpi-card {
    background: #F8FAFC;
    border: 0.8pt solid #CBD5E1;
    border-top: 2.5pt solid #1B3B6F;
    border-radius: 5px;
    padding: 7px 8px;
    text-align: center;
  }
  .kpi-val { font-size: 13.5pt; font-weight: 700; color: #1B3B6F; }
  .kpi-lbl { font-size: 8pt; color: #475569; margin-top: 2px; }
</style>
</head>
<body>

<!-- ===================== COVER PAGE ===================== -->
<section class="cover-page">
  <div class="cover-inner">
    <div>
      <div class="cover-uni">${esc(DOC_META.university)}<br/>${esc(DOC_META.school)}</div>
      <div class="cover-emblem"><span>UET</span><span>VNU-HANOI</span></div>
      <div class="cover-doc-type">${esc(DOC_META.docType)}</div>
      <div class="cover-course">${esc(DOC_META.course)}</div>
    </div>

    <div class="cover-title-box">
      <div class="cover-title-label">ĐỀ TÀI BÀI TẬP LỚN</div>
      <div class="cover-title-vi">${esc(DOC_META.titleVi)}</div>
      <div class="cover-title-en">${esc(DOC_META.titleEn)}</div>
      <div class="cover-internal">Tên hệ thống nội bộ: ${esc(DOC_META.internalName)} · ${esc(DOC_META.group)}</div>
    </div>

    <div>
      <div style="font-weight:700;color:#1B3B6F;font-size:10.5pt;margin-bottom:4px;">NHÓM THỰC HIỆN — NHÓM 10</div>
      <table class="cover-members">
        <thead>
          <tr><th style="width:12%">STT</th><th style="width:58%">Họ và tên</th><th style="width:30%">Mã số sinh viên</th></tr>
        </thead>
        <tbody>
          ${DOC_META.members.map((m, i) => `<tr><td>0${i + 1}</td><td><strong>${esc(m.name)}</strong></td><td class="mono">${esc(m.id)}</td></tr>`).join('')}
        </tbody>
      </table>
      <div class="cover-meta">Cơ sở kiểm kê kỹ thuật: ${esc(DOC_META.repoRef)}<br/>Tài liệu đối chiếu trung thực giữa yêu cầu ban đầu (Đề bài &amp; Báo cáo tiến độ) và hiện trạng mã nguồn.</div>
      <div class="cover-date">${esc(DOC_META.dateLabel)}</div>
    </div>
  </div>
</section>

<!-- ===================== TOC / LOF / LOT ===================== -->
<section class="portrait-section toc-section">
  <h1 class="sec-h1">Mục lục</h1>
  <ul class="toc-list">
    ${TOC_ITEMS.map((item) => `
      <li>
        <a href="#${item.id}"><strong>${esc(item.title)}</strong></a>
        <span class="toc-dots"></span>
        <span class="toc-pg">${pg(item.id)}</span>
      </li>
    `).join('')}
  </ul>

  <h2>Danh mục Hình vẽ (12 Sơ đồ Kiến trúc &amp; Trình tự)</h2>
  <ul class="toc-list">
    ${DIAGRAMS_META.map((d) => `
      <li>
        <a href="#${d.id}"><strong>Hình ${d.num}:</strong> ${esc(d.title)}</a>
        <span class="toc-dots"></span>
        <span class="toc-pg">${pg(d.id)}</span>
      </li>
    `).join('')}
  </ul>

  <h2>Danh mục Bảng biểu</h2>
  <ul class="toc-list">
    ${TABLE_ITEMS.map((t) => `
      <li>
        <a href="#${t.id}">${esc(t.title)}</a>
        <span class="toc-dots"></span>
        <span class="toc-pg">${pg(t.id)}</span>
      </li>
    `).join('')}
  </ul>

  <div class="callout">
    <strong>Tóm tắt nhanh hiện trạng kiểm kê (16/12/2026 — nhánh <code>VAnh</code>, commit <code>986a59f</code>):</strong>
    Tài liệu đặc tả <strong>${totalFr} Yêu cầu Chức năng (FR)</strong>, <strong>11 Nguyên tắc Thiết kế quan trọng (P1–P11)</strong>, <strong>${totalNfr} Yêu cầu Phi chức năng (NFR)</strong> theo chuẩn ISO/IEC 25010, và <strong>12 sơ đồ kiến trúc vector</strong> suy ra trực tiếp từ mã nguồn thực tế (79 endpoint API — gồm 70 ứng dụng + 9 QA nội bộ — trên 15 tệp router, 23 bảng MySQL 8.4, 335 thực phẩm chuẩn 100 g, 57 lớp Vision hỗ trợ, 55 chunk RAG lâm sàng, 31/31 ô Testing Console tự động đạt). Mọi chỉ số chưa đo được bằng dữ liệu thực tế hoặc chuyên gia thật đều được ghi rõ trạng thái <strong>Chưa đo</strong>.
  </div>
</section>

<!-- ===================== CHAPTER 1 ===================== -->
<section class="portrait-section">
  <h1 id="sec-1" class="sec-h1">1. Giới thiệu, Phạm vi Tài liệu &amp; Quy ước</h1>

  <h2>1.1 Mục đích &amp; Nguyên tắc lập tài liệu</h2>
  <p>Tài liệu này cung cấp bộ đặc tả đầy đủ về <strong>Phạm vi (In-scope / Out-of-scope)</strong>, <strong>Các Nguyên tắc Thiết kế Quan trọng (HCI &amp; Kiến trúc)</strong>, <strong>Yêu cầu Chức năng (FR)</strong>, <strong>Yêu cầu Phi chức năng (NFR)</strong> và <strong>Kiến trúc Hệ thống</strong> cho bài tập lớn <strong>NutriPlan</strong> của Nhóm 10 (học phần <em>Tương tác Người – Máy, INT2041_1</em>, Trường Đại học Công nghệ – ĐHQGHN).</p>
  <p>Tài liệu tuân thủ nguyên tắc <strong>trung thực hai chiều</strong>: kết hợp giữa <em>(a) điều đặt ra ban đầu</em> (Đề bài BTL 2026 và Báo cáo tiến độ tháng 10/2026 cùng bảng cập nhật thay đổi) với <em>(b) hiện trạng thực tế đã hiện thực</em> trong mã nguồn, dữ liệu, cấu hình và bộ kiểm thử của kho lưu trữ. Tại mọi điểm có sự sai khác giữa kế hoạch và mã nguồn, tài liệu ghi nhận rõ cả hai vế, chỉ rõ bằng chứng tệp/hàm và tổng hợp đầy đủ tại Chương 9.</p>

  <h2>1.2 Nguồn đầu vào tham chiếu</h2>
  <ul>
    <li><strong>Đề bài BTL Tương tác Người – Máy 2026</strong> (<code>De_BTL_Tuong_tac_nguoi_may_2026.pdf</code>): yêu cầu thiết kế hướng người dùng (HCI), hệ thống end-to-end có thể demo trực tiếp, tích hợp công nghệ AI có vai trò thực chất, đánh giá usability (5–10 người) + AI/ML + tương tác, và yêu cầu đạo đức/dữ liệu (đồng ý, quyền riêng tư, không tuyên bố chẩn đoán hay điều trị y khoa).</li>
    <li><strong>Báo cáo tiến độ Nhóm 10</strong> (<code>Bao_cao_tien_do.pdf</code>, tháng 10/2026) &amp; <strong>Chi tiết về thay đổi của dự án</strong> (<code>Chi tiết về thay đổi của dự án.pdf</code>): chân dung người dùng (bà Trung 66 tuổi, ông Thanh 70 tuổi), kịch bản UC1/UC2, ràng buộc cứng/mềm, 5 cơ chế HCI, kế hoạch đánh giá và phạm vi MVP/mở rộng.</li>
    <li><strong>Báo cáo lựa chọn mô hình Vision</strong> (<code>BÁO CÁO LỰA CHỌN VÀ ĐÁNH GIÁ MÔ HÌNH NHẬN DIỆN MÓN ĂN VIỆT NAM.pdf</code>) và các báo cáo thực nghiệm trong repo (<code>docs/reports/vietfood/*</code>, <code>docs/reports/llm-nutriplan.md</code>).</li>
    <li><strong>Kiến trúc Kiểm thử &amp; Benchmark</strong> (<code>testing_and_benchmark_architecture.md</code>, <code>docs/BENCHMARKS.md</code>, <code>docs/audit_report.md</code>, <code>docs/testing_console.md</code>) và toàn bộ mã nguồn dự án (<code>backend/</code>, <code>frontend/</code>, <code>ai/</code>, <code>data/</code>, <code>benchmarks/</code>, <code>docker-compose.yml</code>, <code>.github/workflows/ci.yml</code>).</li>
  </ul>

  <div id="tbl-1" class="tbl-caption">Bảng 1: Mục tiêu kỹ thuật hiện hành làm cơ sở cho NFR (T1–T6 &amp; Usability)</div>
  <table class="data-table">
    <thead>
      <tr><th style="width:10%">Mã</th><th style="width:30%">Chỉ số mục tiêu</th><th style="width:24%">Ngưỡng hiện hành</th><th style="width:36%">Ghi chú đối chiếu với Báo cáo tiến độ</th></tr>
    </thead>
    <tbody>
      <tr><td class="center"><strong>T1</strong></td><td>UC1 – Nhận diện món (mAP@0.5)</td><td><strong>≥ 80%</strong> trên tập kiểm thử</td><td>Khớp BC mục 8.1; áp cho 57 lớp hỗ trợ trên tập held-out độc lập.</td></tr>
      <tr><td class="center"><strong>T2</strong></td><td>Sai số calo (MAE %)</td><td><strong>≤ 15–20%</strong></td><td>Khớp BC mục 8.1 (≤15% tốt; ≤20% tối thiểu) so với cân khối lượng thật.</td></tr>
      <tr><td class="center"><strong>T3</strong></td><td>Mức phù hợp khớp chuyên gia</td><td><strong>≥ 85–90%</strong></td><td>Khớp BC mục 8.1 (bắt buộc chuyên gia thật chấm; proxy KB không thay thế).</td></tr>
      <tr><td class="center"><strong>T4</strong></td><td>UC2 – Thực đơn thỏa ràng buộc cứng</td><td><strong>100%</strong> trên kiểm thử tự động</td><td>Khớp BC mục 8.1; kiểm tra 0% dị nguyên, 12 HEALTH_RULE, canh ≤450g, chống lặp.</td></tr>
      <tr><td class="center"><strong>T5</strong></td><td>Thời gian sinh thực đơn <strong>1 NGÀY</strong></td><td><strong>P95 ≤ 3 giây</strong></td><td><strong>Đổi phạm vi</strong> từ 3 ngày (BC 8.1) sang 1 ngày khớp hợp đồng API hiện hành.</td></tr>
      <tr><td class="center"><strong>T6</strong></td><td>Chức năng chính chạy E2E (HTTP thật)</td><td><strong>P95 &lt; 6 giây</strong></td><td>Mục tiêu mới bổ sung, đo cả P95 tổng và P95 riêng lượt dùng LLM thật.</td></tr>
      <tr><td class="center"><strong>UX</strong></td><td>Khả năng sử dụng (SUS)</td><td><strong>SUS ≥ 70</strong></td><td>Khớp BC 8.2 (từng thử nâng 75% ở bản nháp thay đổi; chốt lại ≥70 ở mục 1.2).</td></tr>
    </tbody>
  </table>

  <h2>1.3 Quy ước mã hóa, ưu tiên, trạng thái &amp; ký hiệu sơ đồ</h2>
  <div class="kpi-grid">
    <div class="kpi-card"><div class="kpi-val">FR-&lt;MOD&gt;-XX</div><div class="kpi-lbl">Mã Yêu cầu Chức năng (9 phân hệ)</div></div>
    <div class="kpi-card"><div class="kpi-val">NFR-&lt;NHÓM&gt;-XX</div><div class="kpi-lbl">Mã Yêu cầu Phi chức năng (ISO 25010)</div></div>
    <div class="kpi-card"><div class="kpi-val">P1 – P11</div><div class="kpi-lbl">11 Nguyên tắc Thiết kế Quan trọng</div></div>
    <div class="kpi-card"><div class="kpi-val">H1 – H12</div><div class="kpi-lbl">12 Sơ đồ Kiến trúc &amp; Trình tự Vector</div></div>
  </div>
  <ul>
    <li><strong>Mức ưu tiên MoSCoW:</strong> <em>Must</em> (bắt buộc cho MVP &amp; an toàn), <em>Should</em> (quan trọng, nâng cao trải nghiệm/độ tin cậy), <em>Could</em> (bổ trợ/mở rộng có kiểm soát).</li>
    <li><strong>Trạng thái hiện thực:</strong> <span class="badge badge-green">Đã hiện thực</span> (có mã nguồn và kiểm thử xác nhận), <span class="badge badge-amber">Một phần</span> (đã làm ở BE hoặc FE nhưng còn độ lệch UX/tính năng), <span class="badge badge-blue">Kế hoạch</span> / <span class="badge badge-blue">Chưa có</span> (có trong đề xuất/báo cáo nhưng chưa hiện thực), <span class="badge badge-blue">Chưa đo</span> / <span class="badge badge-red">Không đạt</span> (trung thực trạng thái đo NFR).</li>
    <li><strong>Quy ước sơ đồ (H1–H12):</strong> Mỗi lớp có một tông màu nhất quán xuyên suốt (Xanh dương: <em>Client</em>; Xanh lá: <em>Backend/Orchestration</em>; Cam nhạt: <em>AI/Rules/Menu</em>; Tím nhạt &amp; hình trụ: <em>Data Layer</em>; Đỏ nhạt: <em>External Model Providers</em>; Xám/Viền đỏ nét đứt: <em>Cô lập QA/Bảo mật</em>; Nét đứt màu cam: <em>Đường dự phòng Fallback</em>; Nét đứt xám chữ nghiêng: <em>Kế hoạch chưa hiện thực / Tùy chọn</em>).</li>
  </ul>
</section>

<!-- ===================== CHAPTER 2 ===================== -->
<section class="portrait-section">
  <h1 id="sec-2" class="sec-h1">2. Bối cảnh, Người dùng Mục tiêu &amp; Tác nhân</h1>

  <h2>2.1 Bài toán thực tiễn &amp; Hạn chế của giải pháp hiện có</h2>
  <p>Trong một gia đình Việt Nam nhiều thế hệ, các thành viên thường ăn chung mâm cơm nhưng có tình trạng bệnh lý, dị ứng và mục tiêu năng lượng rất khác nhau. Một món ăn phù hợp với người bình thường có thể chứa quá nhiều natri với người tăng huyết áp, thừa kali/đạm với người bệnh thận mạn hoặc chứa dị nguyên ẩn (như nước mắm, mắm tôm). Các ứng dụng đếm calo phổ biến thiên về món phương Tây, chữ nhỏ, bắt nhập tay nhiều bước; các ứng dụng chụp ảnh chỉ trả calo chung không gắn bệnh lý; trong khi chatbot/LLM tổng quát dễ sinh ảo giác con số và thiếu kiểm soát an toàn lâm sàng.</p>
  <p>NutriPlan giải quyết bài toán này qua vòng lặp tương tác thống nhất: <strong>Chụp ảnh bữa ăn (1–5 ảnh) → AI gợi ý món &amp; ước lượng khẩu phần → Người dùng xác nhận/chỉnh gram → Tính dinh dưỡng xác định &amp; giải thích y khoa có kiểm soát → Lưu nhật ký → Đề xuất thực đơn 1 ngày hoặc mâm cơm hộ gia đình</strong>.</p>

  <h2>2.2 Chân dung người dùng điển hình (Personas) &amp; Bối cảnh sử dụng</h2>
  <ul>
    <li><strong>Bà Trung (66 tuổi — Người lớn tuổi có bệnh mạn tính, tác nhân chính):</strong> Mắc <em>đái tháo đường típ 2 (T2DM) và tăng huyết áp (HTN)</em>; sử dụng điện thoại ở mức cơ bản; cần cỡ chữ lớn, nút bấm rõ ràng, ít thao tác và lời giải thích ngắn gọn chỉ rõ món/chất cần lưu ý.</li>
    <li><strong>Ông Thanh (70 tuổi — Người lớn tuổi có bệnh thận mạn):</strong> Mắc <em>bệnh thận mạn (CKD)</em>; cần theo dõi đạm, natri, kali và phốt pho. Cùng mâm cơm với bà Trung nhưng cần đánh giá dinh dưỡng và khẩu phần khác nhau theo hồ sơ cá nhân.</li>
    <li><strong>Bối cảnh sử dụng:</strong> Sử dụng trực tiếp trên trình duyệt điện thoại hoặc máy tính tại nhà, ngay trước khi nấu/ăn hoặc sau bữa ăn; người chăm sóc (con cháu) có thể lập thực đơn 1 ngày và xuất bản PDF cỡ chữ lớn để in dán bếp.</li>
  </ul>

  <div id="tbl-2" class="tbl-caption">Bảng 2: Tác nhân, nhu cầu và kịch bản sử dụng hệ thống NutriPlan</div>
  <table class="data-table">
    <thead>
      <tr><th style="width:20%">Tác nhân</th><th style="width:28%">Nhu cầu chính</th><th style="width:36%">Kịch bản sử dụng điển hình</th><th style="width:16%">Điểm vào hệ thống</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Người lớn tuổi có bệnh mạn tính</strong> (Chính)</td><td>Biết nhanh bữa ăn có phù hợp bệnh lý của mình không; thao tác ít bước, chữ to, không phải gõ nhiều.</td><td>Tải ảnh bữa ăn → xác nhận tên món &amp; sửa gram → bấm <em>Phân tích bữa ăn và lời khuyên</em> → xem mục cần lưu ý và lưu nhật ký.</td><td>Web SPA (<code>/chup-bua-an</code>, <code>/nhat-ky</code>)</td></tr>
      <tr><td><strong>Người chăm sóc / Con cháu</strong></td><td>Quản lý hồ sơ cho cả gia đình, lên thực đơn cá nhân 1 ngày hoặc chọn mâm cơm chung ít xung đột.</td><td>Tạo/sửa hồ sơ từng thành viên → sinh thực đơn 1 ngày → khóa/đổi món → xuất PDF chữ lớn; hoặc dùng <em>Hôm nay ăn gì?</em> cho cả nhà.</td><td>Web SPA (<code>/gia-dinh</code>, <code>/thuc-don</code>)</td></tr>
      <tr><td><strong>Thành viên có nhu cầu riêng</strong></td><td>Loại trừ tuyệt đối 8 dị nguyên, chọn kết cấu món (mềm/lỏng) và khẩu vị ưa thích.</td><td>Khai báo dị ứng, khẩu vị, kết cấu trong hồ sơ → nhận cảnh báo gia vị ẩn ở UC1 và thực đơn lọc sạch dị nguyên ở UC2.</td><td>Web SPA (<code>/gia-dinh</code>, <code>/thuc-don</code>)</td></tr>
      <tr><td><strong>Quản trị / QA nội bộ</strong></td><td>Kiểm chứng hồi quy 5 tầng, kiểm tra 6 cổng Release Gate và theo dõi sức khỏe dịch vụ.</td><td>Truy cập trực tiếp Backend bằng QA token để chạy 32 ô kiểm thử và xem luồng SSE (tuyệt đối không đi qua FE).</td><td>Backend QA (<code>:8000/internal/testing/ui</code>)</td></tr>
      <tr><td><strong>Nhà cung cấp mô hình &amp; Chuyên gia ngoài</strong></td><td>Cung cấp suy luận LLM (Groq/Gemini/llama.cpp), cập nhật trọng số YOLO và thẩm định lâm sàng (T3).</td><td>Groq/Gemini trả diễn giải JSON qua HTTPS không chứa PII; chuyên gia chấm 30 ca T3 ngoài tuyến.</td><td>HTTPS API / CSV ngoài tuyến</td></tr>
    </tbody>
  </table>
</section>

<!-- ===================== CHAPTER 3 ===================== -->
<section class="portrait-section">
  <h1 id="sec-3" class="sec-h1">3. Phạm vi Hệ thống: In-scope / Out-of-scope</h1>
  <p>Nhằm tránh nhầm lẫn giữa những gì đã chạy được, những gì còn đang hoàn thiện và những giới hạn an toàn chủ động, phạm vi hệ thống NutriPlan được chia thành <strong>4 nhóm tách biệt</strong> trong Bảng 3. Đặc biệt, nhóm <em>Out-of-scope</em> tách bạch rõ các tình huống <strong>“Ngoài phạm vi nhưng hệ thống chủ động xử lý an toàn”</strong> (như trẻ em &lt; 18 tuổi, thai kỳ, yêu cầu kê đơn/chỉnh thuốc).</p>

  <div id="tbl-3" class="tbl-caption">Bảng 3: Phân nhóm phạm vi hệ thống (4 nhóm In-scope / Out-of-scope / Hướng mở rộng)</div>
  ${scopeHtml}

  <h2>3.5 Giả định, Ràng buộc &amp; Phụ thuộc bên ngoài</h2>
  <ul>
    <li><strong>Giả định (Assumptions):</strong> (1) Người dùng lớn tuổi hoặc người chăm sóc có thể chụp ảnh đủ sáng (khuyến cáo ≤ 5 ảnh/bữa, tối đa 2 món/ảnh) và sẵn sàng xác nhận lại biến thể/gram trước khi lưu; (2) Mục tiêu NFR hiện hành áp dụng theo Bảng 1 (thực đơn <strong>1 ngày ≤ 3 s</strong>, E2E <strong>P95 &lt; 6 s</strong>, SUS ≥ 70); (3) Giai đoạn BTL/MVP chỉ dùng hồ sơ giả lập và ảnh công khai/tổng hợp cho kiểm thử tự động; (4) Đánh giá lâm sàng chính thức T3 và khảo sát SUS sẽ thực hiện sau khi có chuyên gia và nhóm người dùng thật.</li>
    <li><strong>Ràng buộc (Constraints):</strong> (1) Bộ nhận diện YOLO11m hiện chỉ hỗ trợ đầu ra <strong>57 lớp</strong> (trong 68 lớp huấn luyện); (2) Mô hình khẩu phần FoodCNNv2 chưa được kiểm định trên tập cân món Việt (WAPE proxy 30,51%) nên chỉ đóng vai trò gợi ý ban đầu; (3) LLM Groq miễn phí giới hạn <code>8.000 TPM / 100 RPD</code> mỗi model (<code>16.000 TPM / 200 RPD</code> sau cơ chế failover <code>120b → 20b</code>); (4) Thời gian và nhân lực thực hiện BTL gồm 4 sinh viên trong lộ trình 8 tuần; (5) Dữ liệu gốc NIN/USDA còn thiếu một số vi chất (154 món thiếu natri, 181 thiếu kali, 335 thiếu đường bổ sung).</li>
    <li><strong>Phụ thuộc bên ngoài (External Dependencies):</strong> API Groq Cloud (chính), Gemini / OpenAI-compatible API (dự phòng), công cụ <code>llama.cpp</code> cục bộ (tùy chọn cho LLM dự phòng mức 3 và VLM duyệt học liên tục), Bảng thành phần thực phẩm Việt Nam (Viện Dinh dưỡng Quốc gia – NIN), USDA FoodData Central, Calobee, và tài liệu khuyến nghị từ WHO, ADA 2026, KDIGO 2024, AHA, NHLBI, FDA, Codex, EAACI, CDC.</li>
  </ul>
</section>

<!-- ===================== CHAPTER 4 (DESIGN PRINCIPLES) ===================== -->
<section class="portrait-section">
  <h1 id="sec-4" class="sec-h1">4. Các Nguyên tắc Thiết kế Quan trọng (HCI &amp; Kiến trúc Hệ thống)</h1>
  <p>Do NutriPlan kết hợp đồng thời <strong>tương tác người – máy cho người lớn tuổi (HCI)</strong> và <strong>hệ thống hỗ trợ quyết định liên quan sức khỏe có tích hợp AI (Computer Vision + RAG/LLM)</strong>, mọi quyết định thiết kế giao diện và kiến trúc kỹ thuật đều bị chi phối bởi <strong>11 nguyên tắc thiết kế cốt lõi (P1–P11)</strong> chia làm hai trụ cột: <em>Thiết kế Tương tác Hướng Người dùng (P1–P5)</em> và <em>Kiến trúc, An toàn Lâm sàng &amp; Đạo đức Dữ liệu (P6–P11)</em>.</p>

  <div class="callout callout-danger">
    <strong>Nguyên tắc tối thượng về An toàn &amp; Đạo đức:</strong> NutriPlan là hệ thống <em>hỗ trợ theo dõi và ra quyết định dinh dưỡng</em> — tuyệt đối <strong>không chẩn đoán, không kê đơn, không chỉnh liều thuốc</strong>. AI không bao giờ là nguồn sự thật cuối cùng cho con số dinh dưỡng hay ràng buộc bệnh lý; quyền kiểm soát cuối cùng thuộc về người dùng (Human-in-the-Loop) trên nền tảng quy tắc có trích dẫn nguồn chuyên môn.
  </div>

  <h2>4.1 Trụ cột 1 — Nguyên tắc Thiết kế Tương tác Hướng Người dùng (P1–P5)</h2>
  <ul>
    <li><strong>P1. Human-in-the-Loop &amp; Mixed-Initiative:</strong> AI nhận diện chỉ đề xuất danh sách ứng viên món (<code>automatic_mapping = false</code>), không tự chốt món hay cộng calo. Người dùng kiểm soát việc chọn biến thể món, chỉnh gram hoặc khoanh bổ sung món bị AI bỏ sót.</li>
    <li><strong>P2. Hiệu chỉnh Niềm tin &amp; Minh bạch Bất định:</strong> Không giấu độ bất định của AI. Mọi khẩu phần ước lượng gắn nhãn <code>unvalidated_estimate</code>, tự động chặn giá trị ngoại lai (&gt; 2,5× khẩu phần chuẩn), hiển thị rõ dấu <code>—</code> cho chất thiếu dữ liệu (không điền 0 giả) và báo minh bạch khi lời giải thích dùng mẫu KB (<code>template</code>) thay cho LLM.</li>
    <li><strong>P3. Cảnh báo Giải thích &amp; Hành động hóa:</strong> Mọi lưu ý sức khỏe đều gắn lý do cụ thể (chất/dị nguyên, con số bữa ăn, tên món đóng góp, nguồn y khoa) và rút gọn thành danh sách lưu ý cô đọng tránh quá tải nhận thức. Ở UC2, cảnh báo đi kèm ngay công cụ đổi món có đối chiếu chênh lệch dinh dưỡng.</li>
    <li><strong>P4. Khả năng Sửa sai &amp; Hoàn tác Không Rủi ro:</strong> Mọi thao tác chỉnh sửa bữa ăn và thực đơn diễn ra trên trạng thái bản nháp (<code>draft</code>), lưu vết phiên bản cho phép hoàn tác 1–5 bước và yêu cầu hộp thoại xác nhận trước khi xóa dữ liệu.</li>
    <li><strong>P5. Thiết kế Tiếp cận cho Người Lớn Tuổi:</strong> Ưu tiên khả năng đọc và thao tác đơn giản: chữ nền lớn 18 px, nút chính ≥ 48 px, tương phản cao trên nền ấm, mã hóa trạng thái không phụ thuộc hoàn toàn vào màu sắc, hỗ trợ bàn phím và nhấp 2 góc thay cho kéo-thả bắt buộc, cùng xuất PDF cỡ chữ lớn (14–18 pt) để in.</li>
  </ul>

  <h2>4.2 Trụ cột 2 — Nguyên tắc Kiến trúc, An toàn Lâm sàng &amp; Đạo đức Dữ liệu (P6–P11)</h2>
  <ul>
    <li><strong>P6. Phân tách Tuyệt đối Vai trò AI – Toán học – Luật – Ngôn ngữ:</strong> Mỗi thành phần làm đúng một việc: Vision nhận diện/ước lượng; công thức Python tính dinh dưỡng xác định; Rule Engine &amp; KB quyết định ràng buộc cứng; LLM chỉ đảm nhận diễn giải ngôn ngữ tự nhiên từ ngữ cảnh RAG.</li>
    <li><strong>P7. An toàn theo Mặc định &amp; Fail-Closed:</strong> Khi gặp xung đột dị ứng, thiếu nguồn quy tắc hoặc hồ sơ bất khả thi, hệ thống chọn cách <em>từ chối an toàn kèm giải thích</em> thay vì tự nới lỏng ràng buộc. Ràng buộc CSDL <code>CHECK</code> ngăn bật luật thiếu nguồn; trẻ em &lt; 18 tuổi và thai kỳ được chặn ở ngoài phạm vi người lớn.</li>
    <li><strong>P8. Privacy-by-Design, Opt-in Consent &amp; Zero-PII LLM:</strong> Thu thập/xử lý dữ liệu chỉ diễn ra sau khi có sự đồng ý tường minh từng mục đích (lưu vết kiểm toán); loại bỏ 31 trường PII và che khóa bí mật trước khi gọi LLM ngoài; tách hoàn toàn dữ liệu học liên tục khỏi định danh tài khoản và xóa EXIF ảnh.</li>
    <li><strong>P9. Chống Ảo giác &amp; Chịu lỗi Đa tầng:</strong> Mọi phản hồi LLM bắt buộc đi qua 6 luật kiểm duyệt hậu sinh (<code>llm_guardrails.py</code>); mọi phụ thuộc mạng/AI đều có tầng dự phòng (Vision HTTP→CPU→thủ công; LLM Groq 120b→20b→Gemini→llama.cpp→Template KB) kèm circuit breaker và giới hạn timeout.</li>
    <li><strong>P10. Chuẩn hóa Dữ liệu 100 g, Nguyên vẹn SHA-256 &amp; Tươi mới Cache:</strong> Toàn bộ 335 món thống nhất về chuẩn 100 g, đối chiếu SHA-256 với bản ghi gốc và trọng số model; tự động xóa cache KB/RAG/LLM ngay khi tệp tri thức thay đổi để không bao giờ trả lời khuyên cũ.</li>
    <li><strong>P11. Cách ly Ranh giới Bảo mật &amp; QA Nội bộ:</strong> Cổng kiểm thử Testing Console bị cô lập hoàn toàn tại Backend, ẩn khỏi OpenAPI và bị chặn tại mọi lớp Frontend Proxy; trình duyệt không bao giờ giữ khóa API bên thứ ba.</li>
  </ul>

  <div id="tbl-4" class="tbl-caption">Bảng 4: Tổng hợp 11 Nguyên tắc Thiết kế Quan trọng (P1–P11), Bằng chứng &amp; Đánh đổi kỹ thuật</div>
  ${principlesHtml}
</section>

<!-- ===================== CHAPTER 5 (FR — LANDSCAPE) ===================== -->
<section class="landscape-page">
  <h1 id="sec-5" class="sec-h1">5. Yêu cầu Chức năng (Functional Requirements — FR)</h1>
  <p>Phần này tổng hợp <strong>9 Use Case tổng quát (Bảng 5)</strong> và đặc tả chi tiết <strong>${totalFr} Yêu cầu Chức năng (Bảng 6)</strong> chia theo 9 phân hệ. Ngôn ngữ đặc tả sử dụng tiêu chí chấp nhận kiểm chứng được; mọi tính năng có trong đề xuất nhưng chưa làm đủ ở giao diện đều được đánh dấu trung thực là <em>Một phần</em>, <em>Kế hoạch</em> hoặc <em>Chưa có</em>.</p>

  <div id="tbl-5" class="tbl-caption">Bảng 5: Danh mục Use Case tổng quát của hệ thống NutriPlan (UC-01 đến UC-09)</div>
  <table class="data-table">
    <thead>
      <tr><th style="width:8%">Mã UC</th><th style="width:22%">Tên Use Case</th><th style="width:18%">Tác nhân chính</th><th style="width:38%">Mô tả tóm tắt luồng nghiệp vụ</th><th style="width:14%">Trạng thái</th></tr>
    </thead>
    <tbody>
      ${USE_CASES.map((u) => `<tr><td class="mono center"><strong>${esc(u[0])}</strong></td><td><strong>${esc(u[1])}</strong></td><td>${esc(u[2])}</td><td>${esc(u[3])}</td><td class="center">${statusBadge(u[4])}</td></tr>`).join('')}
    </tbody>
  </table>

  <div id="tbl-6" class="tbl-caption">Bảng 6: Đặc tả chi tiết ${totalFr} Yêu cầu Chức năng (FR) theo 9 phân hệ</div>
  ${frHtml}
</section>

<!-- ===================== CHAPTER 6 (NFR — LANDSCAPE) ===================== -->
<section class="landscape-page">
  <h1 id="sec-6" class="sec-h1">6. Yêu cầu Phi chức năng (Non-Functional Requirements — NFR)</h1>
  <p>Các yêu cầu phi chức năng được tổ chức theo mô hình chất lượng <strong>ISO/IEC 25010</strong> mở rộng cho hệ thống AI &amp; HCI gồm <strong>12 nhóm (${totalNfr} chỉ tiêu đo được)</strong>. Mọi chỉ số hiện trạng đều trích trung thực từ tệp kết quả trong kho lưu trữ kèm ngày đo; các chỉ tiêu chưa có tập dữ liệu độc lập hoặc đánh giá con người thật được ghi rõ là <strong>CHƯA ĐO</strong> hoặc <strong>KHÔNG ĐẠT</strong> (không dùng chỉ số proxy để công bố đạt mục tiêu).</p>

  <div id="tbl-7" class="tbl-caption">Bảng 7: Đặc tả ${totalNfr} Yêu cầu Phi chức năng (NFR) đo được theo 12 nhóm chất lượng</div>
  ${nfrHtml}
</section>

<!-- ===================== CHAPTER 7 (ARCHITECTURE — 12 LANDSCAPE PAGES) ===================== -->
${diagramPagesHtml}

<!-- ===================== CHAPTER 8 (TRACEABILITY — LANDSCAPE) ===================== -->
<section class="landscape-page">
  <h1 id="sec-8" class="sec-h1">8. Ma trận Truy vết (Traceability Matrix)</h1>
  <p>Bảng 8 liên kết xuyên suốt từ yêu cầu gốc (Đề bài BTL 2026, Báo cáo tiến độ, Kiến trúc kiểm thử MLiP) → Nguyên tắc thiết kế (P1–P11) → Mã FR/NFR → Sơ đồ kiến trúc (H1–H12) → Đường dẫn mã nguồn thực tế → Bộ kiểm thử và kết quả đo đạc hiện tại. Bản CSV đầy đủ lưu tại <code>docs/requirements_architecture/inventory/fr_nfr_traceability.csv</code>.</p>

  <div id="tbl-8" class="tbl-caption">Bảng 8: Ma trận Truy vết Yêu cầu gốc → Nguyên tắc → FR/NFR → Kiến trúc → Mã nguồn → Kiểm thử</div>
  <table class="data-table">
    <thead>
      <tr>
        <th style="width:17%">Yêu cầu gốc (Đề bài / BC)</th>
        <th style="width:8%">Nguyên tắc</th>
        <th style="width:11%">Mã FR</th>
        <th style="width:13%">Mã NFR</th>
        <th style="width:9%">Sơ đồ</th>
        <th style="width:23%">Mã nguồn thực tế (Bằng chứng)</th>
        <th style="width:19%">Kiểm thử / Trạng thái đo</th>
      </tr>
    </thead>
    <tbody>
      ${traceCsv.rows.map((r) => `
        <tr>
          <td><strong>${esc(r[0])}</strong></td>
          <td class="mono center">${esc(r[1])}</td>
          <td class="mono">${esc(r[2])}</td>
          <td class="mono">${esc(r[3])}</td>
          <td class="mono center">${esc(r[4])}</td>
          <td class="mono">${esc(r[5])}</td>
          <td>${esc(r[6])}</td>
        </tr>
      `).join('')}
    </tbody>
  </table>
</section>

<!-- ===================== CHAPTER 9 (DEVIATIONS — LANDSCAPE) ===================== -->
<section class="landscape-page">
  <h1 id="sec-9" class="sec-h1">9. Đối chiếu Độ lệch giữa Kế hoạch và Hiện trạng</h1>
  <p>Quá trình phát triển thực tế có <strong>11 điểm điều chỉnh/độ lệch trọng yếu</strong> so với Báo cáo tiến độ tháng 10/2026 (và các bản đề xuất trung gian). Trong đó, nhiều hạng mục đã vượt xa phạm vi MVP (mở rộng lên 335 món 100g, 57 lớp Vision, 4 bệnh lý, MySQL 8.4, gợi ý mâm hộ gia đình, học liên tục, Testing Console 32 ô), đồng thời có một số hạng mục UX/đánh giá vẫn còn thiếu sót cần hoàn thiện.</p>

  <div id="tbl-9" class="tbl-caption">Bảng 9: Bảng đối chiếu 11 độ lệch trọng yếu giữa Kế hoạch ban đầu, Bản trung gian và Hiện trạng mã nguồn</div>
  <table class="data-table">
    <thead>
      <tr>
        <th style="width:12%">Hạng mục</th>
        <th style="width:16%">Kế hoạch ban đầu (BC 10/2026)</th>
        <th style="width:14%">Giai đoạn trung gian</th>
        <th style="width:22%">Hiện trạng thực tế trong mã nguồn</th>
        <th style="width:18%">Lý do điều chỉnh</th>
        <th style="width:18%">Tác động &amp; Khuyến nghị</th>
      </tr>
    </thead>
    <tbody>
      ${DEVIATIONS.map((d) => `
        <tr>
          <td><strong>${esc(d[0])}</strong></td>
          <td>${esc(d[1])}</td>
          <td>${esc(d[2])}</td>
          <td>${esc(d[3])}</td>
          <td>${esc(d[4])}</td>
          <td>${esc(d[5])}</td>
        </tr>
      `).join('')}
    </tbody>
  </table>
</section>

<!-- ===================== CHAPTER 10 (ASSUMPTIONS, RISKS, OPEN ISSUES) ===================== -->
<section class="portrait-section">
  <h1 id="sec-10" class="sec-h1">10. Giả định, Rủi ro, Vấn đề Mở &amp; Đối chiếu Đề bài BTL</h1>

  <h2>10.1 Các hạng mục "Chưa đo" / "Chưa xác nhận" và việc cần hoàn tất</h2>
  <div id="tbl-10" class="tbl-caption">Bảng 10: Danh mục công việc cần người dùng / chuyên gia thực hiện và rủi ro kỹ thuật còn mở</div>
  <table class="data-table">
    <thead>
      <tr><th style="width:18%">Hạng mục / Rủi ro</th><th style="width:14%">Trạng thái</th><th style="width:36%">Thực trạng &amp; Nguyên nhân</th><th style="width:32%">Hành động cần thực hiện</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>T1 — mAP@0.5 ≥ 80%</strong></td><td class="center">${statusBadge('CHƯA ĐO')}</td><td>Thư mục kiểm thử giữ riêng (<code>reference/images/test</code>) hiện có 0 ảnh; số liệu 3.284 ảnh trong báo cáo cũ là tập tái sử dụng không độc lập.</td><td>Thu thập &amp; gán nhãn bbox độc lập 300–600 ảnh phủ 57 lớp (kiểm tra pHash chống trùng train/val), chạy <code>ultralytics val</code>.</td></tr>
      <tr><td><strong>T2 — MAE calo ≤ 15–20%</strong></td><td class="center">${statusBadge('CHƯA ĐO / KHÔNG ĐẠT proxy')}</td><td><code>data/portion_ground_truth/</code> có 0 tệp cân thật; proxy Nutrition5k của FoodCNNv2 chỉ đạt WAPE 30,51% / MAPE 45,92%.</td><td>Cân thực tế 50–100 món Việt chụp ảnh để đo T2 thật và hiệu chỉnh khẩu phần; giữ nguyên bước xác nhận gram của người dùng.</td></tr>
      <tr><td><strong>T3 — Khớp chuyên gia ≥ 85–90%</strong></td><td class="center">${statusBadge('CHƯA ĐO')}</td><td>Đã chuẩn bị sẵn 30 kịch bản phân tầng (<code>t3_expert_review_template.csv</code>), proxy KB đạt 30/30 nhưng chưa có điểm chuyên gia dinh dưỡng thật.</td><td>Gửi tệp CSV cho chuyên gia dinh dưỡng chấm cột <code>expert_agrees_1_or_0</code> rồi chạy <code>benchmarks/score_t3_expert.py</code>.</td></tr>
      <tr><td><strong>Usability (SUS ≥ 70 &amp; NASA-TLX)</strong></td><td class="center">${statusBadge('CHƯA ĐO')}</td><td>Chưa tổ chức thử nghiệm trên 5–15 người dùng mục tiêu (ưu tiên ≥ 55 tuổi).</td><td>Chạy 4 tác vụ kịch bản BC 8.2 với 10–15 người, thu SUS, NASA-TLX và log thời gian/lỗi qua <code>POST /events</code>.</td></tr>
      <tr><td><strong>Khuyết UX tại UC1 so với BC 3.2</strong></td><td class="center">${statusBadge('Một phần')}</td><td><code>CapturePage.jsx</code> khóa chọn thành viên sau khi tạo nháp, chưa gắn nút Undo (<code>/meals/{id}/undo</code>), chưa import <code>SuitabilityBadge</code>, chưa có ConsentField cho <code>llm_explanation</code> và chưa có trường mang thai ở <code>FamilyPage</code>.</td><td>Nhóm xác nhận có cần mở khóa đổi thành viên trên cùng mâm cơm UC1 và gắn nút Hoàn tác trước buổi chấm demo hay giữ thiết kế hiện tại.</td></tr>
      <tr><td><strong>Tỷ lệ fallback LLM (58% ở T6)</strong></td><td class="center">${statusBadge('Rủi ro vận hành')}</td><td>Gói Groq miễn phí giới hạn 8k TPM/model (16k TPM sau failover 120b→20b), gây fallback sang Template KB khi gửi liên tục.</td><td>Dùng giãn nhịp hợp lý khi demo; nếu triển khai nhiều người dùng đồng thời cần nâng gói Groq Developer hoặc cấu hình Gemini/local GPU.</td></tr>
      <tr><td><strong>Chất lượng nguồn KB &amp; tệp báo cáo cũ</strong></td><td class="center">${statusBadge('Rủi ro dữ liệu')}</td><td>154 món thiếu natri, 181 thiếu kali, 335 thiếu đường bổ sung; <code>NIN_F_15032</code> giữ <code>riboflavin=81.0</code> theo nguồn gốc; <code>reports/coverage_report.json</code> chưa cập nhật lại sau chuyển 100g.</td><td>Giữ cơ chế <code>None</code> minh bạch; cân nhắc bổ sung nguồn natri/kali có thẩm định và sinh lại <code>coverage_report.json</code> ở đợt cập nhật KB sau.</td></tr>
    </tbody>
  </table>

  <h2>10.2 Câu hỏi mở cần nhóm / giảng viên xác nhận</h2>
  <ol>
    <li><strong>Định nghĩa "hoàn thành UC1":</strong> Nhóm có cần mở khóa chọn đổi thành viên ngay trên cùng nháp bữa ăn ở <code>CapturePage.jsx</code> (để demo trực tiếp kịch bản bà Trung ↔ ông Thanh trên cùng một mâm cơm ở UC1) hay trình diễn kịch bản đa thành viên thông qua <code>HouseholdMealPage.jsx</code>?</li>
    <li><strong>Phạm vi thực đơn 1 ngày vs 3 ngày:</strong> Xác nhận chính thức chốt bản bàn giao ở <strong>thực đơn 1 ngày</strong> (đã đạt T4 100%, T5 ≤ 0,17 s) thay vì mở lại 3 ngày.</li>
    <li><strong>Lịch thử nghiệm người dùng &amp; chuyên gia:</strong> Xác định mốc thời gian mời chuyên gia dinh dưỡng chấm 30 kịch bản T3 và tiến hành khảo sát SUS/NASA-TLX (5–15 người).</li>
  </ol>

  <h2>10.3 Tự đánh giá mức độ đáp ứng Đề bài BTL (Góc nhìn người chấm bài)</h2>
  <ul>
    <li><strong>Bài toán &amp; Quy trình HCI (Mục 2.1):</strong> Đáp ứng rõ — xác định bài toán gia đình đa thế hệ, 2 persona điển hình, 11 nguyên tắc thiết kế (P1–P11), cơ chế Human-in-the-Loop, hiệu chỉnh niềm tin, tiếp cận người lớn tuổi. <em>Cần bổ sung kết quả đánh giá người dùng thật trước khi bảo vệ.</em></li>
    <li><strong>Hệ thống End-to-End &amp; Công nghệ thông minh thực chất (Mục 2.2):</strong> Đáp ứng xuất sắc — hệ thống chạy end-to-end đầy đủ (Docker Compose &amp; Cloud Staging), tích hợp thực chất 3 lớp AI (YOLO11m + FoodCNNv2, RAG chỉ mục IDF + LLM đa nhà cung cấp có 6 Guardrails, thuật toán quay lui ràng buộc cứng/mềm + mâm hộ gia đình), không phải mockup hay gọi API đơn giản.</li>
    <li><strong>Thử nghiệm &amp; Đánh giá (Mục 2.3):</strong> Đáp ứng tốt phần kiểm thử kỹ thuật (5 tầng, 31/31 ô QA đạt, T4/T5/T6 đo đạc minh bạch có đối chiếu trước–sau); <em>phần còn thiếu là đo T1/T2 trên tập thật, chấm chuyên gia T3 và khảo sát usability SUS/NASA-TLX</em>.</li>
    <li><strong>Dữ liệu &amp; Đạo đức nghiên cứu (Mục 6):</strong> Đáp ứng rất chặt chẽ — 4 quyền đồng ý opt-in có lịch sử kiểm toán, lọc 31 trường PII trước khi gọi LLM, tách định danh học liên tục &amp; xóa EXIF, giới hạn trẻ em &lt; 18 tuổi, chặn kê đơn/chẩn đoán/thai kỳ qua Guardrails và luôn kèm tuyên bố miễn trừ y khoa.</li>
  </ul>
</section>

<!-- ===================== APPENDIX ===================== -->
<section class="portrait-section">
  <h1 id="sec-app" class="sec-h1">Phụ lục A–C: Tóm tắt Kiểm kê Kỹ thuật, Thuật ngữ &amp; Nguồn</h1>

  <h2>Phụ lục A. Tóm tắt Kiểm kê API, CSDL và Biến môi trường (Chỉ ghi TÊN biến)</h2>
  <p>Bảng kiểm kê chi tiết từng dòng được lưu trữ độc lập tại <code>docs/requirements_architecture/inventory/</code> (<code>endpoints_inventory.csv</code>, <code>tables_inventory.csv</code>, <code>env_vars_inventory.csv</code>, <code>codebase_inventory.md</code>). Dưới đây là bảng tổng hợp đối chiếu nhanh:</p>

  <div id="tbl-11" class="tbl-caption">Bảng 11: Tổng hợp 79 Endpoint API (15 Routers), 23 Bảng MySQL 8.4 (+ 2 SQLite) và Biến môi trường</div>
  <table class="data-table">
    <thead>
      <tr><th style="width:13%">Nhóm API</th><th style="width:7%">Số route</th><th style="width:42%">Danh sách Route chính</th><th style="width:20%">Xác thực / Consent</th><th style="width:18%">Tệp nguồn</th></tr>
    </thead>
    <tbody>${epSummaryRows}</tbody>
  </table>

  <h3>Tổng hợp Cơ sở dữ liệu thực tế (${tablesCsv.rows.length} bảng/kho)</h3>
  <p><strong>MySQL 8.4 (23 bảng InnoDB <code>utf8mb4</code> — <code>backend/app/db/schema.sql</code>):</strong> <code>SESSION</code>, <code>HOUSEHOLD</code>, <code>ACCOUNT</code>, <code>MEMBER</code>, <code>CONSENT</code>, <code>CONSENT_HISTORY</code>, <code>FOOD_ITEM</code>, <code>MEAL</code>, <code>MEAL_REVISION_HISTORY</code>, <code>MEAL_ITEM</code>, <code>MEAL_MEMBER</code>, <code>ASSESSMENT</code>, <code>MENU_PLAN</code>, <code>MENU_ITEM</code>, <code>MENU_PLAN_REVISION_HISTORY</code>, <code>RULE_SOURCE</code>, <code>HEALTH_RULE</code>, <code>NUTRITION_RULE</code>, <code>USAGE_EVENT</code>, <code>DEMO_DATASET</code>, <code>VISION_LABEL_FEEDBACK</code>, <code>VISION_TRAINING_SAMPLE</code>, <code>CONTINUOUS_LEARNING_LABEL</code>. <strong>SQLite 3 phụ trợ (2 kho):</strong> <code>tests/reports/testing-console/history.sqlite3</code> (bảng <code>runs</code>) và <code>%LOCALAPPDATA%/NutriPlan/yolo-learning/learning.sqlite3</code> (<code>samples</code>, <code>rounds</code>).</p>

  <h3>Tổng hợp Tên Biến Môi trường (dấu <code>*</code> đánh dấu biến chứa bí mật — tuyệt đối không ghi giá trị)</h3>
  <table class="data-table">
    <thead>
      <tr><th style="width:18%">Thành phần</th><th style="width:9%">Số biến</th><th style="width:73%">Tên biến môi trường</th></tr>
    </thead>
    <tbody>${envSummaryRows}</tbody>
  </table>

  <h2>Phụ lục B. Bảng Thuật ngữ viết tắt</h2>
  <table class="data-table">
    <thead>
      <tr><th style="width:18%">Thuật ngữ</th><th style="width:82%">Giải nghĩa trong phạm vi dự án NutriPlan</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>HCI / SUS / NASA-TLX</strong></td><td>Human–Computer Interaction (Tương tác Người – Máy); System Usability Scale (thang đo khả năng sử dụng 0–100); NASA Task Load Index (chỉ số tải trọng nhận thức).</td></tr>
      <tr><td><strong>Human-in-the-Loop</strong></td><td>Cơ chế AI chỉ gợi ý, con người kiểm tra, hiệu chỉnh và ra quyết định xác nhận cuối cùng.</td></tr>
      <tr><td><strong>RAG / IDF / Guardrails</strong></td><td>Retrieval-Augmented Generation; Inverse Document Frequency (trọng số truy xuất); lớp kiểm duyệt hậu sinh chặn ảo giác/nội dung vượt phạm vi an toàn.</td></tr>
      <tr><td><strong>Fail-Closed</strong></td><td>Nguyên tắc an toàn: khi thiếu bằng chứng, thiếu nguồn quy tắc hoặc không thỏa ràng buộc cứng thì từ chối an toàn thay vì tự nới lỏng điều kiện.</td></tr>
      <tr><td><strong>HTN / T2DM / CKD / CVD</strong></td><td>Hypertension (Tăng huyết áp); Type 2 Diabetes Mellitus (Đái tháo đường típ 2); Chronic Kidney Disease (Bệnh thận mạn); Cardiovascular Disease (Bệnh tim mạch ổn định).</td></tr>
      <tr><td><strong>mAP@0.5 / MAE / WAPE</strong></td><td>Mean Average Precision tại ngưỡng IoU 0,50; Mean Absolute Error; Weighted Absolute Percentage Error.</td></tr>
      <tr><td><strong>PII / EXIF / SSRF</strong></td><td>Personally Identifiable Information (thông tin định danh cá nhân); Exchangeable Image File Format (siêu dữ liệu ảnh); Server-Side Request Forgery.</td></tr>
    </tbody>
  </table>

  <h2>Phụ lục C. Danh mục Nguồn Tài liệu Dự án &amp; Tham khảo Chuyên môn</h2>
  <ul>
    <li><strong>Tài liệu nội bộ dự án:</strong> <code>De_BTL_Tuong_tac_nguoi_may_2026.pdf</code>; <code>BTL/Bao_cao_tien_do.pdf</code>; <code>BTL/Chi tiết về thay đổi của dự án.pdf</code>; <code>BTL/BÁO CÁO LỰA CHỌN VÀ ĐÁNH GIÁ MÔ HÌNH NHẬN DIỆN MÓN ĂN VIỆT NAM.pdf</code>; <code>docs/audit_report.md</code>; <code>docs/BENCHMARKS.md</code>; <code>docs/testing_console.md</code>; <code>docs/architecture/continuous-learning.md</code>; <code>docs/reports/vietfood/*</code>; <code>docs/reports/llm-nutriplan.md</code>.</li>
    <li><strong>Nguồn thành phần dinh dưỡng &amp; lâm sàng trong VietFood KB (<code>data/knowledge_base/vietfood/data/sources.json</code>):</strong> Viện Dinh dưỡng Quốc gia Việt Nam (NIN), Bệnh viện Bạch Mai, Bộ Y tế (2388/QĐ-BYT), USDA FoodData Central, Calobee, WHO (Healthy Diet &amp; Sodium), ADA Standards of Care 2026, KDIGO 2024 CKD Guideline, AHA 2026 Dietary Pattern / Sodium / Saturated Fat, NHLBI DASH, NIDDK CKD, CDC Diabetes, FDA Food Allergies, Codex Alimentarius, EAACI Anaphylaxis.</li>
  </ul>
</section>

</body>
</html>`;
}

// Parse Chromium-generated PDF to extract exact 1-based page number for each named destination (#id)
function extractDestinationPages(pdfBuf) {
  const text = pdfBuf.toString('latin1');
  // 1. Collect all objects: "N 0 obj ... endobj"
  const objs = new Map();
  const objRe = /(\d+)\s+0\s+obj\b([\s\S]*?)endobj/g;
  let m;
  while ((m = objRe.exec(text)) !== null) {
    objs.set(Number(m[1]), m[2]);
  }

  // 2. Find root Pages tree & /Dests dict in /Catalog
  let rootPagesObj = null;
  let destsObjNum = null;
  for (const [, body] of objs) {
    if (/\/Type\s*\/Catalog\b/.test(body)) {
      const cm = /\/Pages\s+(\d+)\s+0\s+R/.exec(body);
      if (cm) rootPagesObj = Number(cm[1]);
      const dm = /\/Dests\s+(\d+)\s+0\s+R/.exec(body);
      if (dm) destsObjNum = Number(dm[1]);
      break;
    }
  }
  const pageOrder = [];
  function walkPages(objNum) {
    const body = objs.get(objNum);
    if (!body) return;
    if (/\/Type\s*\/Page\b(?!s)/.test(body)) {
      pageOrder.push(objNum);
      return;
    }
    const kidsM = /\/Kids\s*\[([\s\S]*?)\]/.exec(body);
    if (kidsM) {
      const refRe = /(\d+)\s+0\s+R/g;
      let rm;
      while ((rm = refRe.exec(kidsM[1])) !== null) {
        walkPages(Number(rm[1]));
      }
    }
  }
  if (rootPagesObj) walkPages(rootPagesObj);

  const pageIndexByObj = new Map();
  pageOrder.forEach((objNum, idx) => pageIndexByObj.set(objNum, idx + 1));

  // 3. Extract named destinations from /Dests dictionary (/name [pageObj 0 R ...]) as well as string-keyed fallback formats
  const destPages = {};
  if (destsObjNum && objs.has(destsObjNum)) {
    const destBody = objs.get(destsObjNum);
    const nameRe = /\/([A-Za-z0-9_-]+)\s*\[\s*(\d+)\s+0\s+R\b/g;
    while ((m = nameRe.exec(destBody)) !== null) {
      const pg = pageIndexByObj.get(Number(m[2]));
      if (pg) destPages[m[1]] = pg;
    }
  }
  const inlineRe = /\(([A-Za-z0-9_-]+)\)\s*\[\s*(\d+)\s+0\s+R\b/g;
  while ((m = inlineRe.exec(text)) !== null) {
    if (destPages[m[1]]) continue;
    const pg = pageIndexByObj.get(Number(m[2]));
    if (pg) destPages[m[1]] = pg;
  }
  const indirectRe = /\(([A-Za-z0-9_-]+)\)\s+(\d+)\s+0\s+R\b/g;
  while ((m = indirectRe.exec(text)) !== null) {
    if (destPages[m[1]]) continue;
    const target = objs.get(Number(m[2])) || '';
    const pm = /\[\s*(\d+)\s+0\s+R\b/.exec(target);
    if (pm) {
      const pg = pageIndexByObj.get(Number(pm[1]));
      if (pg) destPages[m[1]] = pg;
    }
  }
  return { totalPages: pageOrder.length, destPages };
}

async function build() {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage();

    // Pass 1: Render with placeholder page numbers to discover exact PDF page indices
    const htmlPass1 = renderHtml({});
    fs.writeFileSync(HTML_PATH, htmlPass1, 'utf8');
    await page.goto(`file:///${HTML_PATH.replace(/\\/g, '/')}`, { waitUntil: 'load' });
    const pdfBuf1 = await page.pdf({
      printBackground: true,
      preferCSSPageSize: true,
      displayHeaderFooter: false,
    });
    const { totalPages: p1Count, destPages } = extractDestinationPages(pdfBuf1);
    console.log(`Pass 1 rendered ${p1Count} pages, resolved ${Object.keys(destPages).length} named destinations.`);

    // Pass 2: Inject exact page numbers into TOC, List of Figures, List of Tables and write final PDF
    const htmlPass2 = renderHtml(destPages);
    fs.writeFileSync(HTML_PATH, htmlPass2, 'utf8');
    await page.goto(`file:///${HTML_PATH.replace(/\\/g, '/')}`, { waitUntil: 'load' });
    await page.pdf({
      path: PDF_PATH,
      printBackground: true,
      preferCSSPageSize: true,
      displayHeaderFooter: false,
    });

    const finalBuf = fs.readFileSync(PDF_PATH);
    const finalInfo = extractDestinationPages(finalBuf);
    console.log(`Pass 2 final PDF: ${PDF_PATH}`);
    console.log(`Total pages: ${finalInfo.totalPages}`);
    console.log('Destination map:', JSON.stringify(finalInfo.destPages));
  } finally {
    await browser.close();
  }
}

build().catch((err) => {
  console.error(err);
  process.exit(1);
});


import { useEffect, useRef } from 'react';

const levels = {
  no_impact: 'Không ảnh hưởng',
  moderate: 'Vừa',
  caution: 'Nên cẩn trọng',
  danger: 'Nguy hiểm',
  extreme: 'Cực kỳ nguy hiểm',
};

const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });

function Level({ value }) {
  return <span className={`advice-level advice-level--${value || 'unknown'}`}>
    {levels[value] || 'Chưa đủ căn cứ'}
  </span>;
}

function ClinicalOverview({ overview }) {
  if (!overview) return null;
  const { macroDistribution: macro, allergenAlerts = [], comorbidityNote, highlights = [] } = overview;
  if (!macro && !allergenAlerts.length && !comorbidityNote && !highlights.length) return null;

  return <div className="advice-overview" aria-label="Tổng quan y khoa bữa ăn">
    {allergenAlerts.length > 0 && <div className="advice-alert" role="alert">
      <strong>Lưu ý dị ứng trong hồ sơ:</strong>{' '}
      {allergenAlerts.map((a) =>
        `${a.dishName} (${a.status === 'contains' ? 'có chứa' : 'có thể có'} ${a.label.toLowerCase()})`,
      ).join(' · ')}.
    </div>}
    {macro && <p className="advice-macros">
      <strong>Cấu trúc bữa ăn:</strong>{' '}
      Đạm {number.format(macro.proteinG)} g ({macro.proteinPct}% kcal) ·{' '}
      Bột đường {number.format(macro.carbG)} g ({macro.carbPct}% kcal) ·{' '}
      Béo {number.format(macro.fatG)} g ({macro.fatPct}% kcal)
      {macro.fiberG != null && ` · Chất xơ ${number.format(macro.fiberG)} g`}
    </p>}
    {comorbidityNote && <p className="advice-comorbidity"><strong>Phối hợp đa bệnh lý:</strong> {comorbidityNote}</p>}
    {highlights.length > 0 && <ul className="advice-highlights">
      {highlights.map((item) => <li key={item}>{item}</li>)}
    </ul>}
  </div>;
}

export default function MedicalAdvicePanel({ state }) {
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus(); }, []);

  const { data, error, loading } = state;
  return <section id="meal-advice" className="meal-panel advice-panel" aria-labelledby="advice-title" aria-busy={Boolean(loading)}>
    <h2 id="advice-title" tabIndex={-1} ref={heading}>Gợi ý dinh dưỡng theo hồ sơ</h2>
    {loading && <p role="status">Đang đối chiếu bữa ăn với tài liệu y khoa…</p>}
    {error && <p role="alert">{error}</p>}
    {data && <>
      <ClinicalOverview overview={data.clinicalOverview} />
      {data.message && <p>{data.message}</p>}
      {data.llmStatus === 'incomplete_nutrition' && <p>Chưa có mục nào đủ số liệu liên quan để dùng LLM. Bạn vẫn có thể xem hướng dẫn theo tài liệu.</p>}
      {data.llmStatus === 'not_configured' && <p className="helper">Dịch vụ LLM chưa được cấu hình. Giải thích bên dưới dựa trên kho kiến thức.</p>}
      {data.llmStatus === 'demo_only' && <p className="helper">TryFlama Demo dùng cho hồ sơ giả lập. Hồ sơ này dùng giải thích từ kho kiến thức.</p>}
      {data.llmStatus === 'consent_required' && <p className="helper">Cấp quyền trong mục “Lời khuyên theo bệnh lý” rồi thử lại. Bạn có thể thu hồi quyền trong Cài đặt.</p>}
      {data.llmStatus === 'unavailable' && <p className="helper">Dịch vụ LLM chưa trả được giải thích. Bạn vẫn có thể xem hướng dẫn theo tài liệu.</p>}
      {data.advice.map((entry) => <article className="advice-card" key={entry.id} data-kind={entry.kind}>
        <div className="advice-card__header">
          <h3>{entry.title} <small>{entry.id}</small></h3>
          {entry.kind === 'education'
            ? <span className="advice-level advice-level--moderate">Tham khảo</span>
            : <Level value={entry.level} />}
        </div>
        <p>{entry.reason}</p>
        {entry.comparison && <p>
          {entry.comparison.message}
          {entry.comparison.limit != null &&
            ` Bữa này có ${number.format(entry.comparison.observed)} ${entry.comparison.unit} / mốc ${number.format(entry.comparison.limit)} ${entry.comparison.unit} cả ngày.`}
        </p>}
        <div>
          <strong>Khuyến nghị:</strong> {entry.text}{' '}
          <details className="advice-details">
            <summary aria-label={'Xem tài liệu ' + entry.title}>Nguồn y khoa</summary>
            <div className="advice-details__content">
              {entry.content !== entry.reason && <p>{entry.content}</p>}
              <ul className="advice-sources" aria-label="Tài liệu tham khảo">
                {entry.sources.map((source) => <li key={source.id}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer">
                    {source.publisher} · {source.title}
                  </a>
                  <small>{source.section}</small>
                </li>)}
              </ul>
            </div>
          </details>
        </div>
        <ul className="advice-facts">
          {entry.facts.map((fact) => <li key={fact.key}>
            <strong>{fact.label}:</strong>{' '}
            {fact.value != null
              ? `${fact.estimatedItems ? '≈ ' : ''}${number.format(fact.value)} ${fact.unit}`
              : fact.availableSubtotal == null
                ? 'Không có dữ liệu'
                : `Tạm tính ${fact.estimatedItems ? '≈ ' : ''}${number.format(fact.availableSubtotal)} ${fact.unit} (${fact.knownItems + fact.estimatedItems}/${fact.totalItems} món)`}
            {fact.totalItems > 1 && fact.largestKnownContributor && <div className="helper">
              Nguồn chính trong bữa: {fact.largestKnownContributor.dishName}
              {' '}({number.format(fact.largestKnownContributor.value)} {fact.unit}).
            </div>}
            {fact.missingDishNames?.length > 0 && <div className="helper">
              Chưa có số liệu {fact.label.toLocaleLowerCase('vi')} của: {fact.missingDishNames.join(', ')}.
            </div>}
            {fact.estimates?.length > 0 && <details className="nutrition-estimates">
              <summary>Chi tiết ước tính</summary>
              <ul>
                {fact.estimates.map((est, index) => <li key={est.dishName + '-' + index}>
                  {est.dishName} · ≈ {number.format(est.value)} {fact.unit}{' '}
                  <a href={est.sourceUrl} target="_blank" rel="noopener noreferrer">Xem nguồn</a>
                </li>)}
              </ul>
            </details>}
          </li>)}
        </ul>
      </article>)}
      {data.advice.length > 0 && <p className="helper">
        {data.generatedBy === 'llm_explained' ? 'LLM diễn giải các mục đủ số liệu dựa trên tài liệu. ' : 'Tổng hợp trực tiếp từ kho kiến thức y khoa có kiểm chứng nguồn. '}
        Đối chiếu cùng phác đồ cá nhân của bác sĩ điều trị.
      </p>}
    </>}
  </section>;
}

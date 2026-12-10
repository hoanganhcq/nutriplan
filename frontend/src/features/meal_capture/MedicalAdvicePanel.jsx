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

export default function MedicalAdvicePanel({ state }) {
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus(); }, []);

  const { data, error, loading } = state;
  return <section id="meal-advice" className="meal-panel advice-panel" aria-labelledby="advice-title" aria-busy={Boolean(loading)}>
    <h2 id="advice-title" tabIndex={-1} ref={heading}>Gợi ý dinh dưỡng theo hồ sơ</h2>
    {loading && <p role="status">Đang đối chiếu bữa ăn với tài liệu y khoa…</p>}
    {error && <p role="alert">{error}</p>}
    {data && <>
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
            ` Bữa này có ${number.format(entry.comparison.observed)} ${entry.comparison.unit}, mốc tham khảo là ${number.format(entry.comparison.limit)} ${entry.comparison.unit} cho cả ngày.`}
        </p>}
        <div>
          <strong>Gợi ý cho bữa này.</strong> {entry.text}{' '}
          <details className="advice-details">
            <summary aria-label={'Xem tài liệu ' + entry.title}>Tài liệu tham khảo</summary>
            <div className="advice-details__content">
              <p>{entry.content}</p>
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
            {fact.label}{' · '}
            {fact.value != null
              ? `${fact.estimatedItems ? '≈ ' : ''}${number.format(fact.value)} ${fact.unit}`
              : fact.availableSubtotal == null
                ? 'Không có dữ liệu'
                : `Tạm tính ${fact.estimatedItems ? '≈ ' : ''}${number.format(fact.availableSubtotal)} ${fact.unit} (${fact.knownItems + fact.estimatedItems}/${fact.totalItems} món)`}
            {fact.totalItems > 1 && fact.largestKnownContributor && <div className="helper">
              Trong các món có số liệu gốc, {fact.largestKnownContributor.dishName} đóng góp nhiều nhất
              {' '}({number.format(fact.largestKnownContributor.value)} {fact.unit}).
            </div>}
            {fact.missingDishNames?.length > 0 && <div className="helper">
              Chưa tính được {fact.label.toLocaleLowerCase('vi')} từ {fact.missingDishNames.join(', ')}.
            </div>}
            {fact.estimates?.length > 0 && <details className="nutrition-estimates">
              <summary>Nguồn ước tính</summary>
              <ul>
                {fact.estimates.map((entry, index) => <li key={entry.dishName + '-' + index}>
                  {entry.dishName} · ≈ {number.format(entry.value)} {fact.unit}{' '}
                  <a href={entry.sourceUrl} target="_blank" rel="noopener noreferrer">Xem nguồn</a>
                </li>)}
              </ul>
            </details>}
          </li>)}
        </ul>
      </article>)}
      {data.advice.length > 0 && <p className="helper">
        {data.generatedBy === 'llm_explained' ? 'LLM diễn giải các mục đủ số liệu dựa trên tài liệu. ' : 'Giải thích từ kho kiến thức y khoa. '}
        Mức lưu ý áp dụng cho số liệu bữa ăn đã ghi. Hướng dẫn điều trị cá nhân do đội chăm sóc cung cấp.
      </p>}
    </>}
  </section>;
}

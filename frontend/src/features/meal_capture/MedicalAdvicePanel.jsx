import { useEffect, useState } from 'react';
import { request } from '../../services/api.js';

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

export default function MedicalAdvicePanel({ mealId, memberId, revision }) {
  const [state, setState] = useState({ loading: true });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    request(`/meals/${mealId}/medical-advice`, {
      method: 'POST', body: { memberId: Number(memberId), revision }, signal: controller.signal,
    }).then(({ data }) => {
      if (!controller.signal.aborted) setState({ data });
    }).catch((error) => {
      if (!controller.signal.aborted) setState({ error: error.message });
    });
    return () => controller.abort();
  }, [mealId, memberId, revision, attempt]);

  const { data, error, loading } = state;
  return <section className="meal-panel advice-panel" aria-labelledby="advice-title" aria-busy={Boolean(loading)}>
    <h2 id="advice-title">Gợi ý dinh dưỡng theo hồ sơ</h2>
    {loading && <p role="status">Đang đối chiếu bữa ăn với tài liệu y khoa…</p>}
    {error && <div>
      <p role="alert">{error}</p>
      <button type="button" onClick={() => { setState({ loading: true }); setAttempt(attempt + 1); }}>Thử lại</button>
    </div>}
    {data && <>
      {data.message && <p>{data.message}</p>}
      {data.advice.map((entry) => <article className="advice-card" key={entry.id} data-kind={entry.kind}>
        <div className="advice-card__header">
          <h3>{entry.title}</h3>
          {entry.kind === 'education'
            ? <span className="advice-level advice-level--moderate">Tham khảo</span>
            : <Level value={entry.level} />}
        </div>
        <div className="advice-action">
          {entry.text}{' '}
          <details className="advice-details">
            <summary aria-label={'Xem nội dung nguồn ' + entry.id}>{entry.id || 'Nguồn'}</summary>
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
            {fact.value == null
              ? `Có dữ liệu ở ${fact.knownItems}/${fact.totalItems} món`
              : `${number.format(fact.value)} ${fact.unit}`}
          </li>)}
        </ul>
        {entry.comparison && <p>
          {entry.comparison.message}
          {entry.comparison.limit != null && ` (${number.format(entry.comparison.limit)} ${entry.comparison.unit}/ngày)`}
        </p>}
      </article>)}
      {data.advice.length > 0 && <p className="helper">
        {data.generatedBy === 'llm_selected' ? 'LLM chọn cách diễn đạt từ KB. ' : 'Nội dung từ KB y khoa. '}
        Mức lưu ý áp dụng cho số liệu bữa ăn đã ghi. Hướng dẫn điều trị cá nhân do đội chăm sóc cung cấp.
      </p>}
    </>}
  </section>;
}

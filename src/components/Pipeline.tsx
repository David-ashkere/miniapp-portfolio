import { useState } from 'react';
import { documentRepository } from '../data/projects';

const stages = [
  {
    label: 'PDF и скан', title: 'Выбираем способ извлечения',
    description: 'Если в PDF есть текстовый слой, читаем его напрямую. Скан сначала проходит через OCR.',
    evidence: [['PDF со слоем', 'PyMuPDF / pdfplumber'], ['Скан', 'OCR → текст']],
  },
  {
    label: 'Извлечение', title: 'Собираем строки таблицы',
    description: 'Из текста восстанавливаем строки с названием позиции, количеством, ценой и суммой. Структуру проверяет Pydantic.',
    evidence: [['Позиция', 'Датчик'], ['Количество × цена', '2 × 250,00 ₽']],
  },
  {
    label: 'Сверка', title: 'Проверяем цифры отдельно от OCR',
    description: 'Считаем через Decimal и проверяем контрольные цифры ИНН. Если сумма расходится, строка отправляется на ручную проверку.',
    evidence: [['Ожидаемая сумма', '500,00 ₽'], ['В документе', '480,00 ₽ · нужна проверка']],
  },
  {
    label: 'SQL-связи', title: 'Связываем документ с договором',
    description: 'Валидный ИНН определяет контрагента. Номер и дата договора помогают связать записи в SQLite.',
    evidence: [['Контрагент', 'По ИНН'], ['Связь', 'Контрагент → договор → документ']],
  },
] as const;

export function Pipeline() {
  const [index, setIndex] = useState(0);
  const stage = stages[index];

  return (
    <section className="pipeline" aria-labelledby="pipeline-title">
      <h2 id="pipeline-title">Как проверяется счёт</h2>
      <div className="pipeline-steps" role="group" aria-label="Этапы проверки">
        {stages.map(({ label }, i) => (
          <button key={label} type="button" aria-pressed={i === index} aria-controls="pipeline-stage" onClick={() => setIndex(i)}>
            {label}
          </button>
        ))}
      </div>
      <div id="pipeline-stage" className="pipeline-stage" aria-live="polite">
        <h3>{stage.title}</h3>
        <p>{stage.description}</p>
        <dl aria-label={index === 1 || index === 2 ? 'Синтетический пример' : 'Правила этапа'}>
          {stage.evidence.map(([label, value]) => (
            <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      </div>
      <a href={documentRepository}>Проверки и SQLite на GitHub <span aria-hidden="true">↗</span></a>
    </section>
  );
}

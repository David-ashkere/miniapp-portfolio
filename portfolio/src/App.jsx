import { useState } from 'react';
import { createRoot } from 'react-dom/client';
import { owner } from './config/owner.js';
import { bookingsCsv, calendar, findService, freeSlots, money, niches, statuses } from './niches.js';
import './styles.css';

const params = new URLSearchParams(location.search);
const requestedNiche = params.get('niche');
const initialNiche = Object.hasOwn(niches, requestedNiche) ? requestedNiche : 'detailing';
const demoOnly = params.get('mode') === 'demo';
const customBrand = params.get('brand')?.trim().slice(0, 60);
const telegram = owner.telegram.trim().replace(/^@/, '');
const contact = /^[a-zA-Z0-9_]{5,32}$/.test(telegram) ? `https://t.me/${telegram}` : '';
const plans = [
  { title: 'Старт', price: 15000, copy: 'Лендинг или бот с одним основным сценарием.', items: ['До 3 экранов', 'Заявки в Telegram', 'Запуск и инструкция'] },
  { title: 'Запись', price: 30000, copy: 'Mini App для записи на услуги.', items: ['Услуги, расписание и слоты', 'Уведомления о заявках', 'Кабинет со статусами'] },
  { title: 'Интеграции', price: 50000, copy: 'Приложение с обменом данными или ИИ.', items: ['Сценарии и роли под задачу', 'REST API, CRM или база знаний', 'Развёртывание и передача кода'] },
];

function readBookings(key, niche) {
  try {
    const data = JSON.parse(localStorage.getItem(key) || '[]');
    if (!Array.isArray(data)) return [];
    return data.map((booking) => {
      const previousIndex = niche.legacyStaff.indexOf(booking.staff);
      return previousIndex < 0 ? booking : { ...booking, staff: niche.staff[previousIndex] };
    });
  } catch {
    return [];
  }
}

function MiniApp({ niche, brand }) {
  const data = niches[niche];
  const storageKey = `freelance-os:${niche}:${brand}`;
  const [bookings, setBookings] = useState(() => readBookings(storageKey, data));
  const [tab, setTab] = useState('booking');
  const [serviceIndex, setService] = useState(0);
  const [staff, setStaff] = useState(data.staff[0]);
  const [chosenDay, setDay] = useState('');
  const [chosenSlot, setSlot] = useState('');
  const [preview, setPreview] = useState(null);
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState(null);
  const [error, setError] = useState('');
  const days = calendar();
  const day = days.find((item) => item.key === chosenDay) || days[0];
  const service = data.services[serviceIndex];
  const slots = freeSlots(day.key, service, staff, bookings);
  const slot = slots.includes(chosenSlot) ? chosenSlot : '';

  function save(next) {
    try {
      localStorage.setItem(storageKey, JSON.stringify(next));
      setBookings(next);
      setError('');
      return true;
    } catch {
      setError('Браузер заблокировал сохранение. Проверьте настройки хранилища.');
      return false;
    }
  }

  function book(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const name = fields.get('name').trim();
    const clientContact = fields.get('contact').trim();
    if (!name || !clientContact) {
      setError('Укажите имя и контакт.');
      return;
    }
    const current = readBookings(storageKey, data);
    if (!freeSlots(day.key, service, staff, current).includes(slot)) {
      setBookings(current);
      setError('Время уже недоступно. Выберите другой слот.');
      return;
    }
    const booking = {
      id: crypto.randomUUID(), service: service.name, duration: service.duration, price: service.price,
      day: day.key, slot, staff, name, contact: clientContact, status: statuses[0],
    };
    if (save([booking, ...current])) {
      setSlot('');
      setPreview({ ...booking, label: day.label });
      event.currentTarget.reset();
    }
  }

  function changeStatus(id, status) {
    const current = readBookings(storageKey, data);
    const entry = current.find((booking) => booking.id === id);
    if (!entry) {
      setBookings(current);
      return;
    }
    if (entry.status === 'Отменена' && status !== 'Отменена') {
      const others = current.filter((booking) => booking.id !== id);
      if (new Date(`${entry.day}T${entry.slot}`) > new Date()
          && !freeSlots(entry.day, entry, entry.staff, others).includes(entry.slot)) {
        setError('На это время уже есть другая запись.');
        return;
      }
    }
    save(current.map((booking) => booking.id === id ? { ...booking, status } : booking));
  }

  function ask(text) {
    const question = text.trim();
    if (!question) return;
    setQuery(question);
    setAnswer({ question, service: findService(data.services, question) });
  }

  function exportCsv() {
    const url = URL.createObjectURL(new Blob([bookingsCsv(bookings)], { type: 'text/csv;charset=utf-8' }));
    const download = document.createElement('a');
    download.href = url;
    download.download = `bookings-${niche}.csv`;
    download.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <section className="mini" aria-label="Демонстрация Telegram Mini App">
      <header className="mini-header">
        <div className="brand-icon" aria-hidden="true">{Array.from(brand)[0].toLocaleUpperCase('ru')}</div>
        <div><h2>{brand}</h2><p>{data.label} · демо Telegram Mini App</p></div>
      </header>
      <nav className="mini-tabs" aria-label="Разделы демо">
        {Object.entries({ booking: 'Запись', assistant: 'ИИ-менеджер', crm: 'Кабинет (CRM)' }).map(([key, title]) => (
          <button key={key} type="button" aria-pressed={tab === key} onClick={() => { setTab(key); setError(''); }}>{title}</button>
        ))}
      </nav>
      <div className="mini-content">
        {tab === 'booking' && <>
          <div className="panel-title"><h3>Выберите время</h3><span>{service.duration} мин · {money(service.price)}</span></div>
          <form onSubmit={book} className="booking-form">
            <div className="fields">
              <label>Услуга<select value={serviceIndex} onChange={(event) => { setService(Number(event.target.value)); setSlot(''); }}>
                {data.services.map((item, index) => <option value={index} key={item.name}>{item.name}</option>)}
              </select></label>
              <label>{data.staffLabel}<select value={staff} onChange={(event) => { setStaff(event.target.value); setSlot(''); }}>
                {data.staff.map((item) => <option key={item}>{item}</option>)}
              </select></label>
            </div>
            <fieldset><legend>Дата</legend><div className="dates">
              {days.map((item) => <button key={item.key} type="button" aria-label={item.label} aria-pressed={day.key === item.key}
                onClick={() => { setDay(item.key); setSlot(''); }}><small>{item.day}</small><strong>{item.date.getDate()}</strong></button>)}
            </div></fieldset>
            <fieldset><legend>Свободное время</legend><div className="slots">
              {slots.map((time) => <button key={time} type="button" aria-pressed={slot === time} onClick={() => setSlot(time)}>{time}</button>)}
              {!slots.length && <span className="muted">На эту дату нет свободного времени.</span>}
            </div></fieldset>
            <div className="fields">
              <label>Имя<input name="name" required maxLength={70} placeholder={owner.name} /></label>
              <label>Telegram или телефон<input name="contact" required maxLength={70} placeholder="@пример" /></label>
            </div>
            <button type="submit" className="action" disabled={!slot}>Записаться</button>
            <small className="muted">Демо-запись. Используйте вымышленные контакты.</small>
          </form>
          {preview && <div className="message notice" role="status">
            <strong>Запись сохранена · предпросмотр уведомления в Telegram</strong>
            <p>{brand} · {preview.service} · {preview.label}, {preview.slot}</p>
            <p>{data.staffLabel} — {preview.staff}. {preview.name}, {preview.contact} · {money(preview.price)}</p>
          </div>}
        </>}
        {tab === 'assistant' && <>
          <div className="panel-title"><h3>Спросите об услуге</h3></div>
          <form className="ask-form" onSubmit={(event) => { event.preventDefault(); ask(query); }}>
            <input aria-label="Ваш вопрос" value={query} onChange={(event) => setQuery(event.target.value)} maxLength={240} placeholder="Например, сколько стоит услуга?" required />
            <button className="action">Спросить</button>
          </form>
          <div className="questions">{data.questions.map((question) => <button key={question} onClick={() => ask(question)}>{question}</button>)}</div>
          {answer && <div className="message" aria-live="polite">
            <small className="muted">{answer.question}</small>
            {answer.service ? <>
              <p><strong>{answer.service.name}</strong> · {money(answer.service.price)} · {answer.service.duration} мин</p>
              <p>{answer.service.info}</p>
              <button className="action" onClick={() => { setService(data.services.indexOf(answer.service)); setSlot(''); setTab('booking'); }}>Записаться на эту услугу</button>
            </> : <p>Уточните название услуги. Могу подсказать про {data.services.map((item) => item.name.toLowerCase()).join(', ')}.</p>}
          </div>}
        </>}
        {tab === 'crm' && <>
          <div className="panel-title"><h3>Заявки</h3><button onClick={exportCsv} disabled={!bookings.length}>Экспорт CSV</button></div>
          <p className="crm-summary">{bookings.length} заявок · {money(bookings.reduce((sum, item) => item.status === 'Отменена' ? sum : sum + item.price, 0))}</p>
          {!bookings.length && <p className="message">Создайте тестовую запись, чтобы увидеть её здесь.</p>}
          <div className="crm-list">{bookings.map((item) => (
            <article key={item.id} className="message">
              <div className="panel-title"><strong>{item.name} · {item.service}</strong><span>{money(item.price)}</span></div>
              <p>{new Date(`${item.day}T${item.slot}`).toLocaleString('ru-RU', { dateStyle: 'medium', timeStyle: 'short' })} · {item.staff} · {item.contact}</p>
              <label>Статус<select value={item.status} onChange={(event) => changeStatus(item.id, event.target.value)}>
                {statuses.map((status) => <option key={status}>{status}</option>)}
              </select></label>
            </article>
          ))}</div>
        </>}
        {error && <p className="message" role="alert">{error}</p>}
      </div>
    </section>
  );
}

function App() {
  const [niche, setNiche] = useState(initialNiche);
  const brand = customBrand || niches[niche].brand;
  const previewUrl = new URL(location.href);
  previewUrl.hash = '';
  previewUrl.searchParams.set('mode', 'demo');
  previewUrl.searchParams.set('niche', niche);
  const demo = <MiniApp key={`${niche}:${brand}`} niche={niche} brand={brand} />;

  if (demoOnly) return <main className="demo-only">{demo}</main>;

  return (
    <div className="site">
      <header className="masthead">
        <a className="wordmark" href="#top">{owner.name || 'Веб-разработка'}</a>
        <nav aria-label="Основное меню"><a href="#demo">Демо</a><a href="#cases">Кейсы</a><a href="#prices">Цены</a></nav>
        {contact && <a className="outline" href={contact} target="_blank" rel="noopener noreferrer">Telegram ↗</a>}
      </header>
      <main id="top">
        <section className="hero">
          <div className="hero-copy">
            <p className="eyebrow">Telegram · React · Python</p>
            <h1>Mini Apps, сайты и автоматизация</h1>
            <p className="lead">Онлайн-запись, Telegram-боты и интеграции с CRM. Собираю рабочую версию, которую можно проверить на ваших сценариях.</p>
            <div className="hero-actions"><a className="action" href="#demo">Открыть демо ↓</a>{contact && <a className="outline" href={contact} target="_blank" rel="noopener noreferrer">Обсудить задачу ↗</a>}</div>
            <p className="terms">Самозанятый · договор и чеки</p>
          </div>
          <div className="demo-column" id="demo">
            <div className="demo-bar"><div className="niche-options" aria-label="Ниша демо">
              {Object.entries(niches).map(([key, item]) => <button key={key} aria-pressed={niche === key} onClick={() => setNiche(key)}>{item.label}</button>)}
            </div><a href={previewUrl.href}>Во весь экран ↗</a></div>
            {demo}
          </div>
        </section>
        <section className="site-section" id="cases">
          <h2>Кейсы</h2>
          <div className="case-grid">
            <article><p className="eyebrow">Демо · Telegram Mini App</p><h3>Запись и заявки в Telegram</h3><p>Клиент выбирает услугу, специалиста и время. В кабинете можно подтвердить заявку и выгрузить список в CSV.</p><a href="#demo">Проверить сценарий ↑</a></article>
            <article><p className="eyebrow">React · Flask · MQTT · Docker · WebGL2</p><h3>Мониторинг воды и аналитика</h3><p>Архитектура IoT-системы: датчики передают показания по MQTT, Flask отдаёт историю через REST API, интерфейс на React показывает динамику и 3D-визуализацию на WebGL2. Компоненты разворачиваются в Docker.</p></article>
          </div>
        </section>
        <section className="site-section" id="prices">
          <h2>Стоимость</h2>
          <div className="plan-grid">{plans.map((plan) => <article key={plan.title}>
            <h3>{plan.title}</h3><p className="plan-price">от {money(plan.price)}</p><p>{plan.copy}</p>
            <ul>{plan.items.map((item) => <li key={item}>{item}</li>)}</ul>
          </article>)}</div>
        </section>
      </main>
      <footer className="site-footer"><span>{owner.name || 'Веб-разработка'}</span>{contact && <a href={contact} target="_blank" rel="noopener noreferrer">Написать в Telegram ↗</a>}</footer>
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);

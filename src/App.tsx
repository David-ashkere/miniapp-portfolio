import { Contact, github, telegram } from './components/Contact';
import { Pipeline } from './components/Pipeline';
import { ProjectGallery } from './components/ProjectGallery';

export function App() {
  return (
    <>
      <a className="skip" href="#content">К содержанию</a>
      <header className="frame header">
        <a className="wordmark" href="#content">Давид</a>
        <nav aria-label="Основная навигация">
          <a href="#projects">Проекты</a>
          <a href="#work">Как работаю</a>
          <a href={github}>GitHub ↗</a>
        </nav>
      </header>
      <main id="content" className="frame">
        <section className="hero" aria-labelledby="intro-title">
          <div className="intro">
            <p className="role">Python / Fullstack / AI</p>
            <h1 id="intro-title">Разбираю документы.<br />Собираю сервисы.</h1>
            <p className="intro-text">
              Делаю ИИ-поиск по документам, Telegram-ботов и Mini Apps, парсеры и веб-приложения.
              Работаю напрямую как самозанятый.
            </p>
            <div className="hero-actions">
              <a className="primary" href={telegram}>Написать в Telegram <span aria-hidden="true">↗</span></a>
              <a className="text-link" href="#projects">Смотреть проекты <span aria-hidden="true">↓</span></a>
            </div>
          </div>
          <Pipeline />
        </section>
        <ProjectGallery />
        <div className="work" id="work">
          <section aria-labelledby="services-title">
            <h2 id="services-title">С чем помогаю</h2>
            <dl className="work-list">
              <div><dt>Документы и ИИ</dt><dd>PDF, OCR, сверка реквизитов и поиск по внутренней базе со ссылками на источники.</dd></div>
              <div><dt>Telegram</dt><dd>Боты и Mini Apps для каталогов, записи и передачи заявок в CRM.</dd></div>
              <div><dt>Парсинг</dt><dd>Регулярный сбор данных через API, RSS и Playwright, проверка и выгрузка.</dd></div>
              <div><dt>Веб-разработка</dt><dd>Сервисы и сайты с нуля или по макету. React, WordPress, Node.js, Python и SQL.</dd></div>
            </dl>
          </section>
          <section aria-labelledby="process-title">
            <h2 id="process-title">Как работаю</h2>
            <ol className="process">
              <li><strong>Смотрю исходные данные.</strong> Прошу примеры файлов, макет или описание задачи.</li>
              <li><strong>Фиксирую объём.</strong> Согласуем срок, цену и критерии приёмки.</li>
              <li><strong>Показываю прототип.</strong> Проверяем его на ваших примерах и решаем, что уточнить.</li>
              <li><strong>Передаю код.</strong> Оставляю инструкции и помогаю с запуском.</li>
            </ol>
          </section>
        </div>
      </main>
      <Contact />
    </>
  );
}

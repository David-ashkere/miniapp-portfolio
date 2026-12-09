import { useEffect, useRef, useState } from 'react';

const handle = '@UrpMun';
export const telegram = 'https://t.me/UrpMun';
export const github = 'https://github.com/David-ashkere';

export function Contact() {
  const [copy, setCopy] = useState<'idle' | 'copied' | 'manual'>('idle');
  const contact = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (copy === 'manual') {
      contact.current?.focus();
      contact.current?.select();
    }
  }, [copy]);

  async function copyTelegram() {
    try {
      await navigator.clipboard.writeText(handle);
      setCopy('copied');
    } catch {
      if (copy === 'manual') {
        contact.current?.focus();
        contact.current?.select();
      } else {
        setCopy('manual');
      }
    }
  }

  return (
    <footer className="contact" aria-labelledby="contact-title">
      <div className="frame contact-layout">
        <div>
          <h2 id="contact-title">Обсудим вашу задачу</h2>
          <p>Пришлите короткое описание и пару примеров. Скажу, с чего стоит начать и как оценить объём работы.</p>
        </div>
        <div className="contact-controls">
          <div className="contact-actions">
            <a className="primary" href={telegram}>Telegram ↗</a>
            <button className="text-link" type="button" onClick={copyTelegram}>Копировать {handle}</button>
            <a className="text-link" href={github}>GitHub ↗</a>
          </div>
          <p className="copy-status" role="status">{copy === 'copied' ? 'Контакт скопирован.' : copy === 'manual' ? 'Можно скопировать контакт вручную.' : ''}</p>
          {copy === 'manual' && <input ref={contact} readOnly aria-label="Контакт Telegram" value={handle} />}
        </div>
      </div>
    </footer>
  );
}

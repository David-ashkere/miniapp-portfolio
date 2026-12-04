export const niches = {
  detailing: {
    label: 'Детейлинг', brand: 'Студия Бокс', staffLabel: 'Мастер',
    staff: ['Мастер 1', 'Мастер 2'], legacyStaff: ['Алексей', 'Никита'],
    services: [
      { name: 'Мойка кузова', price: 1800, duration: 60, words: ['мойк', 'помыт', 'кузов', 'гряз'], info: 'Двухфазная мойка кузова, очистка дисков и сушка.' },
      { name: 'Химчистка салона', price: 8500, duration: 180, words: ['химчист', 'салон', 'пятн', 'обив', 'запах'], info: 'Чистим сиденья, ковры и обивку. Личные вещи лучше забрать заранее.' },
      { name: 'Полировка кузова', price: 12000, duration: 240, words: ['полир', 'царап', 'блеск', 'лак'], info: 'Восстанавливаем блеск и убираем мелкие следы на лаке. Глубокие царапины оценим при осмотре.' },
    ],
    questions: ['Что входит в мойку?', 'Сколько стоит химчистка?', 'Полировка уберёт царапины?'],
  },
  clinic: {
    label: 'Клиника', brand: 'Клиника Линия', staffLabel: 'Специалист',
    staff: ['Специалист 1', 'Специалист 2'], legacyStaff: ['Анна Смирнова', 'Илья Соколов'],
    services: [
      { name: 'Первичный приём', price: 2500, duration: 40, words: ['первич', 'прием', 'приём', 'консультац', 'врач'], info: 'На первый приём можно взять выписки и результаты предыдущих исследований.' },
      { name: 'Повторный приём', price: 1900, duration: 30, words: ['повтор', 'результат', 'контрол'], info: 'Повторный визит подойдёт, чтобы обсудить результаты и дальнейшие шаги с врачом.' },
      { name: 'УЗИ', price: 3200, duration: 45, words: ['узи', 'ультразвук', 'обследован', 'подготов'], info: 'Подготовка зависит от вида исследования. Администратор уточнит правила при подтверждении записи.' },
    ],
    questions: ['Что взять на первичный приём?', 'Сколько стоит повторный визит?', 'Как подготовиться к УЗИ?'],
  },
  fitness: {
    label: 'Фитнес', brand: 'Студия Темп', staffLabel: 'Тренер',
    staff: ['Тренер 1', 'Тренер 2'], legacyStaff: ['Мария', 'Денис'],
    services: [
      { name: 'Пробная тренировка', price: 900, duration: 50, words: ['пробн', 'перв', 'нович', 'знаком'], info: 'Познакомимся с залом и подберём стартовую нагрузку. Возьмите сменную обувь и воду.' },
      { name: 'Персональная тренировка', price: 2400, duration: 60, words: ['персональн', 'индивидуальн', 'техник', 'тренер'], info: 'Тренер составит занятие под вашу цель и поможет отработать технику.' },
      { name: 'Групповая растяжка', price: 1100, duration: 55, words: ['растяж', 'гибк', 'групп', 'стретч'], info: 'Занятие в небольшой группе. Коврик и инвентарь ждут вас в зале.' },
    ],
    questions: ['Что взять на пробную тренировку?', 'Сколько стоит персональная?', 'Есть групповая растяжка?'],
  },
};

const moneyFormat = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', maximumFractionDigits: 0 });
export const money = (amount) => moneyFormat.format(amount);
export const statuses = ['Новая', 'Подтверждена', 'Выполнена', 'Отменена'];

export function calendar(now = new Date()) {
  return Array.from({ length: 7 }, (_, offset) => {
    const date = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
    const key = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
      .map((part) => String(part).padStart(2, '0')).join('-');
    return {
      date, key,
      day: date.toLocaleDateString('ru-RU', { weekday: 'short' }),
      label: date.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' }),
    };
  });
}

export function freeSlots(day, service, staff, bookings, now = new Date()) {
  return ['09:00', '11:00', '13:00', '15:00', '17:00', '19:00'].filter((slot) => {
    const start = new Date(`${day}T${slot}`);
    const end = start.getTime() + service.duration * 60_000;
    if (start <= now || end > new Date(`${day}T20:00`)) return false;
    return !bookings.some((booking) => {
      if (booking.day !== day || booking.staff !== staff || booking.status === 'Отменена') return false;
      const reserved = new Date(`${day}T${booking.slot}`);
      return reserved < end && start < reserved.getTime() + booking.duration * 60_000;
    });
  });
}

export function findService(services, text) {
  const words = text.toLowerCase().replaceAll('ё', 'е').match(/[а-я]+/g) || [];
  const matches = services.map((service) => ({
    service,
    score: service.words.filter((stem) => words.some((word) => word.startsWith(stem.replaceAll('ё', 'е')))).length,
  }));
  matches.sort((a, b) => b.score - a.score);
  return matches[0]?.score ? matches[0].service : null;
}

export function bookingsCsv(bookings) {
  const columns = ['Дата', 'Время', 'Услуга', 'Специалист', 'Имя', 'Контакт', 'Статус', 'Сумма, ₽'];
  const rows = bookings.map((booking) => [
    booking.day, booking.slot, booking.service, booking.staff,
    booking.name, booking.contact, booking.status, booking.price,
  ]);
  const cell = (value) => {
    const text = String(value);
    const safeText = /^[\s]*[=+@-]|^[\t\r\n]/.test(text) ? "'" + text : text;
    return `"${safeText.replaceAll('"', '""')}"`;
  };
  return '\uFEFF' + [columns, ...rows].map((row) => row.map(cell).join(';')).join('\r\n');
}

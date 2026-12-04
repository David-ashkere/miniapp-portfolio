import re
from datetime import datetime, timezone

import config


def pattern(phrase):
    words = re.findall(r"\w+\*?", phrase)
    return re.compile(r"(?<!\w)" + r"[\W_]+".join(
        re.escape(word.rstrip("*")) + (r"\w*" if word.endswith("*") else "")
        for word in words
    ) + r"(?!\w)", re.I)


KEYWORDS = {phrase: pattern(phrase) for phrase in config.KEYWORDS}
STOP_WORDS = tuple(map(pattern, config.STOP_WORDS))
APPROACHES = (
    (("mini app*", "мини апп*", "мини приложен*"),
     "Добрый день, я {name}",
     "Могу собрать первый сценарий Mini App на React за несколько дней, работаю как самозанятый с чеками",
     "Демо можно открыть с телефона", "Есть короткое ТЗ или пока только идея?"),
    (("парсер*", "парсинг*", "автоматизац*"),
     "Привет, я {name}",
     "Пишу парсеры на Python, пробную выгрузку могу показать за пару дней",
     "Примеры работ", "С какого источника нужно забирать данные?"),
    (("нейросет*", "ии", "gpt", "llm"),
     "Здравствуйте, я {name}",
     "Могу подключить ИИ к вашему прайсу или базе знаний и за несколько дней показать ответы на реальных вопросах",
     "Вот пример интерфейса", "Какие вопросы клиенты задают чаще всего?"),
    (("тг бот*", "бот*"),
     "Привет, я {name}",
     "Пишу Telegram-ботов на Python, первый простой сценарий могу собрать за 2–4 дня",
     "Что уже делал", "Что бот должен делать после /start?"),
    (("сайт с нуля", "разработ* сайт*", "лендинг*", "веб приложен*", "react", "fullstack", "wordpress"),
     "Добрый день, я {name}",
     "Делаю сайты с нуля на React с Python или Node.js, работаю по договору и выдаю чеки",
     "Живой пример", "Уже есть макет или нужно начать со структуры?"),
)
GENERAL = (
    "Добрый день, я {name}",
    "Могу посмотреть задачу и прикинуть срок первой рабочей версии",
    "Примеры работ", "Что должно работать в первую очередь?",
)
DETAILS = (
    (r"при[её]м оплат|принимать оплат|плат[её]жн\w+ (?:сервис|систем)|эквайринг", "Какой платёжный сервис уже используете?"),
    (r"запис[ьи]|брониров", "Где сейчас ведёте расписание и список записей?"),
    (r"crm|амосрм|amo\s*crm", "Какие события и поля нужно передавать в CRM?"),
)
MEDIA_TITLE = re.compile(
    r"\b(?:создат\w* видео|видео в нейросет\w*|генераци\w* видео|монтаж\w* .{0,30}видео|"
    r"видео(?: и мультфильм\w*)? с помощью ии)\b", re.I
)
PROMO_TITLE = re.compile(r"\bищете\b|\bфриланс[- ]бот наш[её]л\b|#(?:smm|смм|маркетплейсы)\b", re.I)
OFFER_TEXT = re.compile(r"\b(?:ищу [^.!?\n]{0,30}\bработу|ищу новых клиентов|ищу новые проекты|предлагаю свои услуги)\b", re.I)
HIRING = re.compile(r"#(?:senior|middle|junior|intern|vacancy|hiring)\b|\b(?:трудовой договор|полная занятость|стажиров\w*)\b", re.I)
PROJECT = re.compile(r"\b(?:за (?:весь )?проект|проектн\w* (?:работ\w*|занятость)|разов\w* (?:задач\w*|работ\w*|заказ\w*)|субподряд\w*)\b", re.I)
DIRECT_BONUS = 20


def score(order, now=None):
    text = " ".join((order.title, order.description, *order.tags))
    if MEDIA_TITLE.search(order.title) or PROMO_TITLE.search(order.title) or OFFER_TEXT.search(text):
        return 0
    if any(stop.search(text) for stop in STOP_WORDS):
        return 0
    if HIRING.search(text) and not PROJECT.search(text):
        return 0
    weights = sorted((config.KEYWORDS[word] for word, regex in KEYWORDS.items()
                      if regex.search(text)), reverse=True)
    now = now or datetime.now(timezone.utc)
    hours = (now - order.published).total_seconds() / 3600
    if not weights or hours > 24 * 14:
        return 0
    freshness = max(0, 25 - int(max(0, hours) / 8))
    relevance = weights[0] + sum(weights[1:4]) // 2
    return min(100, 12 + relevance + freshness + (10 if order.budget else 0)
               + (DIRECT_BONUS if order.contacts else 0))


def draft(title, description, settings=None):
    if settings is None:
        settings = config.load_settings()
    hello, offer, link_label, question = next(
        (approach[1:] for text in (title, description) for approach in APPROACHES
         if any(KEYWORDS[word].search(text) for word in approach[0])),
        GENERAL,
    )
    for regex, prompt in DETAILS:
        if re.search(regex, f"{title} {description}", re.I):
            question = prompt
            break
    url = settings["PORTFOLIO_URL"].strip()
    handle = settings["TELEGRAM_HANDLE"].strip().removeprefix("@")
    parts = [f"{hello.format(name=config.OWNER_NAME)}. {offer}."]
    if config.valid_portfolio_url(url):
        parts.append(f"{link_label} — {url}")
    elif re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{3,31}", handle):
        parts.append(f"Мой Telegram — @{handle}")
    return "\n".join([*parts, question])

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
    (("mini app*", "мини апп*", "мини приложен*"), "Могу собрать Mini App внутри Telegram", "Какое действие пользователь должен выполнить первым?"),
    (("парсер*", "парсинг*"), "Могу автоматизировать сбор и выгрузку данных", "Пришлите пример страницы и нужные поля на выходе."),
    (("нейросет*", "ии", "gpt", "llm"), "Могу собрать прототип ИИ-интеграции на ваших примерах", "Есть пара типичных запросов и примеры желаемых ответов?"),
    (("тг бот*", "бот*"), "Могу разработать бота и показать рабочий сценарий до сдачи", "Как бот должен отвечать на первое сообщение?"),
    (("сайт с нуля", "разработ* сайт*", "лендинг*", "wordpress", "react"), "Могу собрать сайт и проверить основные сценарии на телефоне", "Есть макет или примеры страниц, на которые стоит ориентироваться?"),
)
DETAILS = (
    (r"оплат|плат[её]ж", "Какой платёжный сервис уже подключён или запланирован?"),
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
    text = f"{title} {description}"
    offer, question = "Могу взяться за разработку", "Что должно работать в первой версии?"
    for words, approach, prompt in APPROACHES:
        if any(KEYWORDS[word].search(text) for word in words):
            offer, question = approach, prompt
            break
    for regex, prompt in DETAILS:
        if re.search(regex, text, re.I):
            question = prompt
            break
    name = f" Меня зовут {config.OWNER_NAME}," if config.OWNER_NAME else ""
    greeting = f"Здравствуйте!{name} {offer[:1].lower() + offer[1:] if name else offer}."
    url = settings["PORTFOLIO_URL"].strip()
    handle = settings["TELEGRAM_HANDLE"].strip().removeprefix("@")
    proof = "."
    if config.valid_portfolio_url(url):
        proof = f", примеры работ — {url}"
    elif re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{3,31}", handle):
        proof = f", мой Telegram — @{handle}."
    return f"{greeting} {question} Я самозанятый, работаю по договору с чеками{proof}"

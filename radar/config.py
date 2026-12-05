import json
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

OWNER_NAME, TELEGRAM_HANDLE, PORTFOLIO_URL = "Давид", "UrpMun", "https://miniapp-portfolio.ericandavid09.workers.dev"
BOT_TOKEN, CHAT_ID = os.getenv("FREELANCE_BOT_TOKEN", ""), os.getenv("FREELANCE_CHAT_ID", "")
SETTINGS_PATH = Path(__file__).with_name("user_settings.json")
TG_API_ID, TG_API_HASH = os.getenv("TG_API_ID", ""), os.getenv("TG_API_HASH", "")
TG_DAILY_LIMIT, TG_MIN_SCORE = "10", "65"
SETTINGS_FIELDS = (
    "PORTFOLIO_URL", "TELEGRAM_HANDLE", "BOT_TOKEN", "CHAT_ID",
    "TG_API_ID", "TG_API_HASH", "TG_DAILY_LIMIT", "TG_MIN_SCORE",
)


def load_overrides():
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        logging.warning("Не удалось прочитать локальные настройки")
        return {}
    if isinstance(saved, dict):
        overrides = {key: saved[key] for key in SETTINGS_FIELDS if isinstance(saved.get(key), str)}
        for key in ("TG_API_ID", "TG_DAILY_LIMIT", "TG_MIN_SCORE"):
            if type(saved.get(key)) is int:
                overrides[key] = str(saved[key])
        return overrides
    return {}


def load_settings():
    defaults = {field: globals()[field] for field in SETTINGS_FIELDS}
    try:
        env = SETTINGS_PATH.parent.parent / ".env"
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.partition("=")
            key = key.strip()
            if separator and key in {"TG_API_ID", "TG_API_HASH"} and not defaults[key]:
                defaults[key] = value.strip().strip("\"'")
    except (OSError, UnicodeError):
        pass
    return defaults | load_overrides()


def valid_portfolio_url(value):
    try:
        parts = urlsplit(value)
        return (parts.scheme in {"http", "https"} and bool(parts.hostname)
                and parts.username is None and not any(char.isspace() for char in value))
    except ValueError:
        return False


def write_json(path, data):
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                prefix=f".{path.name}.", suffix=".tmp", delete=False) as file:
            temporary = Path(file.name)
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write("\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

KEYWORDS = {
    "telegram": 16, "телеграм*": 16, "mini app*": 34, "мини апп*": 34,
    "мини приложен*": 34, "тг бот*": 24, "бот*": 18, "react": 21,
    "javascript": 16, "python": 22, "node*": 17, "парсер*": 27,
    "парсинг*": 24, "нейросет*": 23, "ии": 20, "gpt": 21, "llm": 22,
    "сайт с нуля": 30, "разработ* сайт*": 24, "бэкенд*": 16, "api": 13,
    "fullstack": 23, "веб приложен*": 24, "wordpress": 23, "docker": 15,
    "лендинг*": 18, "автоматизац*": 16,
}
STOP_WORDS = (
    "на конструктор*", "битрикс*", "1с", "1c", "логотип*", "инфографик*",
    "wildberries дизайн*", "менеджер маркетплейс*", "таргетолог*",
    "копирайтер*", "монтаж видео", "ищу работу", "резюме", "#резюме",
    "исполнитель найден", "заказ закрыт", "fulltime", "full time", "фуллтайм*",
    "полный рабочий день", "контент менеджер*",
)

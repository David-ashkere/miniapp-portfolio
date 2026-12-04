import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

CHANNELS = Path(__file__).with_name("channels.json")
USER_AGENT = "Freelance OS/1.0 (local reader for publicly available project feeds)"
HANDLE = re.compile(r"(?<![\w@/])@([a-zA-Z][a-zA-Z0-9_]{3,31})(?![\w@]|\.[a-zA-Z0-9])")
CHANNEL_NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{4,31}")
SYSTEM_HANDLES = {"telegram", "durov", "botfather", "spaminfo", "stickers", "premium", "wallet", "gif", "vid", "pic"}
PROMO_LINE = re.compile(
    r"подписывай|подпиш|наш[аи]? канал|другие каналы|больше вакансий|разместить (?:ваканс|объявлен|пост)|публикация ваканс|"
    r"по рекламе|реклама[\s:·]|для реклам|реклам[аые] и партн|админ(?:истратор)?(?: канала|\s*[:—–])|"
    r"модератор канала|правила канала|источник[:\s]|оригинал[:\s]|"
    r"портфолио\s*[:—–]|пробуйте\s+@|разв[её]ртывать.+через\s+@", re.I
)
CONTACT_LINE = re.compile(r"контакт|писать|напишите|пишите|отклик|связь|зв[’']язок|\bлс\b", re.I)
MONEY = re.compile(
    r"(?im)(?:бюджет|оплата|цена|вартість|budget)\s*[:：]\s*([^\n]{1,70})"
    r"|((?:до\s+|от\s+)?\d[\d ,.\u00a0]*(?:[–-]\s*\d[\d ,.\u00a0]*)?\s*(?:₽|руб\.?|грн\.?|₴|USD|EUR))"
)


@dataclass(frozen=True)
class Order:
    source: str
    title: str
    description: str
    url: str
    published: datetime
    budget: str = ""
    contacts: tuple = ()
    tags: tuple = ()
    project_url: str = ""


def fetch(url):
    with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=10) as response:
        return BeautifulSoup(response.read(), "html.parser")


def date_of(node):
    if node and node.get("datetime"):
        try:
            return datetime.fromisoformat(node["datetime"]).astimezone(timezone.utc)
        except ValueError:
            pass
    return None


def budget_of(text):
    match = MONEY.search(text)
    if not match:
        return ""
    value = (match[1] or match[2]).strip().replace("`", "")
    return value if re.search(r"\d", value) else ""


def contacts_of(text, channel):
    seen = {channel.casefold(), *SYSTEM_HANDLES}
    contacts = []
    lines = [PROMO_LINE.split(line, maxsplit=1)[0] for line in text.splitlines()]
    for line in sorted(lines, key=lambda line: not CONTACT_LINE.search(line)):
        for handle in HANDLE.findall(line):
            key = handle.casefold()
            if key not in seen and not key.endswith("bot"):
                contacts.append("@" + handle)
                seen.add(key)
    return tuple(contacts)


def read_channels():
    return json.loads(CHANNELS.read_text(encoding="utf-8-sig"))


def telegram(channel):
    if not CHANNEL_NAME.fullmatch(channel):
        raise ValueError("Недопустимое имя канала")
    page = fetch(f"https://t.me/s/{channel}")
    posts = page.select(".tgme_widget_message[data-post]")
    orders = []
    for post in posts:
        body = post.select_one(".tgme_widget_message_text")
        published = date_of(post.select_one("time[datetime]"))
        post_id = post["data-post"].split("/")
        if (not body or not published or len(post_id) != 2 or not post_id[1].isdigit()
                or post_id[0].casefold() != channel.casefold()):
            continue
        for line_break in body.find_all("br"):
            line_break.replace_with("\n")
        text = "\n".join(line.strip() for line in body.get_text().splitlines()
                         if line.strip() and not re.fullmatch(r"[\W_]*Kwork Бот", line.strip(), re.I))
        if not text:
            continue
        contacts = contacts_of(text, channel)
        project_url = ""
        for link in post.select("a[href]"):
            parts = urlsplit(link["href"])
            if parts.hostname in {"kwork.ru", "www.kwork.ru", "freelancehunt.com", "www.freelancehunt.com"} and re.search(r"/(?:projects?|offer)/", parts.path):
                project_url = urlunsplit(("https", parts.hostname.removeprefix("www."), parts.path.rstrip("/"), "", ""))
                break
        budget = budget_of(text)
        if channel.lower() == "kwork_market" and re.fullmatch(r"[\d\s–-]+", budget):
            budget += " ₽"
        orders.append(Order(f"@{channel}", text.splitlines()[0][:130], text,
                            f"https://t.me/{channel}/{post_id[1]}", published,
                            budget, contacts, project_url=project_url))
    if not orders:
        raise ValueError("Публичная лента недоступна или пуста")
    return orders


def collect(channels=None):
    if channels is None:
        channels = read_channels()

    def check(channel):
        name = f"@{channel}"
        try:
            orders = telegram(channel)
            return name, orders, f"постов: {len(orders)}"
        except Exception as error:
            logging.warning("%s: %s", name, error)
            return name, [], "недоступен"

    with ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(check, channels))

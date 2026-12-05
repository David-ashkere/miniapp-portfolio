import asyncio
import json
import logging
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import config
from sources import CHANNEL_NAME, Order, budget_of, contacts_of

SESSION = Path(__file__).with_name("tg_user.session")
SESSION_LOCK = SESSION.with_name("tg_session_lock.session")
CHAT_LIST = SESSION.with_name("chats.json")
PROJECT_POST = re.compile(
    r"#(?:ищу|заказ|фриланс)\b|\bбюджет\s*[:—]|"
    r"\b(?:ищ[еу]м?|нуж(?:ен|на|но|ны)|требуется)\s+(?:разработчик|исполнител|программист|сделать|написать|разработать)",
    re.I,
)


class TelegramUnavailable(RuntimeError):
    pass


def credentials_valid(api_id, api_hash):
    return bool(re.fullmatch(r"[1-9][0-9]{0,9}", api_id)
                and re.fullmatch(r"[a-fA-F0-9]{32}", api_hash)
                and int(api_id) <= 2_147_483_647)


def run_session(operation, *, login=False):
    settings = config.load_settings()
    api_id, api_hash = settings["TG_API_ID"], settings["TG_API_HASH"]
    if not credentials_valid(api_id, api_hash) or (not login and not SESSION.is_file()):
        raise TelegramUnavailable("Не авторизован. Запустите tg_chats_login.bat.")
    try:
        from telethon import TelegramClient
        from telethon.errors import RPCError
    except ImportError as error:
        raise TelegramUnavailable("Установите Telethon через tg_chats_login.bat.") from error

    async def use_client():
        client = TelegramClient(str(SESSION), int(api_id), api_hash, timeout=8,
                                connection_retries=1, request_retries=0, flood_sleep_threshold=0)
        try:
            await asyncio.wait_for(client.connect(), 15)
            if not login and not await asyncio.wait_for(client.is_user_authorized(), 10):
                raise TelegramUnavailable("Сессия истекла. Запустите tg_chats_login.bat.")
            if login:
                return await operation(client)
            return await asyncio.wait_for(operation(client), 210)
        finally:
            await client.disconnect()

    with closing(sqlite3.connect(SESSION_LOCK, timeout=1)) as guard:
        try:
            guard.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            raise TelegramUnavailable("Сессия Telegram занята. Повторите через минуту.") from error
        try:
            return asyncio.run(use_client())
        except (RPCError, OSError, TimeoutError, sqlite3.Error) as error:
            raise TelegramUnavailable(f"Telegram недоступен ({type(error).__name__}).") from error
        finally:
            guard.rollback()


def read_chat_list():
    names = json.loads(CHAT_LIST.read_text(encoding="utf-8-sig"))
    if not isinstance(names, list):
        raise ValueError("chats.json должен содержать список имён.")
    valid = {}
    for name in names:
        if isinstance(name, str) and CHANNEL_NAME.fullmatch(name):
            valid.setdefault(name.casefold(), name)
        else:
            logging.warning("Пропущено недопустимое имя в chats.json")
    return list(valid.values())


async def read_chats(client, *, chat_limit=None):
    from telethon.errors import FloodWaitError, RPCError

    results = []
    for name in read_chat_list()[:chat_limit]:
        orders, count = [], 0
        try:
            async with asyncio.timeout(8):
                entity = await client.get_entity(name)
                if not getattr(entity, "megagroup", False) or not getattr(entity, "username", None):
                    raise ValueError("Публичная супергруппа не найдена")
                async for message in client.iter_messages(entity, limit=15):
                    count += 1
                    body = (message.message or "").strip()
                    if message.date and PROJECT_POST.search(body):
                        orders.append(Order(
                            source=f"@{name}", title=body.splitlines()[0][:130], description=body,
                            url=f"https://t.me/{name}/{message.id}", published=message.date,
                            budget=budget_of(body), contacts=contacts_of(body, name),
                        ))
            report = f"прочитано: {count}, заявок: {len(orders)}"
        except FloodWaitError:
            results.append((f"Чат @{name}", orders, "Telegram ограничил чтение, проверка отложена"))
            break
        except (RPCError, OSError, ValueError, TimeoutError) as error:
            logging.info("Telegram-чат @%s пропущен (%s)", name, type(error).__name__)
            report = "чат недоступен"
        results.append((f"Чат @{name}", orders, report))
    return results


def collect_chats():
    if not SESSION.is_file():
        return []
    try:
        return run_session(read_chats)
    except TelegramUnavailable as error:
        logging.info("Telegram-чаты: %s", error)
        return []

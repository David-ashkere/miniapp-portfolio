import re
from contextlib import closing
from datetime import datetime, timedelta, timezone

from tg_chats import TelegramUnavailable

MOSCOW = timezone(timedelta(hours=3))


def init_db(db):
    db.execute("""CREATE TABLE IF NOT EXISTS sent_contacts (
        contact TEXT PRIMARY KEY, peer_id INTEGER NOT NULL UNIQUE,
        day TEXT NOT NULL, state TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS telegram_send_state (
        reason TEXT PRIMARY KEY
    )""")


def check_order(order, settings, now):
    if order["status"] not in {"new", "active"}:
        raise TelegramUnavailable("Отправка доступна для новых заказов и заказов в работе.")
    if not 9 <= now.hour < 22:
        raise TelegramUnavailable("Отправка доступна с 09:00 до 22:00 по Москве.")
    if order["score"] < int(settings["TG_MIN_SCORE"]):
        raise TelegramUnavailable("Рейтинг заказа ниже порога в настройках.")


def reserve_contact(connect, contact, peer_id, day, limit):
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM telegram_send_state LIMIT 1").fetchone():
            raise TelegramUnavailable("Отправка из радара остановлена после ограничения Telegram.")
        if db.execute("SELECT 1 FROM sent_contacts WHERE contact = ? OR peer_id = ?",
                      (contact, peer_id)).fetchone():
            raise TelegramUnavailable("Этот контакт уже есть в журнале отправок.")
        if db.execute("SELECT COUNT(*) FROM sent_contacts WHERE day = ?", (day,)).fetchone()[0] >= limit:
            raise TelegramUnavailable("Дневной лимит отправок исчерпан.")
        db.execute("INSERT INTO sent_contacts VALUES (?, ?, ?, 'pending')", (contact, peer_id, day))


async def send_confirmed(client, connect, order, contact, message, settings, *, now=None):
    from telethon.errors import PeerFloodError
    from telethon.tl.types import User

    now = now or datetime.now(MOSCOW)
    if not re.fullmatch(r"@[a-zA-Z][a-zA-Z0-9_]{3,31}", contact) or contact not in order["contacts"].split():
        raise TelegramUnavailable("Контакт указан неверно или отсутствует в заказе.")
    check_order(order, settings, now)
    if not message.strip() or len(message) > 4096:
        raise TelegramUnavailable("Отклик должен содержать от 1 до 4096 символов.")
    key = contact.casefold()
    peer_id = None
    reserved = False
    try:
        with closing(connect()) as db:
            if db.execute("SELECT 1 FROM telegram_send_state LIMIT 1").fetchone():
                raise TelegramUnavailable("Отправка из радара остановлена после ограничения Telegram.")
        peer = await client.get_entity(contact)
        if not isinstance(peer, User) or peer.bot or peer.deleted or peer.is_self:
            raise TelegramUnavailable("Telegram не подтвердил личный аккаунт получателя.")
        peer_id = peer.id
        if await client.get_messages(peer, limit=1):
            raise TelegramUnavailable("У вас уже есть переписка с этим контактом.")
        reserve_contact(connect, key, peer_id, now.date().isoformat(), min(10, int(settings["TG_DAILY_LIMIT"])))
        reserved = True
        await client.send_message(peer, message)
    except PeerFloodError:
        with closing(connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO telegram_send_state VALUES ('PeerFloodError')")
            if reserved:
                db.execute("DELETE FROM sent_contacts WHERE contact = ? AND state = 'pending'", (key,))
        try:
            await client.send_message("me", "Telegram ограничил отправку. Freelance OS остановил отправку откликов из панели.")
        except Exception:
            pass
        raise TelegramUnavailable("Telegram ограничил отправку. Новые отправки из панели остановлены.") from None
    with closing(connect()) as db, db:
        db.execute("UPDATE sent_contacts SET state = 'sent' WHERE contact = ?", (key,))
        db.execute("UPDATE orders SET status = 'replied', reply_draft = NULL WHERE id = ? AND status IN ('new', 'active')",
                   (order["id"],))

import hashlib
import json
import logging
import os
import re
import sqlite3
import sys
import webbrowser
from contextlib import closing
from datetime import datetime
from functools import partial
from pathlib import Path
from threading import Event, Lock, Thread
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from flask import Flask, abort, jsonify, render_template, request, send_from_directory, url_for
from werkzeug.serving import make_server

import config
from scorer import DIRECT_BONUS, draft, score
from sources import CHANNELS, CHANNEL_NAME, collect, contacts_of, read_channels, telegram
from tg_chats import SESSION, TelegramUnavailable, collect_chats, credentials_valid, run_session
from tg_sender import init_db as init_tg_db, send_confirmed

DB_PATH = Path(__file__).with_name("radar.db")
DIST = DB_PATH.parent.parent / "portfolio" / "dist"
PORT = int(os.getenv("FREELANCE_OS_PORT", "8080"))
ORIGIN = f"http://127.0.0.1:{PORT}"
STATUSES = {"new": "Новые", "active": "В работе", "replied": "Откликнулся", "hidden": "Скрытые"}
app = Flask(__name__)
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
app.config["MAX_CONTENT_LENGTH"] = 16_384
lock, wake = Lock(), Event()
settings_lock = Lock()
progress = {"running": False, "last": "", "revision": 0, "total": 0, "sources": {}, "error": ""}


def connect():
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY, url TEXT NOT NULL UNIQUE, fingerprint TEXT NOT NULL UNIQUE,
            project_url TEXT UNIQUE, source TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
            budget TEXT NOT NULL, contacts TEXT NOT NULL, tags TEXT NOT NULL, published TEXT NOT NULL,
            score INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'new', reply_draft TEXT
        )""")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            for order in db.execute("SELECT id, source, description FROM orders WHERE source LIKE '@%'").fetchall():
                contacts = contacts_of(order["description"], order["source"][1:])
                db.execute("UPDATE orders SET contacts = ?, score = min(100, score + ?) WHERE id = ?",
                           (" ".join(contacts), DIRECT_BONUS if contacts else 0, order["id"]))
            db.execute("PRAGMA user_version = 1")
        if "reply_draft" not in {column["name"] for column in db.execute("PRAGMA table_info(orders)")}:
            db.execute("ALTER TABLE orders ADD COLUMN reply_draft TEXT")
        init_tg_db(db)


def regenerate_new_drafts():
    settings = config.load_settings()
    with closing(connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        orders = db.execute("SELECT id, title, description, reply_draft FROM orders WHERE status = 'new'").fetchall()
        for order in orders:
            reply = draft(order["title"], order["description"], settings)
            if order["reply_draft"] != reply:
                db.execute("UPDATE orders SET reply_draft = ? WHERE id = ?", (reply, order["id"]))
    return len(orders)


def send_bot_message(settings, message):
    token, chat_id = settings["BOT_TOKEN"].strip(), settings["CHAT_ID"].strip()
    if not token or not chat_id:
        return "Заполните токен бота и ID чата."
    if not re.fullmatch(r"[0-9]+:[a-zA-Z0-9_-]+", token):
        return "Некорректный формат токена бота."
    data = urlencode({"chat_id": chat_id, "text": message}).encode()
    try:
        with urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=10) as response:
            result = json.load(response)
    except HTTPError as error:
        try:
            with error:
                result = json.load(error)
        except (OSError, ValueError):
            return f"Telegram вернул HTTP {error.code}."
    except (OSError, ValueError):
        return "Не удалось получить ответ от Telegram."
    if not isinstance(result, dict):
        return "Не удалось прочитать ответ Telegram."
    if result.get("ok") is True:
        return ""
    description = str(result.get("description", "неизвестная ошибка")).replace(token, "[токен]")
    return f"Telegram: {description[:250]}"


def refresh(channels=None):
    reports = {}
    total = 0
    settings = config.load_settings()
    results = collect(channels)
    if channels is None:
        results += collect_chats()
    for name, orders, report in results:
        added = []
        with closing(connect()) as db, db:
            for order in orders:
                rating = score(order)
                if rating < 48:
                    continue
                normalized = " ".join(re.findall(r"\w+", order.description.casefold()))
                fingerprint = hashlib.sha256(normalized.encode()).hexdigest()
                contacts = " ".join(order.contacts)
                inserted = db.execute("""INSERT OR IGNORE INTO orders
                    (url, fingerprint, project_url, source, title, description, budget, contacts, tags, published, score)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (order.url, fingerprint, order.project_url or None, order.source, order.title, order.description,
                     order.budget, contacts, ", ".join(order.tags), order.published.isoformat(),
                     rating)).rowcount
                if inserted:
                    added.append((order, rating))
                elif contacts:
                    db.execute("UPDATE orders SET contacts = ?, score = ? WHERE url = ? AND contacts <> ?",
                               (contacts, rating, order.url, contacts))
                    db.execute("""UPDATE orders SET contacts = ?, score = max(score, ?)
                        WHERE contacts = '' AND (project_url = ? OR fingerprint = ?)""",
                               (contacts, rating, order.project_url or None, fingerprint))
        total += len(added)
        reports[name] = f"{report}, новых: {len(added)}" if orders else report
        for order, rating in added:
            if settings["BOT_TOKEN"] and settings["CHAT_ID"] and rating >= 75:
                error = send_bot_message(settings, f"{rating}/100 · {order.title}\n{order.budget or 'Бюджет не указан'}\n{order.url}")
                if error:
                    logging.warning("Не удалось отправить уведомление: %s", error)
    return total, reports


def worker():
    while True:
        with lock:
            wake.clear()
            progress["running"] = True
        try:
            total, reports = refresh()
            with lock:
                progress.update(total=total, sources=reports, error="")
        except Exception:
            logging.exception("Сбой обновления радара")
            with lock:
                progress["error"] = "Обновление не завершилось. Подробности в окне радара."
        finally:
            with lock:
                progress.update(running=False, last=datetime.now().strftime("%d.%m %H:%M"))
                progress["revision"] += 1
        wake.wait(600)


@app.get("/")
def index():
    tab = request.args.get("tab", "orders")
    settings = config.load_settings()
    status = request.args.get("status", "new")
    if status not in STATUSES:
        status = "new"
    sort = request.args.get("sort", "score")
    direct = request.args.get("direct") == "1"
    order_by = "published DESC, score DESC" if sort == "date" else "score DESC, published DESC"
    orders = []
    if tab not in {"settings", "sales"}:
        direct_clause = "AND contacts <> ''" if direct else ""
        with closing(connect()) as db:
            orders = db.execute(f"SELECT * FROM orders WHERE status = ? {direct_clause} ORDER BY {order_by}", (status,)).fetchall()
    url = settings["PORTFOLIO_URL"].strip()
    published = config.valid_portfolio_url(url)
    return render_template("index.html", orders=orders, statuses=STATUSES, status=status, sort=sort, direct=direct,
                           tab=tab, published=published, channels=read_channels() if tab == "settings" else [],
                           portfolio=url if published else url_for("demo"), owner=config.OWNER_NAME,
                           settings=settings, draft=partial(draft, settings=settings),
                           tg_session_exists=SESSION.is_file(),
                           telegram_href=lambda name, text: f"https://t.me/{name[1:]}?{urlencode({'text': text})}")


def submitted_settings():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Некорректный формат настроек.")
    changes = {}
    for field in config.SETTINGS_FIELDS:
        if field not in data:
            continue
        value = data[field]
        if not isinstance(value, str) or len(value) > 2048 or any(ord(char) < 32 for char in value):
            raise ValueError(f"Некорректное значение {field}.")
        if field not in {"BOT_TOKEN", "TG_API_HASH"} or value.strip():
            changes[field] = value.strip()
    if data.get("clear_token") is True:
        changes["BOT_TOKEN"] = ""
    url = changes.get("PORTFOLIO_URL", "")
    if url and not config.valid_portfolio_url(url):
        raise ValueError("Введите адрес портфолио, начинающийся с https:// или http://.")
    handle = changes.get("TELEGRAM_HANDLE", "").removeprefix("@")
    if handle and not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{3,31}", handle):
        raise ValueError("Введите имя пользователя Telegram, например @username.")
    if "TELEGRAM_HANDLE" in changes:
        changes["TELEGRAM_HANDLE"] = handle
    api_id, api_hash = changes.get("TG_API_ID", ""), changes.get("TG_API_HASH", "")
    if (api_id or api_hash) and not credentials_valid(api_id or "1", api_hash or "0" * 32):
        raise ValueError("Проверьте API ID и API hash в настройках Telegram.")
    for field, low, high in (("TG_DAILY_LIMIT", 1, 10), ("TG_MIN_SCORE", 0, 100)):
        if field in changes:
            value = changes[field]
            if not re.fullmatch(r"[0-9]{1,3}", value) or not low <= int(value) <= high:
                raise ValueError(f"{field} должен быть от {low} до {high}.")
    return changes


@app.post("/api/settings")
def save_settings():
    try:
        with settings_lock:
            changes = submitted_settings()
            previous = config.load_settings()
            if any(field in changes and changes[field] != previous[field] for field in ("PORTFOLIO_URL", "TELEGRAM_HANDLE")):
                with closing(connect()) as db, db:
                    db.execute("UPDATE orders SET reply_draft = NULL WHERE reply_draft IS NOT NULL")
            config.write_json(config.SETTINGS_PATH, config.load_overrides() | changes)
            effective = config.load_settings()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except OSError:
        return jsonify(error="Не удалось сохранить настройки."), 500
    return jsonify(message="Настройки сохранены.", has_token=bool(effective["BOT_TOKEN"]),
                   has_tg_hash=bool(effective["TG_API_HASH"]))


@app.get("/api/tg/status")
def tg_status():
    try:
        user = run_session(lambda client: client.get_me())
    except TelegramUnavailable as error:
        return jsonify(message=str(error))
    if user is None:
        return jsonify(message="Не авторизован. Запустите tg_chats_login.bat.")
    label = f"@{user.username}" if user.username else (user.first_name or str(user.id))
    return jsonify(message=f"Подключён ({label})")


@app.post("/api/tg/test")
def tg_test():
    try:
        run_session(lambda client: client.send_message("me", "Freelance OS: Telegram подключён."))
    except TelegramUnavailable as error:
        return jsonify(error=str(error)), 400
    return jsonify(message="Тестовое сообщение отправлено в «Избранное».")


@app.post("/api/orders/<int:order_id>/send-telegram")
def tg_send(order_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("confirmed") is not True:
        return jsonify(error="Подтвердите отправку конкретному контакту."), 400
    contact, message = data.get("contact"), data.get("message")
    if not isinstance(contact, str) or not isinstance(message, str):
        return jsonify(error="Укажите контакт и текст отклика."), 400
    with closing(connect()) as db:
        order = db.execute("SELECT id, score, status, contacts FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order is None:
        abort(404)
    try:
        settings = config.load_settings()
        run_session(lambda client: send_confirmed(client, connect, order, contact, message, settings))
    except (ValueError, TelegramUnavailable) as error:
        return jsonify(error=str(error)), 400
    return jsonify(message="Отклик отправлен.")


@app.post("/api/settings/test-bot")
def test_bot():
    try:
        settings = config.load_settings() | submitted_settings()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    error = send_bot_message(settings, "Freelance OS: проверка уведомлений прошла успешно.")
    if error:
        return jsonify(error=error), 400
    return jsonify(message="Тестовое сообщение отправлено.")


@app.post("/api/channels")
def edit_channels():
    data = request.get_json(silent=True)
    channel = data.get("channel") if isinstance(data, dict) else None
    action = data.get("action") if isinstance(data, dict) else None
    channel = channel.strip().removeprefix("@") if isinstance(channel, str) else ""
    if not CHANNEL_NAME.fullmatch(channel) or action not in ("add", "remove"):
        return jsonify(error="Введите имя канала, например @kwork_market."), 400
    try:
        with settings_lock:
            channels = read_channels()
            exists = any(name.casefold() == channel.casefold() for name in channels)
            if action == "add" and not exists:
                try:
                    telegram(channel)
                except (URLError, OSError, ValueError):
                    return jsonify(error="От этого канала не удалось получить публичные посты."), 400
                channels.append(channel)
            elif action == "add":
                return jsonify(error="Канал уже есть в списке."), 409
            else:
                channels = [name for name in channels if name.casefold() != channel.casefold()]
            config.write_json(CHANNELS, channels)
    except (OSError, ValueError):
        return jsonify(error="Не удалось сохранить список каналов."), 500
    return jsonify(channels=channels)


@app.get("/demo/", defaults={"asset": "index.html"})
@app.get("/demo/<path:asset>")
def demo(asset):
    return send_from_directory(DIST, asset)


@app.get("/api/progress")
def refresh_progress():
    with lock:
        return jsonify(progress)


@app.before_request
def local_writes():
    if request.method == "POST" and request.headers.get("X-Freelance-OS") != "1":
        abort(403)


@app.post("/api/refresh")
def manual_refresh():
    with lock:
        if not progress["running"]:
            progress["running"] = True
            wake.set()
    return "", 202


@app.post("/api/orders/<int:order_id>")
def change_status(order_id):
    data = request.get_json(silent=True)
    new_status = data.get("status") if isinstance(data, dict) else None
    if not isinstance(new_status, str) or new_status not in STATUSES:
        abort(400)
    with closing(connect()) as db, db:
        if not db.execute("UPDATE orders SET status = ?, reply_draft = NULL WHERE id = ?", (new_status, order_id)).rowcount:
            abort(404)
    return "", 204


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    init_db()
    regenerate_new_drafts()
    server = make_server("127.0.0.1", PORT, app, threaded=True)
    Thread(target=worker, daemon=True).start()
    if "--open" in sys.argv:
        Thread(target=webbrowser.open, args=(ORIGIN,), daemon=True).start()
    print(f"Freelance OS: {ORIGIN}", flush=True)
    server.serve_forever()

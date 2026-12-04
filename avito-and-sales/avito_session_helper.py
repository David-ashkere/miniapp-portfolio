import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

MESSENGER = "https://www.avito.ru/profile/messenger"
PROFILE_DIR = Path(__file__).with_name(".chrome-avito")
# shortcut: markers may vary by account, adjust these selectors after checking the inbox manually
THREADS = (
    'a[href*="/profile/messenger/channel/"], '
    '[data-marker="messenger/channel"], [data-marker^="channel-list/channel("]'
)
UNREAD = (
    '[data-marker*="unread" i], [aria-label*="непрочитан" i], [title*="непрочитан" i]'
)


def draft(preview, portfolio_url=""):
    text = Path(__file__).with_name("avito_replies.md").read_text(encoding="utf-8")
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    replies = dict(zip(parts[1::2], (body.strip() for body in parts[2::2])))
    if re.search(r"дорого|дешевле|скидк", preview, re.I):
        answer = replies["«Дорого»"]
    elif re.search(r"подумаю|посоветуюсь", preview, re.I):
        answer = replies["«Подумаю»"]
    elif re.search(r"цен[ауе]|стоим|сколько|бюджет", preview, re.I):
        answer = replies["Расчёт стоимости"]
    else:
        answer = replies["Первый ответ за две минуты"]
    if portfolio_url:
        body, separator, question = answer.rpartition(". ")
        if separator and question.endswith("?"):
            return f"{body}.\nПортфолио — {portfolio_url}\n{question}"
    return answer


def read_inbox(page, portfolio_url=""):
    url = urlsplit(page.url)
    if url.hostname not in {"avito.ru", "www.avito.ru"} or url.path.rstrip("/") != "/profile/messenger":
        print("Откройте список сообщений Авито вручную и повторите запуск.")
        return 0
    rows = page.locator(THREADS).all()
    if not rows:
        print("Список пуст, ещё загружается или интерфейс Авито изменился. Проверьте его вручную.")
        return 0
    count = 0
    for row in rows:
        label = " ".join(row.get_attribute(attr, timeout=3000) or "" for attr in ("aria-label", "title"))
        if not (re.search(r"непрочитан", label, re.I) or row.locator(UNREAD).count()):
            continue
        preview = " ".join(row.inner_text(timeout=3000).split())[:400]
        print(f"\nДиалог {count + 1} — {preview}\nЧерновик — {draft(preview, portfolio_url)}")
        count += 1
    print(f"\nНепрочитанных среди видимых диалогов: {count}.")
    return count


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "radar"))
    import config

    portfolio_url = config.load_settings()["PORTFOLIO_URL"]
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        print("Установите Playwright в окружение проекта по инструкции START_HERE.md.")
        return 1

    try:
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                PROFILE_DIR, channel="chrome", headless=False,
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.goto(MESSENGER, wait_until="domcontentloaded", timeout=15_000)
                input("При необходимости войдите вручную. Откройте список чатов и нажмите Enter здесь. ")
                read_inbox(page, portfolio_url if config.valid_portfolio_url(portfolio_url) else "")
            finally:
                context.close()
    except (Error, EOFError) as error:
        print(f"Не удалось прочитать список. Проверьте Chrome и откройте сообщения вручную. ({type(error).__name__})")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import urlopen

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = Path(__file__).with_name("screenshots")
SCREENSHOT_NAMES = (
    "01_miniapp_booking.png",
    "02_miniapp_ai.png",
    "03_miniapp_crm.png",
    "04_portfolio_hero.png",
)
sys.path.insert(0, str(ROOT / "radar"))
import config


@contextmanager
def local_preview():
    portfolio = ROOT / "portfolio"
    if not (portfolio / "dist" / "index.html").is_file():
        raise RuntimeError("Сначала соберите портфолио командой npm run build.")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    server = subprocess.Popen(
        ["node", str(portfolio / "node_modules/vite/bin/vite.js"), "preview",
         "--host", "127.0.0.1", "--port", str(port), "--strictPort"],
        cwd=portfolio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and server.poll() is None:
            try:
                with urlopen(url, timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                time.sleep(0.25)
        else:
            raise RuntimeError("Не удалось запустить локальный Vite Preview.")
        yield url
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def capture(browser, url):
    context = browser.new_context(viewport={"width": 1280, "height": 960}, locale="ru-RU")
    try:
        page = context.new_page()
        page.set_default_timeout(8_000)
        page.set_default_navigation_timeout(15_000)
        parts = urlsplit(url)
        params = dict(parse_qsl(parts.query))
        for key in ("mode", "niche", "brand"):
            params.pop(key, None)
        hero = urlunsplit(parts._replace(query=urlencode(params), fragment=""))
        demo = urlunsplit(parts._replace(
            query=urlencode(params | {"mode": "demo", "niche": "detailing"}), fragment="",
        ))

        def open_page(address):
            response = page.goto(address, wait_until="domcontentloaded")
            if not response or not response.ok:
                raise RuntimeError(f"Портфолио вернуло HTTP {response.status if response else 'без ответа'}.")
            page.evaluate("document.fonts.ready")

        def picture():
            return page.screenshot(type="png", animations="disabled")

        open_page(hero)
        page.get_by_role("heading", level=1).wait_for()
        hero_picture = picture()
        open_page(demo)
        page.get_by_role("button", name="Запись", exact=True).wait_for()
        page.get_by_label("Услуга").select_option(label="Химчистка салона")
        page.locator(".dates button").nth(1).click()
        page.get_by_role("button", name="11:00", exact=True).click()
        booking_picture = picture()

        page.get_by_label("Имя", exact=True).fill("Тестовая запись")
        page.get_by_label("Telegram или телефон").fill("Демо-контакт")
        page.get_by_role("button", name="Записаться", exact=True).click()
        page.get_by_text("Запись сохранена", exact=False).wait_for()

        page.get_by_role("button", name="ИИ-менеджер", exact=True).click()
        page.get_by_role("button", name="Сколько стоит химчистка?").click()
        page.get_by_role("button", name="Записаться на эту услугу").wait_for()
        ai_picture = picture()

        page.get_by_role("button", name="Кабинет (CRM)", exact=True).click()
        page.get_by_text("Тестовая запись", exact=False).wait_for()
        return booking_picture, ai_picture, picture(), hero_picture
    finally:
        context.close()


def main():
    url = config.load_settings()["PORTFOLIO_URL"].strip()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            pictures = None
            if config.valid_portfolio_url(url):
                try:
                    pictures = capture(browser, url)
                    print("Источник: опубликованное портфолио.")
                except (Error, RuntimeError) as error:
                    reason = str(error) if isinstance(error, RuntimeError) else type(error).__name__
                    print(f"Публичное портфолио недоступно для съёмки ({reason}). Используем локальную сборку.")
            if pictures is None:
                with local_preview() as local_url:
                    pictures = capture(browser, local_url)
                print("Источник: локальная сборка Vite.")
        finally:
            browser.close()
    SCREENSHOTS.mkdir(exist_ok=True)
    for name, picture in zip(SCREENSHOT_NAMES, pictures):
        destination = SCREENSHOTS / name
        destination.write_bytes(picture)
        print(f"{destination.name} — {len(picture)} байт")


if __name__ == "__main__":
    main()

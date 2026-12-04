import argparse
import random
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, TimeoutError as PlaywrightTimeout, sync_playwright

from avito_session_helper import MESSENGER, THREADS, UNREAD
from avito_session_helper import draft as draft_reply
from make_screenshots import ROOT, SCREENSHOTS, SCREENSHOT_NAMES, config

SALES = Path(__file__).parent
PROFILE = SALES / "avito_profile"
FORM_URL = "https://www.avito.ru/additem"
AVITO_HOSTS = {"www.avito.ru", "avito.ru"}
FIELD_SELECTORS = {
    "title": 'input[name="title"], input[data-marker*="title" i], [data-marker*="title" i] input',
    "description": 'textarea[name="description"], textarea[data-marker*="description" i], [data-marker*="description" i] textarea',
    "price": 'input[name="price"], input[data-marker*="price" i], [data-marker*="price" i] input',
}
FIELD_LABELS = {
    "title": r"заголовок|название (?:объявления|услуги)|^название$",
    "description": r"описание",
    "price": r"^(?:цена|стоимость)(?: услуги)?(?:\s*[,:(₽*]|\s*$)",
}
ADDRESS = re.compile(r"^(?:(?:введите|укажите)\s+)?(?:адрес|город|место оказания|локация)(?=[\s:,*]|$)(?!\s+сайта)", re.I)
PROMOTION = re.compile(
    r"^(?!(?:(?:продолжить|разместить) )?без(?:\s|$)).*?"
    r"(?:продвижен|подня(?:ть|тие)|выдел(?:ить|ение)|xl[ -]|платн\w* услуг)", re.I,
)
FREE_OPTION = re.compile(r"^(?:разместить без услуг|продолжить без продвижения|без продвижения|без услуг)$", re.I)
FINAL_BUTTON = re.compile(r"^(?:разместить(?: объявление)?(?: без услуг)?|опубликовать(?: объявление)?)$", re.I)
PAYMENT_LABEL = r"\b(?:итого(?:\s+к оплате)?|к оплате|к списанию|спишется|стоимость размещения|плата за размещение|сумма списания)\b"
PAYMENT_AMOUNT = r"(?P<amount>\d(?:[\d \u00a0\u202f]*\d)?(?:[.,]\d{1,2})?)\s*(?:₽|руб\.?|RUB)"


def wait_between_actions():
    time.sleep(random.uniform(1.0, 2.5))


def read_credentials():
    env_file = ROOT / ".env"
    values = {}
    if env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() in {"AVITO_LOGIN", "AVITO_PASSWORD"}:
                value = value.strip()
                if len(value) >= 2 and value[0] in {"'", '"'} and value[0] == value[-1]:
                    value = value[1:-1]
                values[key.strip()] = value
    return values


def read_ads(settings):
    source = (SALES / "avito_ads.md").read_text(encoding="utf-8")
    sections = re.split(r"^## (.+)$", source, flags=re.M)
    ads = []
    for title, body in zip(sections[1::2], sections[2::2]):
        amount = re.search(r"^\*\*Цена\s+(?:от\s+)?([\d\s]+)\s*₽\*\*$", body, re.M | re.I)
        if not amount:
            continue
        description = body[amount.end():].strip()
        for field in ("PORTFOLIO_URL", "TELEGRAM_HANDLE"):
            description = description.replace("{{" + field + "}}", settings[field])
        description = re.sub(r"^\s*#{1,6}\s+", "", description, flags=re.M)
        description = description.replace("**", "").replace("__", "")
        ads.append({"title": title.replace("**", "").strip(), "description": description,
                    "price": "".join(amount[1].split())})
    if len(ads) != 3:
        raise ValueError("Ожидались три объявления с ценами в avito_ads.md.")
    return ads


def reply_for(preview, settings):
    portfolio = settings["PORTFOLIO_URL"]
    return draft_reply(preview, portfolio if config.valid_portfolio_url(portfolio) else "")


def on_avito(page):
    address = urlsplit(page.url)
    return address.scheme == "https" and address.hostname in AVITO_HOSTS


def at_inbox(page):
    return on_avito(page) and urlsplit(page.url).path.rstrip("/") == "/profile/messenger"


def open_avito(page, url):
    response = page.goto(url, wait_until="domcontentloaded")
    if not on_avito(page):
        raise RuntimeError("Открылась страница вне avito.ru. Продолжите проверку вручную.")
    if response and response.status == 429:
        raise RuntimeError("Авито ограничило частоту запросов. Работа остановлена.")
    return response


def inbox_ready(page):
    return at_inbox(page) and (
        page.locator(THREADS).count()
        or page.get_by_text(re.compile(r"нет (сообщений|диалогов)|сообщений пока нет|начните общение", re.I)).count()
    )


def authorize(page):
    open_avito(page, MESSENGER)
    try:
        page.locator(THREADS).first.wait_for(state="visible", timeout=2500)
    except Error:
        pass
    if inbox_ready(page):
        return
    password = page.locator('input[type="password"]:visible').first
    login = page.locator('input[name="login"]:visible, input[name="phone"]:visible, input[type="tel"]:visible').first
    login_button = page.get_by_role("button", name=re.compile(r"^Войти(?: в аккаунт)?$", re.I)).filter(visible=True).first
    if not password.is_visible() and not login.is_visible() and login_button.count() and on_avito(page):
        if login_button.evaluate("(button) => !button.form"):
            login_button.click()
            try:
                page.locator('input[type="password"]:visible, input[type="tel"]:visible').first.wait_for(timeout=2500)
            except Error:
                pass
    fields = read_credentials()
    login_is_open = re.search(r"/(?:login|auth)(?:/|$)", urlsplit(page.url).path, re.I)
    if fields and on_avito(page) and (login_is_open or password.is_visible()):
        if fields.get("AVITO_LOGIN") and login.is_visible():
            login.fill(fields["AVITO_LOGIN"])
            wait_between_actions()
        if fields.get("AVITO_PASSWORD") and password.is_visible() and on_avito(page):
            password.fill(fields["AVITO_PASSWORD"])
    input("Войдите в Авито в открытом окне. При запросе пройдите SMS или капчу. Откройте список сообщений и нажмите Enter здесь. ")
    if not inbox_ready(page):
        open_avito(page, MESSENGER)
        try:
            page.locator(THREADS).first.wait_for(state="visible", timeout=2500)
        except Error:
            pass
    if not at_inbox(page) or not inbox_ready(page):
        raise RuntimeError("Авито не показало список сообщений. Проверьте вход и попробуйте снова.")


def on_ad_form(page):
    return on_avito(page) and re.match(r"^/additem(?:/|$)", urlsplit(page.url).path) is not None


def open_ad_form(page):
    response = page.goto(FORM_URL, wait_until="domcontentloaded")
    while True:
        address = urlsplit(page.url)
        if address.scheme != "https" or not (
            address.hostname == "avito.ru" or (address.hostname or "").endswith(".avito.ru")
        ):
            raise RuntimeError("Открылась страница вне avito.ru.")
        if response and response.status == 429:
            raise RuntimeError("Авито ограничило частоту запросов. Работа остановлена.")
        challenge = (
            (response and response.status in {401, 403})
            or re.search(r"/(?:login|auth|captcha|challenge)(?:/|$)", address.path, re.I)
            or page.locator('input[type="password"]:visible, input[name="login"]:visible').count()
            or page.get_by_role("dialog", name=re.compile(r"вход|авторизация|войти в Авито", re.I)).filter(visible=True).count()
            or page.get_by_text(re.compile(r"подтвердите,? что вы не робот|пройдите капчу|введите код с картинки", re.I)).filter(visible=True).count()
        )
        if not challenge:
            return
        input("Авито запросило вход или проверку. Пройдите её в браузере и нажмите Enter здесь. ")
        response = page.goto(FORM_URL, wait_until="domcontentloaded")


def form_field(page, field):
    label = re.compile(FIELD_LABELS[field], re.I)
    tagged = page.locator(FIELD_SELECTORS[field])
    named = page.get_by_label(label).or_(page.get_by_placeholder(label))
    return named.and_(page.locator("input:not([type=hidden]), textarea")).or_(tagged).filter(visible=True).first


def category_choice(page, options):
    choice = None
    for label in options:
        roles = page.get_by_role("button", name=label, exact=True).or_(
            page.get_by_role("option", name=label, exact=True)
        ).or_(page.get_by_role("radio", name=label, exact=True))
        target = roles.or_(page.get_by_text(label, exact=True)).filter(visible=True)
        choice = target if choice is None else choice.or_(target)
    return choice


def choose_category(page, title):
    web = ("Создание и продвижение сайтов",)
    software = ("Разработка ПО", "Настройка ПО")
    prefers_software = not re.search(r"mini app", title, re.I) and re.search(r"бот|парсер|разработка ПО", title, re.I)
    steps = [("Услуги",), ("Предложение услуг",), ("IT, дизайн, маркетинг",), software + web if prefers_software else web]
    for index, options in enumerate(steps):
        if form_field(page, "description").count():
            return
        if not on_ad_form(page):
            raise RuntimeError("Форма объявления закрыта или сессия закончилась.")
        target = category_choice(page, options)
        try:
            target.or_(form_field(page, "description")).first.wait_for(state="visible", timeout=10_000)
        except PlaywrightTimeout:
            if any(category_choice(page, later).count() for later in steps[index + 1:]):
                continue
            input(f"Выберите в категории «{' / '.join(options)}» и нажмите Enter здесь. ")
            continue
        if form_field(page, "description").count():
            return
        for label in options:
            candidate = category_choice(page, (label,)).first
            if candidate.count():
                try:
                    candidate.click(timeout=10_000)
                    wait_between_actions()
                except PlaywrightTimeout:
                    input(f"Выберите «{label}» в браузере и нажмите Enter здесь. ")
                break


def fill_location(page):
    address = page.get_by_label(ADDRESS).or_(page.get_by_placeholder(ADDRESS)).and_(page.locator("input")).filter(visible=True).first
    if not address.count() or address.input_value().strip():
        return True
    address.fill("Москва")
    try:
        moscow = re.compile(r"^Москва(?:[\s,]|$)", re.I)
        options = page.get_by_role("option", name=moscow).or_(
            page.get_by_role("listbox").get_by_text(moscow)
        ).filter(visible=True)
        options.first.click(timeout=10_000)
    except PlaywrightTimeout:
        return False
    wait_between_actions()
    return True


def fill_options(page):
    missing = []
    for label, choices in (
        ("Кто оказывает услугу", ("Самозанятый", "Частное лицо")),
        ("Опыт", ("Не указывать", "Не указан")),
        ("Способ связи", ("В сообщениях", "В сообщениях и по телефону")),
    ):
        name = re.compile(rf"^{label}(?:[\s:,*]|$)", re.I)
        group = page.get_by_role("radiogroup", name=name).or_(page.get_by_role("group", name=name)).filter(visible=True).first
        scope = group if group.count() else page
        options = scope.get_by_role("radio").filter(visible=True)
        if not group.count():
            options = scope.get_by_role("radio", name=re.compile(rf"^(?:{'|'.join(map(re.escape, choices))})$", re.I)).filter(visible=True)
        checked = scope.locator('input[type="radio"]:checked, [role="radio"][aria-checked="true"]')
        if (group.count() and checked.count()) or any(option.is_checked() for option in options.all()):
            continue
        for choice in choices:
            radio = scope.get_by_role("radio", name=choice, exact=True).filter(visible=True).first
            if not radio.count() and group.count():
                radio = group.get_by_text(choice, exact=True).filter(visible=True).first
            if radio.count():
                radio.click()
                wait_between_actions()
                if group.count() and not checked.count():
                    missing.append(label)
                break
        else:
            if group.count() or options.count():
                missing.append(label)
    return missing


def fill_ad(page, ad, photos):
    if not on_ad_form(page):
        raise RuntimeError("Для заполнения откройте форму объявления Авито.")
    missing = []
    for field in FIELD_SELECTORS:
        locator = form_field(page, field)
        try:
            locator.wait_for(state="visible", timeout=10_000)
            if not locator.is_editable():
                missing.append(field)
                continue
            locator.fill(ad[field])
            wait_between_actions()
        except PlaywrightTimeout:
            missing.append(field)
    images = page.locator(
        'input[type="file"][accept*="image" i], input[type="file"][accept*=".png" i], input[type="file"]:not([accept])'
    ).first
    if images.count():
        batches = [photos] if images.get_attribute("multiple") is not None else [[photo] for photo in photos]
        for batch in batches:
            if not images.count() or not images.is_enabled():
                missing.append("photos")
                break
            images.set_input_files(batch)
            if len(batches) > 1:
                wait_between_actions()
        time.sleep(random.uniform(4.0, 6.0))
        try:
            page.get_by_role("progressbar", name=re.compile(r"фото|изображен", re.I)).first.wait_for(state="hidden", timeout=10_000)
        except PlaywrightTimeout:
            if "photos" not in missing:
                missing.append("photos")
    else:
        missing.append("photos")
    if not fill_location(page):
        missing.append("адрес")
    return missing + fill_options(page)


def clear_paid_options(page):
    paid = page.get_by_role("checkbox", name=PROMOTION).filter(visible=True)
    for option in paid.all():
        if option.is_checked() and option.is_enabled():
            option.click()
            wait_between_actions()
    free = page.get_by_role("radio", name=FREE_OPTION).filter(visible=True).first
    if not free.count():
        promotion_group = page.get_by_role("radiogroup", name=PROMOTION).or_(page.get_by_role("group", name=PROMOTION))
        free = promotion_group.get_by_role("radio", name="Бесплатно", exact=True).filter(visible=True).first
    if free.count() and not free.is_checked() and free.is_enabled():
        free.click()
        wait_between_actions()
    paid_radios = page.get_by_role("radio", name=PROMOTION).filter(visible=True)
    return all(not option.is_checked() for option in paid.all() + paid_radios.all())


def confirmed_zero_due(text):
    labels = re.findall(PAYMENT_LABEL, text, re.I)
    amounts = re.findall(rf"{PAYMENT_LABEL}\s*[:—–-]?\s*{PAYMENT_AMOUNT}", text, re.I)
    return bool(labels) and len(labels) == len(amounts) and all(
        re.search(r"[1-9]", amount) is None for amount in amounts
    )


def publish(page, ads, photos, auto_submit=False):
    for number, ad in enumerate(ads, 1):
        print(f"\nОбъявление {number}/{len(ads)} — {ad['title']}")
        open_ad_form(page)
        choose_category(page, ad["title"])
        missing = fill_ad(page, ad, photos)
        if missing:
            labels = {"title": "заголовок", "description": "описание", "price": "цена", "photos": "фотографии"}
            print("Заполните вручную — " + ", ".join(labels.get(key, key) for key in missing))
            for key in missing:
                if key in ad:
                    print(f"{labels[key]}\n{ad[key]}")
            if "photos" in missing:
                print("Фотографии — " + str(SCREENSHOTS))
        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        paid_options_cleared = clear_paid_options(page)
        submit = page.get_by_role("button", name=FINAL_BUTTON).filter(visible=True)
        if (auto_submit and not missing and paid_options_cleared and on_ad_form(page)
                and submit.count() == 1 and submit.first.is_enabled()
                and confirmed_zero_due(page.locator("body").inner_text())):
            submit.first.click()
            try:
                page.get_by_text(re.compile(r"объявление (?:опубликовано|размещено|отправлено на проверку)", re.I)).first.wait_for(timeout=10_000)
                print(f"Авито подтвердило публикацию объявления [{number}/{len(ads)}].")
            except PlaywrightTimeout:
                input("Кнопка публикации нажата. Проверьте статус объявления в браузере и нажмите Enter для перехода дальше. ")
        else:
            if auto_submit:
                print("Для автопубликации нужны заполненная форма, одна активная кнопка и подтверждённая сумма 0 ₽.")
            status = "заполнено" if not missing else "требует ручного заполнения"
            input(f"Объявление [{number}/{len(ads)}] {status}. Проверь в браузере, что к оплате 0 ₽, нажми «Разместить» и нажми Enter здесь для перехода к следующему. ")
        if number < len(ads):
            wait_between_actions()


def unread_previews(page):
    previews = {}
    for row in page.locator(THREADS).all():
        if not row.is_visible():
            continue
        label = " ".join(row.get_attribute(key, timeout=3000) or "" for key in ("aria-label", "title"))
        markers = row.locator(UNREAD).filter(visible=True).all()
        unread_label = re.search(r"непрочитан", label, re.I) and not re.search(r"(?:нет|0) непрочитан", label, re.I)
        if not unread_label and not any(marker.inner_text(timeout=3000).strip() != "0" for marker in markers):
            continue
        preview = " ".join(row.inner_text(timeout=3000).split())[:1000]
        if preview:
            key = row.get_attribute("href", timeout=3000) or row.get_attribute("data-marker", timeout=3000)
            previews[(key, preview)] = preview
    return previews


def notify_user(preview, settings):
    draft = reply_for(preview, settings)
    print(f"\nНепрочитанный диалог\n{preview}\n\nЧерновик ответа\n{draft}\n")
    if settings["BOT_TOKEN"] and settings["CHAT_ID"]:
        from app import send_bot_message

        error = send_bot_message(settings, "Авито: новый непрочитанный диалог. Черновик ответа в консоли Freelance OS.")
        if not error:
            return
        print(f"Уведомление в Telegram не отправлено. {error}")
    try:
        subprocess.run(["clip.exe"], input=draft.encode("utf-16"), check=True, timeout=5)
        print("Черновик скопирован в буфер обмена.")
    except (OSError, subprocess.SubprocessError):
        print("Буфер обмена недоступен. Черновик можно скопировать из консоли.")


def monitor(page):
    seen = set()
    print("Список сообщений проверяется каждые 3–5 минут. Остановить — Ctrl+C.")
    while True:
        if at_inbox(page):
            try:
                previews = unread_previews(page)
            except Error:
                if page.is_closed():
                    return
                print("Список сообщений изменился. Проверка повторится по расписанию.")
            else:
                for key, preview in previews.items():
                    if key not in seen:
                        notify_user(preview, config.load_settings())
                seen = set(previews)
        time.sleep(random.uniform(180, 300))
        if at_inbox(page):
            response = page.reload(wait_until="domcontentloaded")
            if response and response.status in {403, 429}:
                raise RuntimeError(f"Авито вернуло HTTP {response.status}. Мониторинг остановлен.")
            if not at_inbox(page):
                raise RuntimeError("Сессия Авито закончилась. Войдите заново.")


def main():
    parser = argparse.ArgumentParser(description="Подготовка объявлений и черновиков ответов для Авито.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--monitor", action="store_true")
    parser.add_argument("--auto-submit", action="store_true", help="публиковать при подтверждённой сумме 0 ₽")
    args = parser.parse_args()
    if args.auto_submit and not args.publish:
        parser.error("--auto-submit требует --publish")
    try:
        settings = config.load_settings()
        if args.publish:
            ads = read_ads(settings)
            photos = [SCREENSHOTS / name for name in SCREENSHOT_NAMES]
            if any(not photo.is_file() or photo.stat().st_size == 0 for photo in photos):
                raise RuntimeError("Сначала запустите make_screenshots.py для подготовки четырёх PNG.")
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                PROFILE, headless=False, locale="ru-RU", viewport={"width": 1366, "height": 900},
            )
            try:
                page = context.pages[0] if context.pages else context.new_page()
                page.set_default_timeout(8_000)
                page.set_default_navigation_timeout(20_000)
                if args.publish:
                    publish(page, ads, photos, args.auto_submit)
                else:
                    authorize(page)
                    monitor(page)
            finally:
                context.close()
    except KeyboardInterrupt:
        print("\nРабота остановлена.")
    except Error as error:
        print(f"Chromium или страница Авито недоступны ({type(error).__name__}). Проверьте установку Chromium и закройте второй экземпляр помощника.")
        return 1
    except (RuntimeError, ValueError, OSError, EOFError) as error:
        print(str(error))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

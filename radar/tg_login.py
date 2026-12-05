import sys
from getpass import getpass

import config
from tg_chats import TelegramUnavailable, credentials_valid, read_chats, run_session


async def authorize(client):
    await client.start()
    user = await client.get_me()
    if user is None:
        raise TelegramUnavailable("Telegram не подтвердил вход.")
    label = f"@{user.username}" if user.username else (user.first_name or str(user.id))
    print(f"Подключён: {label}")
    for name, _, report in await read_chats(client, chat_limit=3):
        print(f"{name} — {report}")


def main():
    try:
        settings = config.load_settings()
        api_id, api_hash = settings["TG_API_ID"], settings["TG_API_HASH"]
        if not credentials_valid(api_id, api_hash):
            print("Получите ключи на https://my.telegram.org → API development tools.")
            api_id = input(f"API ID{' [Enter — оставить текущий]' if api_id else ''}: ").strip() or api_id
            api_hash = getpass(f"API hash{' [Enter — оставить текущий]' if api_hash else ''}: ").strip() or api_hash
            if not credentials_valid(api_id, api_hash):
                raise TelegramUnavailable("Нужны числовой API ID и 32 символа API hash.")
            config.write_json(config.SETTINGS_PATH, config.load_overrides() | {
                "TG_API_ID": api_id, "TG_API_HASH": api_hash,
            })
        run_session(authorize, login=True)
    except (KeyboardInterrupt, EOFError):
        print("\nВход отменён.")
        return 1
    except (OSError, TelegramUnavailable) as error:
        print(str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

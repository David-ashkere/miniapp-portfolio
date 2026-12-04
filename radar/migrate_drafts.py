from app import init_db, regenerate_new_drafts


if __name__ == "__main__":
    init_db()
    print(f"Черновики обновлены для заказов: {regenerate_new_drafts()}")

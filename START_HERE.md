# Freelance OS

1. Дважды щёлкните [start.bat](start.bat). При первом запуске нужны Python 3 и интернет. Откроется [радар](http://127.0.0.1:8080).
2. Оставьте окно радара открытым. Он проверяет Telegram-каналы каждые 10 минут. В ленте есть фильтр «Только с прямым Telegram».
3. Во вкладке «Настройки» укажите адрес портфолио и Telegram, отредактируйте список каналов. Для уведомлений введите токен и ID чата, нажмите «Проверить Telegram-бота», затем «Сохранить».
4. В [portfolio/src/config/owner.js](portfolio/src/config/owner.js) заполните строку с именем и Telegram. Затем в папке `portfolio` выполните `npm install` и `npm run build`. После сборки [портфолио доступно локально](http://127.0.0.1:8080/demo/).

## Публикация на Cloudflare Pages

1. Загрузите исходники в GitHub. В Cloudflare откройте Workers & Pages и создайте проект Pages с подключением к Git. [Инструкция Cloudflare](https://developers.cloudflare.com/pages/get-started/git-integration/)
2. Выберите репозиторий и ветку `main`. Укажите корневую папку `portfolio`.
3. Выберите React (Vite), команду `npm run build` и папку результата `dist`. Нажмите Save and Deploy.
4. Скопируйте адрес `*.pages.dev` в поле «Адрес портфолио» в радаре и сохраните. Именные ссылки сразу начнут вести на публичное демо.

Запасной вариант для некоммерческой версии портфолио — GitHub Pages. В публичном репозитории выберите **Settings → Pages → Source → GitHub Actions**. Готовый процесс публикует сборку при каждом push в `main`. Для коммерческой витрины используйте Cloudflare Pages. [Ограничения GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)

## Авито

1. Войдите в Авито вручную. Возьмите тексты из [объявлений](avito-and-sales/avito_ads.md) и держите под рукой [ответы](avito-and-sales/avito_replies.md).
2. Дополнительно, если правила аккаунта допускают такой просмотр, установите помощник из папки проекта: `.venv\Scripts\python.exe -m pip install playwright`. Нужен установленный Google Chrome.
3. Выполните `.venv\Scripts\python.exe avito-and-sales\avito_session_helper.py`. Войдите в отдельном окне Chrome, откройте список сообщений и нажмите Enter в консоли. Черновики появятся там же. Отправляйте ответы вручную.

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

1. Если Playwright ещё не установлен, выполните `.venv\Scripts\python.exe -m pip install playwright` и `.venv\Scripts\python.exe -m playwright install chromium`.
2. Для новых скриншотов выполните `.venv\Scripts\python.exe -X utf8 avito-and-sales\make_screenshots.py`. Файлы появятся в `avito-and-sales/screenshots/`.
3. Дважды щёлкните [avito_publish.bat](avito_publish.bat) или [avito_monitor.bat](avito_monitor.bat). При первом запуске войдите в открывшемся Chromium, пройдите проверку Авито, откройте список сообщений и нажмите Enter в консоли. При желании скопируйте `.env.example` в локальный `.env` для подстановки логина и пароля.
4. Для публикации выберите категорию и откройте форму. Нажмите Enter для заполнения, проверьте цену, фотографии и тариф, затем нажмите «Разместить» в браузере. Enter в консоли открывает следующее объявление.
5. Для мониторинга оставьте открытым список сообщений. Черновик появится в консоли и буфере обмена либо придёт уведомление в Telegram при настроенном боте. Ответ отправляйте вручную. Остановить мониторинг можно через Ctrl+C.

# GitHub patch для Lesch Flow v9

Этот патч применяется поверх `lesch-flow-production-ready-v9`.

1. Скопируйте содержимое папки патча в корень репозитория с заменой файлов.
2. Не копируйте саму внешнюю папку как вложенную директорию.
3. Запустите `./CHECK_PROJECT.sh`.
4. Настройте Google и Brevo по `GOOGLE_SHEETS_BREVO_SETUP_RU.md`.
5. Вставьте deployment URL `/exec` в `content/site.json` → `google_apps_script_url`.
6. Сделайте commit. Coolify соберёт новый `dist` автоматически.

Секрет Brevo не должен находиться в GitHub. Он хранится только в Script Properties Google Apps Script.

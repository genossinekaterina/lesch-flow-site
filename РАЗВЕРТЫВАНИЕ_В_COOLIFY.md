# Развёртывание в Coolify

## 1. Загрузите проект в GitHub

В корне репозитория должны быть видны:

- `Dockerfile`;
- `content`;
- `builder`;
- `public`;
- `static`;
- `nginx.conf`.

Не загружайте ZIP как один файл. Сначала распакуйте архив и загрузите содержимое папки.

## 2. Создайте приложение в Coolify

Откройте:

`Projects → New Resource → Application`

Выберите GitHub-репозиторий.

## 3. Настройки сборки

- Build Pack: `Dockerfile`;
- Dockerfile Location: `/Dockerfile`;
- Port: `80`;
- Base Directory: `/`.

Дополнительные переменные окружения не требуются. Секрет Brevo хранится только в Script Properties Google Apps Script и не передаётся в Coolify или GitHub.

## 4. Первый запуск

Нажмите `Deploy`.

Успешная сборка содержит строку наподобие:

`Build complete: 20 HTML pages`

После запуска Coolify выдаст временный адрес. Проверьте:

- `/ru/`;
- `/de/`;
- `/ru/dance/`;
- `/ru/flow/`;
- `/ru/schedule/`;
- `/healthz` — должен показывать `ok`.

## 5. Подключение домена

В разделе Domains добавьте рабочий домен. Coolify автоматически запросит SSL-сертификат после правильной настройки DNS.

До заполнения юридических данных и контактов используйте временный домен и оставьте `indexable: false`.


## 6. Активация Google backend

1. Настройте Google Sheet, Apps Script и Brevo по `GOOGLE_SHEETS_BREVO_SETUP_RU.md`.
2. Вставьте URL Web App `/exec` в `settings.google_apps_script_url` файла `content/site.json`.
3. Сделайте commit. Coolify пересоберёт статические страницы.
4. Проверьте запись на `/ru/schedule/` и `/de/schedule/`, новую строку в `Bookings` и оба письма Brevo.

Для отката достаточно снова оставить `google_apps_script_url` пустым: сайт вернётся к встроенному расписанию и email-сценарию.

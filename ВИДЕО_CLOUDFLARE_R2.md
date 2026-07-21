# Cloudflare R2 для коротких видеобаннеров

## Назначение

R2 используется только для коротких фоновых MP4 на страницах Dance и Flow. Это обычные файлы без видеоплеера, которые сайт воспроизводит как современную замену GIF.

## Тестовая настройка

1. Открыть Cloudflare Dashboard.
2. Перейти в Storage & Databases → R2.
3. Создать bucket `lesch-flow-media`.
4. Временно включить Public Development URL.
5. Загрузить подготовленные MP4 и WebP.
6. Открыть каждый файл и скопировать публичную ссылку.
7. Вставить ссылки в `content/site.json`.

Public Development URL подходит только для тестирования. Перед публикацией подключить custom domain, например `media.leschflow.de`.

## Имена файлов

- `dance-desktop-v1.mp4`
- `dance-mobile-v1.mp4`
- `dance-desktop-poster.webp`
- `dance-mobile-poster.webp`
- `flow-desktop-v1.mp4`
- `flow-mobile-v1.mp4`
- `flow-desktop-poster.webp`
- `flow-mobile-poster.webp`

## Безопасность

В GitHub не добавлять:

- API Token;
- Access Key ID;
- Secret Access Key;
- пароли Cloudflare;
- платёжные данные.

В `site.json` добавляются только публичные HTTPS-ссылки на медиафайлы.

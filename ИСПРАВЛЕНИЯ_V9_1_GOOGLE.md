# Изменения v9.1 — Google Sheets, Apps Script и Brevo

Версия основана на production-ready v9 и не заменяет визуальные исправления v9.

## Добавлено

- Google Sheets как источник актуального расписания;
- Google Apps Script как endpoint расписания и заявок;
- хранение заявок во вкладке `Bookings`;
- подтверждение клиенту через Brevo;
- уведомление администратора через Brevo;
- телефон и согласие с политикой конфиденциальности в форме;
- honeypot, минимальное время заполнения и защита от быстрых дублей;
- точные статусы успешной и ошибочной отправки;
- резервное расписание из `site.json` при ошибке Google;
- резервный `mailto:` при пустом URL Apps Script;
- обновлённая страница конфиденциальности;
- инструкция `GOOGLE_SHEETS_BREVO_SETUP_RU.md`.

## Важно

Интеграция становится активной только после вставки deployment URL в:

```json
"google_apps_script_url": "https://script.google.com/macros/s/.../exec"
```

API key Brevo должен храниться только в Script Properties Apps Script.

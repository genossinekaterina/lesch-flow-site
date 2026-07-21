/**
 * Lesch Flow — Google Sheets + Apps Script + Brevo backend
 * Version: 1.0.0
 *
 * Install as a script bound to the Google Sheet, run setup(), then deploy as
 * a Web app: Execute as Me; Who has access: Anyone.
 */

const LF_VERSION = '9.1-google';
const LF_SHEETS = Object.freeze({
  BOOKINGS: 'Bookings',
  SCHEDULE: 'Schedule',
  LOGS: 'Logs',
});

const BOOKING_HEADERS = Object.freeze([
  'created_at',
  'booking_id',
  'status',
  'language',
  'class_id',
  'class_title',
  'class_date',
  'class_time',
  'name',
  'email',
  'phone',
  'message',
  'privacy_accepted',
  'source_url',
  'user_agent',
  'client_email_status',
  'admin_email_status',
]);

const SCHEDULE_HEADERS = Object.freeze([
  'id',
  'active',
  'sort',
  'day',
  'date',
  'time',
  'direction',
  'title_ru',
  'title_de',
  'duration',
  'level_ru',
  'level_de',
  'spots',
  'trainer',
  'location',
  'note_ru',
  'note_de',
]);

function onOpen() {
  SpreadsheetApp.getUi()
    .createMenu('Lesch Flow')
    .addItem('Инициализировать таблицы', 'setup')
    .addItem('Проверить настройки', 'showConfigurationStatus')
    .addItem('Отправить тест Brevo', 'testBrevo')
    .addToUi();
}

/** Creates tabs, headers, sample schedule, and stores the spreadsheet ID. */
function setup() {
  const spreadsheet = SpreadsheetApp.getActiveSpreadsheet();
  if (!spreadsheet) {
    throw new Error('Откройте Apps Script из нужной Google-таблицы и повторите setup().');
  }

  PropertiesService.getScriptProperties().setProperty('SPREADSHEET_ID', spreadsheet.getId());

  const bookings = ensureSheet_(spreadsheet, LF_SHEETS.BOOKINGS, BOOKING_HEADERS);
  const schedule = ensureSheet_(spreadsheet, LF_SHEETS.SCHEDULE, SCHEDULE_HEADERS);
  ensureSheet_(spreadsheet, LF_SHEETS.LOGS, ['created_at', 'level', 'event', 'details']);

  if (schedule.getLastRow() === 1) {
    schedule.getRange(2, 1, 7, SCHEDULE_HEADERS.length).setValues([
      ['heels-mo-1800', true, 10, 'mo', '', '18:00', 'dance', 'High Heels Beginner', 'High Heels Beginner', 60, 'Начинающие', 'Beginner', 6, '', 'Lesch Flow Studio', '', ''],
      ['stretch-mo-1915', true, 20, 'mo', '', '19:15', 'flow', 'Растяжка Full Body', 'Stretching Full Body', 60, 'Все уровни', 'Alle Levels', 5, '', 'Lesch Flow Studio', '', ''],
      ['dance-tu-1830', true, 30, 'tu', '', '18:30', 'dance', 'Dance Beginner', 'Dance Beginner', 60, 'Начинающие', 'Beginner', 8, '', 'Lesch Flow Studio', '', ''],
      ['back-we-1800', true, 40, 'we', '', '18:00', 'flow', 'Здоровая спина', 'Gesunder Rücken', 60, 'Все уровни', 'Alle Levels', 7, '', 'Lesch Flow Studio', '', ''],
      ['choreo-th-1900', true, 50, 'th', '', '19:00', 'dance', 'Dance Choreo', 'Dance Choreo', 75, 'Open Level', 'Open Level', 4, '', 'Lesch Flow Studio', '', ''],
      ['mobility-fr-1830', true, 60, 'fr', '', '18:30', 'flow', 'Растяжка и мобильность', 'Stretching & Mobility', 60, 'Все уровни', 'Alle Levels', 6, '', 'Lesch Flow Studio', '', ''],
      ['heels-sa-1200', true, 70, 'sa', '', '12:00', 'dance', 'High Heels Choreo', 'High Heels Choreo', 75, 'База', 'Base', 5, '', 'Lesch Flow Studio', '', ''],
    ]);
  }

  styleSheet_(bookings);
  styleSheet_(schedule);

  const props = PropertiesService.getScriptProperties();
  setDefaultProperty_(props, 'SITE_ORIGIN', 'https://example.com');
  setDefaultProperty_(props, 'BREVO_SENDER_NAME', 'Lesch Flow');
  setDefaultProperty_(props, 'SEND_ADMIN_EMAIL', 'true');

  SpreadsheetApp.getUi().alert(
    'Готово',
    'Таблицы созданы. Теперь добавьте секреты в Project Settings → Script properties и разверните Web app.',
    SpreadsheetApp.getUi().ButtonSet.OK
  );
}

function showConfigurationStatus() {
  const props = PropertiesService.getScriptProperties().getProperties();
  const required = [
    'SPREADSHEET_ID',
    'SITE_ORIGIN',
    'BREVO_API_KEY',
    'BREVO_SENDER_EMAIL',
    'BREVO_SENDER_NAME',
    'ADMIN_EMAIL',
  ];
  const lines = required.map(function (key) {
    return (props[key] ? '✓ ' : '✗ ') + key;
  });
  SpreadsheetApp.getUi().alert('Настройки', lines.join('\n'), SpreadsheetApp.getUi().ButtonSet.OK);
}

function testBrevo() {
  const props = getConfig_();
  const recipient = props.ADMIN_EMAIL;
  if (!recipient) throw new Error('Не задан ADMIN_EMAIL.');

  const response = sendBrevoEmail_({
    toEmail: recipient,
    toName: 'Lesch Flow Admin',
    subject: 'Lesch Flow — Brevo test',
    htmlContent: '<p>Brevo API подключён корректно.</p><p>Version: ' + escapeHtml_(LF_VERSION) + '</p>',
  });

  SpreadsheetApp.getUi().alert(
    'Brevo test',
    'Письмо принято Brevo. Message ID: ' + (response.messageId || 'unknown'),
    SpreadsheetApp.getUi().ButtonSet.OK
  );
}

function doGet(e) {
  const params = (e && e.parameter) || {};
  const action = String(params.action || 'schedule').toLowerCase();

  try {
    if (action === 'schedule') {
      return jsonpResponse_({
        ok: true,
        version: LF_VERSION,
        schedule: getPublicSchedule_(),
      }, params.callback);
    }

    if (action === 'health') {
      return jsonpResponse_({ ok: true, version: LF_VERSION, timestamp: new Date().toISOString() }, params.callback);
    }

    return jsonpResponse_({ ok: false, error: 'unknown_action' }, params.callback);
  } catch (error) {
    log_('ERROR', 'doGet', error);
    return jsonpResponse_({ ok: false, error: 'server_error' }, params.callback);
  }
}

function doPost(e) {
  const params = (e && e.parameter) || {};
  const nonce = clean_(params.nonce, 120);

  try {
    const action = String(params.action || 'booking').toLowerCase();
    if (action !== 'booking') {
      return iframeResponse_({ ok: false, error: 'unknown_action', nonce: nonce });
    }

    const result = saveBooking_(params);
    return iframeResponse_({ ok: true, bookingId: result.bookingId, duplicate: result.duplicate, nonce: nonce });
  } catch (error) {
    log_('ERROR', 'doPost', error);
    return iframeResponse_({ ok: false, error: publicErrorCode_(error), nonce: nonce });
  }
}

function saveBooking_(params) {
  validateAntiSpam_(params);

  const booking = normalizeBooking_(params);
  validateBooking_(booking);

  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) {
    throw new Error('busy');
  }

  try {
    const spreadsheet = getSpreadsheet_();
    const sheet = ensureSheet_(spreadsheet, LF_SHEETS.BOOKINGS, BOOKING_HEADERS);

    const duplicateId = findRecentDuplicate_(sheet, booking);
    if (duplicateId) {
      return { bookingId: duplicateId, duplicate: true };
    }

    const bookingId = createBookingId_();
    const row = [
      new Date(),
      bookingId,
      'new',
      booking.language,
      booking.classId,
      booking.classTitle,
      booking.classDate,
      booking.classTime,
      booking.name,
      booking.email,
      booking.phone,
      booking.message,
      booking.privacyAccepted,
      booking.sourceUrl,
      booking.userAgent,
      'pending',
      'pending',
    ];

    sheet.appendRow(row);
    const rowNumber = sheet.getLastRow();

    let clientStatus = 'skipped';
    let adminStatus = 'skipped';

    try {
      const clientResponse = sendBookingConfirmation_(booking, bookingId);
      clientStatus = 'sent:' + clean_(clientResponse.messageId || 'accepted', 180);
    } catch (error) {
      clientStatus = 'error:' + clean_(error.message || error, 180);
      log_('ERROR', 'client_email', error);
    }

    if (String(getConfig_().SEND_ADMIN_EMAIL).toLowerCase() !== 'false') {
      try {
        const adminResponse = sendAdminNotification_(booking, bookingId);
        adminStatus = 'sent:' + clean_(adminResponse.messageId || 'accepted', 180);
      } catch (error) {
        adminStatus = 'error:' + clean_(error.message || error, 180);
        log_('ERROR', 'admin_email', error);
      }
    }

    sheet.getRange(rowNumber, 16, 1, 2).setValues([[clientStatus, adminStatus]]);
    sheet.getRange(rowNumber, 3).setValue(clientStatus.indexOf('sent:') === 0 ? 'confirmed' : 'saved_email_error');

    return { bookingId: bookingId, duplicate: false };
  } finally {
    lock.releaseLock();
  }
}

function getPublicSchedule_() {
  const spreadsheet = getSpreadsheet_();
  const sheet = ensureSheet_(spreadsheet, LF_SHEETS.SCHEDULE, SCHEDULE_HEADERS);
  const values = sheet.getDataRange().getDisplayValues();
  if (values.length < 2) return [];

  const headers = values[0].map(function (value) { return String(value).trim(); });
  return values.slice(1)
    .filter(function (row) {
      const item = rowToObject_(headers, row);
      return truthy_(item.active) && clean_(item.id, 120);
    })
    .map(function (row) {
      const item = rowToObject_(headers, row);
      return {
        id: clean_(item.id, 120),
        active: true,
        sort: Number(item.sort) || 0,
        day: normalizeDay_(item.day),
        date: clean_(item.date, 30),
        time: clean_(item.time, 20),
        direction: clean_(item.direction, 40).toLowerCase(),
        title_ru: clean_(item.title_ru, 160),
        title_de: clean_(item.title_de, 160),
        duration: Number(item.duration) || 0,
        level_ru: clean_(item.level_ru, 120),
        level_de: clean_(item.level_de, 120),
        spots: item.spots === '' ? '' : Math.max(0, Number(item.spots) || 0),
        trainer: clean_(item.trainer, 120),
        location: clean_(item.location, 180),
        note_ru: clean_(item.note_ru, 300),
        note_de: clean_(item.note_de, 300),
      };
    })
    .filter(function (item) {
      return item.day && item.time && (item.direction === 'dance' || item.direction === 'flow');
    })
    .sort(function (a, b) {
      return a.sort - b.sort || dayOrder_(a.day) - dayOrder_(b.day) || a.time.localeCompare(b.time);
    });
}

function normalizeBooking_(params) {
  return {
    language: clean_(params.language || 'de', 8).toLowerCase(),
    classId: clean_(params.class_id, 120),
    classTitle: clean_(params.class_title || params.course, 200),
    classDate: clean_(params.class_date, 40),
    classTime: clean_(params.class_time, 40),
    name: clean_(params.name, 160),
    email: clean_(params.email, 254).toLowerCase(),
    phone: clean_(params.phone, 80),
    message: clean_(params.message, 1200),
    privacyAccepted: truthy_(params.privacy_accepted),
    sourceUrl: clean_(params.source_url, 500),
    userAgent: clean_(params.user_agent, 500),
  };
}

function validateBooking_(booking) {
  if (!booking.name || booking.name.length < 2) throw new Error('invalid_name');
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(booking.email)) throw new Error('invalid_email');
  if (!booking.privacyAccepted) throw new Error('privacy_required');
  if (!booking.classId && !booking.classTitle) throw new Error('class_required');
}

function validateAntiSpam_(params) {
  if (clean_(params.website, 200)) throw new Error('spam');

  const configuredOrigin = clean_(getConfig_().SITE_ORIGIN, 300).replace(/\/$/, '');
  const sourceUrl = clean_(params.source_url, 500);
  if (configuredOrigin && sourceUrl && sourceUrl.indexOf(configuredOrigin + '/') !== 0 && sourceUrl !== configuredOrigin) {
    throw new Error('spam');
  }

  const startedAt = Number(params.form_started_at || 0);
  if (startedAt > 0) {
    const elapsed = Date.now() - startedAt;
    if (elapsed >= 0 && elapsed < 1200) throw new Error('spam');
  }
}

function findRecentDuplicate_(sheet, booking) {
  const lastRow = sheet.getLastRow();
  if (lastRow < 2) return '';

  const startRow = Math.max(2, lastRow - 199);
  const count = lastRow - startRow + 1;
  const rows = sheet.getRange(startRow, 1, count, BOOKING_HEADERS.length).getValues();
  const tenMinutesAgo = Date.now() - 10 * 60 * 1000;

  for (let i = rows.length - 1; i >= 0; i -= 1) {
    const createdAt = rows[i][0] instanceof Date ? rows[i][0].getTime() : new Date(rows[i][0]).getTime();
    if (!createdAt || createdAt < tenMinutesAgo) break;

    const sameEmail = String(rows[i][9] || '').toLowerCase() === booking.email;
    const sameClass = String(rows[i][4] || '') === booking.classId && String(rows[i][6] || '') === booking.classDate;
    if (sameEmail && sameClass) return String(rows[i][1] || '');
  }

  return '';
}

function sendBookingConfirmation_(booking, bookingId) {
  const isGerman = booking.language.indexOf('de') === 0;
  const subject = isGerman
    ? 'Deine Anfrage bei Lesch Flow — ' + booking.classTitle
    : 'Ваша заявка в Lesch Flow — ' + booking.classTitle;

  const html = isGerman
    ? '<p>Hallo ' + escapeHtml_(booking.name) + ',</p>' +
      '<p>wir haben deine Anfrage erhalten.</p>' + bookingSummaryHtml_(booking, bookingId, true) +
      '<p>Wir melden uns, falls noch etwas geklärt werden muss.</p><p>Lesch Flow</p>'
    : '<p>Здравствуйте, ' + escapeHtml_(booking.name) + '!</p>' +
      '<p>Мы получили вашу заявку.</p>' + bookingSummaryHtml_(booking, bookingId, false) +
      '<p>Если потребуется уточнение, мы свяжемся с вами.</p><p>Lesch Flow</p>';

  return sendBrevoEmail_({
    toEmail: booking.email,
    toName: booking.name,
    subject: subject,
    htmlContent: wrapEmailHtml_(html),
  });
}

function sendAdminNotification_(booking, bookingId) {
  const config = getConfig_();
  const html = '<p><strong>Новая заявка с сайта</strong></p>' +
    bookingSummaryHtml_(booking, bookingId, false) +
    '<p><strong>Имя:</strong> ' + escapeHtml_(booking.name) + '<br>' +
    '<strong>Email:</strong> ' + escapeHtml_(booking.email) + '<br>' +
    '<strong>Телефон:</strong> ' + escapeHtml_(booking.phone || '—') + '<br>' +
    '<strong>Сообщение:</strong> ' + escapeHtml_(booking.message || '—') + '<br>' +
    '<strong>Источник:</strong> ' + escapeHtml_(booking.sourceUrl || '—') + '</p>';

  return sendBrevoEmail_({
    toEmail: config.ADMIN_EMAIL,
    toName: 'Lesch Flow Admin',
    subject: 'Новая заявка ' + bookingId + ': ' + booking.classTitle,
    htmlContent: wrapEmailHtml_(html),
    replyTo: { email: booking.email, name: booking.name },
  });
}

function sendBrevoEmail_(message) {
  const config = getConfig_();
  const required = ['BREVO_API_KEY', 'BREVO_SENDER_EMAIL', 'BREVO_SENDER_NAME'];
  required.forEach(function (key) {
    if (!config[key]) throw new Error('missing_' + key.toLowerCase());
  });

  const payload = {
    sender: { name: config.BREVO_SENDER_NAME, email: config.BREVO_SENDER_EMAIL },
    to: [{ email: message.toEmail, name: message.toName || '' }],
    subject: message.subject,
    htmlContent: message.htmlContent,
  };

  if (message.replyTo) payload.replyTo = message.replyTo;

  const response = UrlFetchApp.fetch('https://api.brevo.com/v3/smtp/email', {
    method: 'post',
    contentType: 'application/json',
    headers: {
      accept: 'application/json',
      'api-key': config.BREVO_API_KEY,
    },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true,
  });

  const status = response.getResponseCode();
  const body = response.getContentText();
  let parsed = {};
  try { parsed = JSON.parse(body || '{}'); } catch (error) { parsed = { raw: body }; }

  if (status < 200 || status >= 300) {
    throw new Error('brevo_' + status + ':' + clean_(parsed.message || body, 240));
  }

  return parsed;
}

function bookingSummaryHtml_(booking, bookingId, isGerman) {
  const labels = isGerman
    ? { id: 'Anfrage', course: 'Kurs', date: 'Datum', time: 'Zeit' }
    : { id: 'Заявка', course: 'Занятие', date: 'Дата', time: 'Время' };

  return '<table role="presentation" cellpadding="6" cellspacing="0" style="border-collapse:collapse">' +
    '<tr><td><strong>' + labels.id + '</strong></td><td>' + escapeHtml_(bookingId) + '</td></tr>' +
    '<tr><td><strong>' + labels.course + '</strong></td><td>' + escapeHtml_(booking.classTitle || booking.classId) + '</td></tr>' +
    '<tr><td><strong>' + labels.date + '</strong></td><td>' + escapeHtml_(booking.classDate || '—') + '</td></tr>' +
    '<tr><td><strong>' + labels.time + '</strong></td><td>' + escapeHtml_(booking.classTime || '—') + '</td></tr>' +
    '</table>';
}

function wrapEmailHtml_(body) {
  return '<!doctype html><html><body style="margin:0;background:#f5f1e8;color:#171717;font-family:Arial,sans-serif">' +
    '<div style="max-width:640px;margin:0 auto;padding:28px">' +
    '<div style="background:#111;color:#d8b66a;padding:18px 24px;font-size:22px;font-weight:700">Lesch Flow</div>' +
    '<div style="background:#fff;padding:24px;line-height:1.55">' + body + '</div>' +
    '</div></body></html>';
}

function iframeResponse_(payload) {
  const config = getConfig_();
  const targetOrigin = validOrigin_(config.SITE_ORIGIN) ? config.SITE_ORIGIN : '*';
  const safePayload = JSON.stringify(payload).replace(/</g, '\\u003c');
  const html = '<!doctype html><html><head><meta charset="utf-8"></head><body>' +
    '<script>window.parent.postMessage(' + safePayload + ',' + JSON.stringify(targetOrigin) + ');<\/script>' +
    '</body></html>';

  return HtmlService.createHtmlOutput(html)
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);
}

function jsonpResponse_(payload, callback) {
  const name = validCallback_(callback) ? callback : 'leschFlowScheduleCallback';
  const content = name + '(' + JSON.stringify(payload).replace(/</g, '\\u003c') + ');';
  return ContentService.createTextOutput(content)
    .setMimeType(ContentService.MimeType.JAVASCRIPT);
}

function getSpreadsheet_() {
  const id = getConfig_().SPREADSHEET_ID;
  if (!id) throw new Error('missing_spreadsheet_id');
  return SpreadsheetApp.openById(id);
}

function ensureSheet_(spreadsheet, name, headers) {
  let sheet = spreadsheet.getSheetByName(name);
  if (!sheet) sheet = spreadsheet.insertSheet(name);

  if (sheet.getLastRow() === 0) {
    sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  } else {
    const current = sheet.getRange(1, 1, 1, Math.max(headers.length, sheet.getLastColumn())).getDisplayValues()[0];
    headers.forEach(function (header, index) {
      if (!current[index]) sheet.getRange(1, index + 1).setValue(header);
    });
  }

  return sheet;
}

function styleSheet_(sheet) {
  const lastColumn = Math.max(1, sheet.getLastColumn());
  sheet.setFrozenRows(1);
  sheet.getRange(1, 1, 1, lastColumn).setFontWeight('bold').setBackground('#111111').setFontColor('#d8b66a');
  sheet.autoResizeColumns(1, lastColumn);
}

function getConfig_() {
  return PropertiesService.getScriptProperties().getProperties();
}

function setDefaultProperty_(properties, key, value) {
  if (!properties.getProperty(key)) properties.setProperty(key, value);
}

function rowToObject_(headers, row) {
  const result = {};
  headers.forEach(function (header, index) { result[header] = row[index]; });
  return result;
}

function createBookingId_() {
  const date = Utilities.formatDate(new Date(), Session.getScriptTimeZone() || 'Europe/Berlin', 'yyyyMMdd');
  const suffix = Math.floor(100000 + Math.random() * 900000);
  return 'LF-' + date + '-' + suffix;
}

function clean_(value, maxLength) {
  const normalized = String(value == null ? '' : value).replace(/[\u0000-\u001F\u007F]/g, ' ').trim();
  return normalized.slice(0, maxLength || 1000);
}

function truthy_(value) {
  return ['true', '1', 'yes', 'ja', 'да', 'on'].indexOf(String(value).toLowerCase().trim()) !== -1;
}

function normalizeDay_(value) {
  const normalized = clean_(value, 12).toLowerCase();
  const aliases = {
    mo: 'mo', mon: 'mo', monday: 'mo', montag: 'mo', понедельник: 'mo', пн: 'mo',
    tu: 'tu', tue: 'tu', tuesday: 'tu', dienstag: 'tu', вторник: 'tu', вт: 'tu',
    we: 'we', wed: 'we', wednesday: 'we', mittwoch: 'we', среда: 'we', ср: 'we',
    th: 'th', thu: 'th', thursday: 'th', donnerstag: 'th', четверг: 'th', чт: 'th',
    fr: 'fr', fri: 'fr', friday: 'fr', freitag: 'fr', пятница: 'fr', пт: 'fr',
    sa: 'sa', sat: 'sa', saturday: 'sa', samstag: 'sa', суббота: 'sa', сб: 'sa',
    su: 'su', sun: 'su', sunday: 'su', sonntag: 'su', воскресенье: 'su', вс: 'su',
  };
  return aliases[normalized] || '';
}

function dayOrder_(day) {
  return ['mo', 'tu', 'we', 'th', 'fr', 'sa', 'su'].indexOf(day);
}

function validCallback_(value) {
  return /^[A-Za-z_$][0-9A-Za-z_$.]{0,80}$/.test(String(value || ''));
}

function validOrigin_(value) {
  return /^https:\/\/[A-Za-z0-9.-]+(?::\d+)?$/.test(String(value || ''));
}

function escapeHtml_(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function publicErrorCode_(error) {
  const allowed = [
    'invalid_name', 'invalid_email', 'privacy_required', 'class_required',
    'spam', 'busy', 'unknown_action',
  ];
  const message = String(error && error.message || error || 'server_error').split(':')[0];
  return allowed.indexOf(message) !== -1 ? message : 'server_error';
}

function log_(level, event, details) {
  try {
    const spreadsheet = getSpreadsheet_();
    const sheet = ensureSheet_(spreadsheet, LF_SHEETS.LOGS, ['created_at', 'level', 'event', 'details']);
    sheet.appendRow([new Date(), level, event, clean_(details && (details.stack || details.message) || details, 3000)]);
  } catch (ignored) {
    console.error(level, event, details);
  }
}

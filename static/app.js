(() => {
  'use strict';

  const root = document.documentElement;
  const lang = (root.lang || 'de').toLowerCase().startsWith('ru') ? 'ru' : 'de';
  const dayKeys = ['', 'mo', 'tu', 'we', 'th', 'fr', 'sa', 'su'];
  const copy = {
    de: {
      minutes: 'Min.',
      spots: 'freie Plätze',
      spot: 'freier Platz',
      reserve: 'Anfragen',
      scheduleError: 'Der aktuelle Kursplan konnte nicht geladen werden. Die zuletzt veröffentlichte Version bleibt sichtbar.',
    },
    ru: {
      minutes: 'мин.',
      spots: 'свободных мест',
      spot: 'свободное место',
      reserve: 'Записаться',
      scheduleError: 'Не удалось загрузить актуальное расписание. Показана последняя опубликованная версия.',
    },
  }[lang];

  function setField(form, name, value) {
    const field = form?.elements.namedItem(name);
    if (field && 'value' in field) field.value = value || '';
  }

  function initSchedule(schedule) {
    if (!(schedule instanceof HTMLElement)) return;
    const chips = [...schedule.querySelectorAll('[data-filter-kind]')];
    const empty = schedule.querySelector('[data-schedule-empty]');
    const state = schedule._filterState || {
      day: 'all',
      direction: schedule.dataset.initialDirection || 'all',
    };
    schedule._filterState = state;

    const render = () => {
      const rows = [...schedule.querySelectorAll('[data-day][data-direction]')];
      chips.forEach((chip) => {
        const kind = chip.dataset.filterKind;
        const value = chip.dataset.filterValue;
        const active = state[kind] === value;
        chip.classList.toggle('is-active', active);
        chip.setAttribute('aria-pressed', String(active));
      });
      let visible = 0;
      rows.forEach((row) => {
        const dayMatch = state.day === 'all' || row.dataset.day === state.day;
        const directionMatch = state.direction === 'all' || row.dataset.direction === state.direction;
        const show = dayMatch && directionMatch;
        row.hidden = !show;
        if (show) visible += 1;
      });
      if (empty) empty.hidden = visible !== 0;
    };

    if (!schedule.dataset.filtersReady) {
      chips.forEach((chip) => {
        chip.addEventListener('click', () => {
          const kind = chip.dataset.filterKind;
          const value = chip.dataset.filterValue;
          if (!kind || !value) return;
          state[kind] = value;
          render();
        });
      });
      schedule.dataset.filtersReady = 'true';
    }
    schedule._renderFilters = render;
    render();
  }

  document.querySelectorAll('[data-schedule]').forEach(initSchedule);

  const dialog = document.querySelector('#booking-dialog');
  const form = dialog instanceof HTMLDialogElement ? dialog.querySelector('[data-booking-form]') : null;
  const endpoint = form?.dataset.backendEndpoint?.trim() || '';
  let pendingSubmit = null;

  function clearBookingStatus() {
    const status = form?.querySelector('[data-booking-status]');
    if (!status) return;
    status.textContent = '';
    status.className = 'booking-status';
  }

  function setBookingStatus(message, type = '') {
    const status = form?.querySelector('[data-booking-status]');
    if (!status) return;
    status.textContent = message;
    status.className = `booking-status${type ? ` booking-status--${type}` : ''}`;
  }

  function openBooking(trigger) {
    if (!(dialog instanceof HTMLDialogElement) || !(form instanceof HTMLFormElement)) return;
    const directUrl = trigger.dataset.bookingUrl;
    if (directUrl) return;

    const course = trigger.dataset.course || '';
    setField(form, 'course', course);
    setField(form, 'class_title', course);
    setField(form, 'class_id', trigger.dataset.classId || '');
    setField(form, 'class_date', trigger.dataset.classDate || '');
    setField(form, 'class_time', trigger.dataset.classTime || '');
    setField(form, 'form_started_at', String(Date.now()));
    clearBookingStatus();
    dialog.showModal();
    document.body.classList.add('dialog-open');
    window.setTimeout(() => form.querySelector('input:not([type="hidden"])')?.focus(), 30);
  }

  function closeBooking() {
    if (!(dialog instanceof HTMLDialogElement)) return;
    dialog.close();
    document.body.classList.remove('dialog-open');
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-booking-trigger]');
    if (!trigger) return;
    if (trigger.dataset.bookingUrl) return;
    event.preventDefault();
    openBooking(trigger);
  });

  if (dialog instanceof HTMLDialogElement) {
    dialog.querySelectorAll('[data-dialog-close]').forEach((button) => button.addEventListener('click', closeBooking));
    dialog.addEventListener('click', (event) => {
      const box = dialog.getBoundingClientRect();
      const outside = event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom;
      if (outside) closeBooking();
    });
    dialog.addEventListener('close', () => document.body.classList.remove('dialog-open'));
  }

  function mailtoFallback(bookingForm) {
    const data = new FormData(bookingForm);
    const target = bookingForm.dataset.email || '';
    const brand = bookingForm.dataset.brand || 'Lesch Flow';
    const name = String(data.get('name') || '').trim();
    const email = String(data.get('email') || '').trim();
    const phone = String(data.get('phone') || '').trim();
    const course = String(data.get('course') || '').trim();
    const message = String(data.get('message') || '').trim();
    const subject = lang === 'ru' ? `Запрос на занятие: ${course || brand}` : `Kursanfrage: ${course || brand}`;
    const lines = lang === 'ru'
      ? [`Имя: ${name}`, `Email: ${email}`, `Телефон: ${phone}`, `Занятие: ${course}`, '', message]
      : [`Name: ${name}`, `E-Mail: ${email}`, `Telefon: ${phone}`, `Kurs: ${course}`, '', message];
    window.location.href = `mailto:${encodeURIComponent(target)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(lines.join('\n'))}`;
    closeBooking();
  }

  function createNonce() {
    if (window.crypto?.getRandomValues) {
      const bytes = new Uint8Array(16);
      window.crypto.getRandomValues(bytes);
      return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
    }
    return `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
  }

  function isGoogleScriptOrigin(origin) {
    try {
      const url = new URL(origin);
      return url.protocol === 'https:' && (
        url.hostname === 'script.google.com' ||
        url.hostname.endsWith('.googleusercontent.com')
      );
    } catch (_) {
      return false;
    }
  }

  function finishBackendSubmit(ok, payload = {}) {
    if (!pendingSubmit) return;
    window.clearTimeout(pendingSubmit.timeout);
    const { button, originalLabel, iframe, transport, bookingForm } = pendingSubmit;
    if (button) {
      button.disabled = false;
      button.textContent = originalLabel;
    }

    if (ok) {
      const prefix = payload.duplicate ? bookingForm.dataset.messageDuplicate : bookingForm.dataset.messageSuccess;
      setBookingStatus(`${prefix || ''} ${payload.bookingId || ''}`.trim(), 'success');
      bookingForm.reset();
      setField(bookingForm, 'form_started_at', String(Date.now()));
      bookingForm.dispatchEvent(new CustomEvent('leschflow:booking-success', { detail: payload }));
    } else {
      setBookingStatus(bookingForm.dataset.messageError || 'Request failed.', 'error');
      bookingForm.dispatchEvent(new CustomEvent('leschflow:booking-error', { detail: payload }));
    }

    window.setTimeout(() => {
      iframe?.remove();
      transport?.remove();
    }, 500);
    pendingSubmit = null;
  }

  window.addEventListener('message', (event) => {
    if (!pendingSubmit || !isGoogleScriptOrigin(event.origin)) return;
    const payload = event.data;
    if (!payload || payload.nonce !== pendingSubmit.nonce) return;
    finishBackendSubmit(Boolean(payload.ok), payload);
  });

  function submitToBackend(bookingForm) {
    const privacy = bookingForm.elements.namedItem('privacy_accepted');
    if (privacy instanceof HTMLInputElement && !privacy.checked) {
      setBookingStatus(bookingForm.dataset.messagePrivacy || '', 'error');
      privacy.focus();
      return;
    }
    if (!bookingForm.reportValidity() || pendingSubmit) return;

    setField(bookingForm, 'class_title', String(bookingForm.elements.namedItem('course')?.value || ''));
    const button = bookingForm.querySelector('[type="submit"]');
    const originalLabel = button?.textContent || '';
    if (button) {
      button.disabled = true;
      button.textContent = bookingForm.dataset.messageSending || originalLabel;
    }
    clearBookingStatus();

    const iframe = document.createElement('iframe');
    iframe.name = `lf-booking-frame-${Date.now()}`;
    iframe.className = 'booking-hidden-frame';
    iframe.setAttribute('title', '');
    document.body.appendChild(iframe);

    const transport = document.createElement('form');
    transport.method = 'POST';
    transport.action = endpoint;
    transport.target = iframe.name;
    transport.className = 'booking-transport-form';

    const data = new FormData(bookingForm);
    const nonce = createNonce();
    data.set('action', 'booking');
    data.set('language', lang);
    data.set('source_url', window.location.href);
    data.set('user_agent', navigator.userAgent);
    data.set('nonce', nonce);
    data.forEach((value, key) => {
      if (value instanceof File) return;
      const input = document.createElement('input');
      input.type = 'hidden';
      input.name = key;
      input.value = String(value);
      transport.appendChild(input);
    });
    document.body.appendChild(transport);

    pendingSubmit = {
      bookingForm,
      button,
      originalLabel,
      iframe,
      transport,
      nonce,
      timeout: window.setTimeout(() => finishBackendSubmit(false, { error: 'timeout' }), 18000),
    };
    transport.submit();
  }

  form?.addEventListener('submit', (event) => {
    event.preventDefault();
    if (endpoint) submitToBackend(form);
    else mailtoFallback(form);
  });

  function value(item, ...keys) {
    for (const key of keys) {
      if (item[key] !== undefined && item[key] !== null && String(item[key]).trim() !== '') return String(item[key]);
    }
    return '';
  }

  function createScheduleRow(schedule, item) {
    const day = value(item, 'day') || dayKeys[Number(item.weekday)] || '';
    const direction = value(item, 'direction').toLowerCase();
    const time = value(item, 'time', 'start_time');
    const title = value(item, `title_${lang}`, 'title_de', 'title_ru');
    const level = value(item, `level_${lang}`, 'level_de', 'level_ru');
    const duration = value(item, 'duration', 'duration_minutes');
    const spotsRaw = value(item, 'spots');
    const classDate = value(item, 'date') || schedule.querySelector(`[data-filter-kind="day"][data-filter-value="${CSS.escape(day)}"]`)?.textContent?.trim() || day;
    const course = [title, [classDate, time].filter(Boolean).join(' ')].filter(Boolean).join(', ');

    const article = document.createElement('article');
    article.className = 'schedule-row';
    article.dataset.day = day;
    article.dataset.direction = direction;

    const timeNode = document.createElement('div');
    timeNode.className = 'schedule-time';
    timeNode.textContent = time;

    const main = document.createElement('div');
    main.className = 'schedule-main';
    const label = document.createElement('div');
    label.className = 'schedule-label';
    const code = document.createElement('span');
    code.textContent = direction.toUpperCase();
    const levelNode = document.createElement('small');
    levelNode.textContent = level;
    label.append(code, levelNode);
    const heading = document.createElement('h3');
    heading.textContent = title;
    main.append(label, heading);

    const meta = document.createElement('p');
    meta.className = 'schedule-meta';
    meta.textContent = duration ? `${duration} ${copy.minutes}` : '';

    const action = document.createElement('div');
    action.className = 'schedule-action';
    const spots = document.createElement('div');
    spots.className = 'schedule-spots';
    if (spotsRaw !== '') {
      const count = Number(spotsRaw);
      spots.textContent = `${spotsRaw} ${count === 1 ? copy.spot : copy.spots}`;
    }
    const button = document.createElement('a');
    button.className = `button button-small ${schedule.classList.contains('page-schedule') ? 'button-gold' : 'button-light'}`;
    button.href = '#booking-dialog';
    button.dataset.bookingTrigger = '';
    button.dataset.course = course;
    button.dataset.classId = value(item, 'id');
    button.dataset.classDate = classDate;
    button.dataset.classTime = time;
    button.textContent = copy.reserve;
    action.append(spots, button);
    article.append(timeNode, main, meta, action);
    return article;
  }

  function renderGoogleSchedule(schedule, items) {
    const list = schedule.querySelector('.schedule-list');
    if (!list) return;
    const preset = schedule.dataset.initialDirection || 'all';
    const relevant = items.filter((item) => preset === 'all' || String(item.direction || '').toLowerCase() === preset);
    list.querySelectorAll('.schedule-row').forEach((row) => row.remove());
    const empty = list.querySelector('[data-schedule-empty]');
    relevant.forEach((item) => list.insertBefore(createScheduleRow(schedule, item), empty));
    schedule.dataset.scheduleSource = 'google';
    schedule._renderFilters?.();
  }

  function showScheduleLoading(schedule) {
    const list = schedule.querySelector('.schedule-list');
    if (!list || list.querySelector('[data-schedule-loading]')) return;
    const status = document.createElement('p');
    status.className = 'schedule-loading';
    status.dataset.scheduleLoading = '';
    status.textContent = schedule.dataset.scheduleLoadingText || '';
    list.prepend(status);
  }

  function loadGoogleSchedule() {
    if (!endpoint) return;
    const schedules = [...document.querySelectorAll('[data-schedule]')];
    if (!schedules.length) return;
    schedules.forEach(showScheduleLoading);

    const callbackName = `__leschFlowSchedule_${Math.random().toString(36).slice(2)}`;
    const loader = document.createElement('script');
    const cleanup = () => {
      window.clearTimeout(timeout);
      delete window[callbackName];
      loader.remove();
      schedules.forEach((schedule) => schedule.querySelector('[data-schedule-loading]')?.remove());
    };
    const fail = () => {
      cleanup();
      schedules.forEach((schedule) => {
        const list = schedule.querySelector('.schedule-list');
        if (!list || list.querySelector('[data-schedule-warning]')) return;
        const warning = document.createElement('p');
        warning.className = 'schedule-warning';
        warning.dataset.scheduleWarning = '';
        warning.textContent = copy.scheduleError;
        list.prepend(warning);
      });
    };
    const timeout = window.setTimeout(fail, 12000);
    window[callbackName] = (payload) => {
      cleanup();
      if (!payload?.ok || !Array.isArray(payload.schedule)) {
        fail();
        return;
      }
      schedules.forEach((schedule) => renderGoogleSchedule(schedule, payload.schedule));
    };
    loader.onerror = fail;
    loader.src = `${endpoint}?action=schedule&callback=${encodeURIComponent(callbackName)}&v=${Date.now()}`;
    document.head.appendChild(loader);
  }

  loadGoogleSchedule();

  document.querySelectorAll('.mobile-menu a').forEach((link) => {
    link.addEventListener('click', () => link.closest('details')?.removeAttribute('open'));
  });

  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  const makeStreamFrame = (src, title, background = false) => {
    const iframe = document.createElement('iframe');
    iframe.src = src;
    iframe.title = title;
    iframe.loading = background ? 'eager' : 'lazy';
    iframe.referrerPolicy = 'strict-origin-when-cross-origin';
    iframe.allow = 'accelerometer; gyroscope; autoplay; encrypted-media; picture-in-picture; fullscreen';
    iframe.setAttribute('frameborder', '0');
    if (!background) iframe.setAttribute('allowfullscreen', 'true');
    return iframe;
  };

  document.querySelectorAll('[data-stream-banner]').forEach((banner) => {
    const frameHost = banner.querySelector('[data-stream-frame]');
    const toggle = banner.querySelector('[data-stream-toggle]');
    if (!(frameHost instanceof HTMLElement)) return;

    const pickSource = () => {
      const mobile = window.matchMedia('(max-width: 720px)').matches;
      return (mobile ? banner.dataset.streamSrcMobile : banner.dataset.streamSrcDesktop) || banner.dataset.streamSrcDesktop || '';
    };
    let manuallyPaused = reducedMotion.matches;
    let activeSource = '';

    const updateToggle = (playing) => {
      if (!(toggle instanceof HTMLButtonElement)) return;
      const label = playing ? toggle.dataset.labelPause : toggle.dataset.labelResume;
      toggle.setAttribute('aria-label', label || '');
      toggle.setAttribute('aria-pressed', String(!playing));
      const icon = toggle.querySelector('span');
      if (icon) icon.textContent = playing ? 'Ⅱ' : '▶';
    };

    const stop = () => {
      frameHost.replaceChildren();
      activeSource = '';
      banner.classList.remove('is-playing');
      updateToggle(false);
    };

    const start = () => {
      const src = pickSource();
      if (!src || document.hidden || manuallyPaused) return;
      if (activeSource === src && frameHost.querySelector('iframe')) return;
      frameHost.replaceChildren(makeStreamFrame(src, `${document.title} – video`, true));
      activeSource = src;
      banner.classList.add('is-playing');
      updateToggle(true);
    };

    if (toggle instanceof HTMLButtonElement) {
      toggle.addEventListener('click', () => {
        const playing = Boolean(frameHost.querySelector('iframe'));
        manuallyPaused = playing;
        if (playing) stop();
        else {
          manuallyPaused = false;
          start();
        }
      });
    }

    const resizeObserver = new ResizeObserver(() => {
      if (!manuallyPaused && activeSource && activeSource !== pickSource()) {
        stop();
        start();
      }
    });
    resizeObserver.observe(document.documentElement);
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stop();
      else if (!manuallyPaused) start();
    });
    reducedMotion.addEventListener?.('change', (event) => {
      manuallyPaused = event.matches;
      if (event.matches) stop();
      else start();
    });

    updateToggle(false);
    start();
  });

  document.querySelectorAll('[data-stream-overview]').forEach((card) => {
    const frameHost = card.querySelector('[data-stream-frame]');
    const play = card.querySelector('[data-stream-play]');
    if (!(frameHost instanceof HTMLElement) || !(play instanceof HTMLButtonElement)) return;
    play.addEventListener('click', () => {
      const src = card.dataset.streamSrc || '';
      if (!src) return;
      frameHost.replaceChildren(makeStreamFrame(src, card.querySelector('h3')?.textContent || document.title));
      card.classList.add('is-playing');
      play.hidden = true;
    });
  });
})();

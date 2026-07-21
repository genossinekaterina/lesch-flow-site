(() => {
  const root = document.documentElement;

  document.querySelectorAll('[data-schedule]').forEach((schedule) => {
    const chips = [...schedule.querySelectorAll('[data-filter-kind]')];
    const rows = [...schedule.querySelectorAll('[data-day][data-direction]')];
    const empty = schedule.querySelector('[data-schedule-empty]');
    const state = {
      day: 'all',
      direction: schedule.dataset.initialDirection || 'all',
    };

    const render = () => {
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

    chips.forEach((chip) => {
      chip.addEventListener('click', () => {
        const kind = chip.dataset.filterKind;
        const value = chip.dataset.filterValue;
        if (!kind || !value) return;
        state[kind] = value;
        render();
      });
    });
    render();
  });

  const dialog = document.querySelector('#booking-dialog');
  if (dialog instanceof HTMLDialogElement) {
    const form = dialog.querySelector('form');
    const courseInput = dialog.querySelector('[name="course"]');
    const closeButtons = dialog.querySelectorAll('[data-dialog-close]');
    const triggers = document.querySelectorAll('[data-booking-trigger]');

    triggers.forEach((trigger) => {
      trigger.addEventListener('click', (event) => {
        const directUrl = trigger.dataset.bookingUrl;
        if (directUrl) return;
        event.preventDefault();
        if (courseInput instanceof HTMLInputElement) courseInput.value = trigger.dataset.course || '';
        dialog.showModal();
        document.body.classList.add('dialog-open');
      });
    });

    const close = () => {
      dialog.close();
      document.body.classList.remove('dialog-open');
    };
    closeButtons.forEach((button) => button.addEventListener('click', close));
    dialog.addEventListener('click', (event) => {
      const box = dialog.getBoundingClientRect();
      const outside = event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom;
      if (outside) close();
    });
    dialog.addEventListener('close', () => document.body.classList.remove('dialog-open'));

    form?.addEventListener('submit', (event) => {
      event.preventDefault();
      const data = new FormData(form);
      const target = form.dataset.email || '';
      const brand = form.dataset.brand || 'Lesch Flow';
      const lang = root.lang || 'de';
      const name = String(data.get('name') || '').trim();
      const email = String(data.get('email') || '').trim();
      const course = String(data.get('course') || '').trim();
      const message = String(data.get('message') || '').trim();
      const subject = lang === 'ru' ? `Запрос на занятие: ${course || brand}` : `Kursanfrage: ${course || brand}`;
      const lines = lang === 'ru'
        ? [`Имя: ${name}`, `Email: ${email}`, `Занятие: ${course}`, '', message]
        : [`Name: ${name}`, `E-Mail: ${email}`, `Kurs: ${course}`, '', message];
      window.location.href = `mailto:${encodeURIComponent(target)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(lines.join('\n'))}`;
      close();
    });
  }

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

  document.querySelectorAll('[data-loop-banner]').forEach((banner) => {
    const video = banner.querySelector('[data-loop-video]');
    const toggle = banner.querySelector('[data-loop-toggle]');
    if (!(video instanceof HTMLVideoElement)) return;

    const mobileQuery = window.matchMedia('(max-width: 720px)');
    const saveData = Boolean(navigator.connection?.saveData);
    let manuallyPaused = reducedMotion.matches || saveData;
    let visible = true;
    let activeKey = '';

    const pickSources = () => {
      const mobile = mobileQuery.matches;
      return {
        webm: (mobile ? banner.dataset.webmMobile : banner.dataset.webmDesktop) || banner.dataset.webmDesktop || '',
        mp4: (mobile ? banner.dataset.mp4Mobile : banner.dataset.mp4Desktop) || banner.dataset.mp4Desktop || '',
      };
    };

    const updateToggle = (playing) => {
      if (!(toggle instanceof HTMLButtonElement)) return;
      const label = playing ? toggle.dataset.labelPause : toggle.dataset.labelResume;
      toggle.setAttribute('aria-label', label || '');
      toggle.setAttribute('aria-pressed', String(!playing));
      const icon = toggle.querySelector('span');
      if (icon) icon.textContent = playing ? 'Ⅱ' : '▶';
    };

    const loadSources = () => {
      const sources = pickSources();
      const key = `${sources.webm}|${sources.mp4}`;
      if (!key.replace('|', '') || key === activeKey) return Boolean(activeKey);
      video.pause();
      video.replaceChildren();
      if (sources.webm) {
        const source = document.createElement('source');
        source.src = sources.webm;
        source.type = 'video/webm';
        video.append(source);
      }
      if (sources.mp4) {
        const source = document.createElement('source');
        source.src = sources.mp4;
        source.type = 'video/mp4';
        video.append(source);
      }
      activeKey = key;
      video.load();
      return true;
    };

    const stop = () => {
      video.pause();
      banner.classList.remove('is-playing');
      updateToggle(false);
    };

    const start = async (force = false) => {
      if (document.hidden || !visible || (manuallyPaused && !force) || !loadSources()) return;
      try {
        await video.play();
      } catch {
        banner.classList.remove('is-playing');
        updateToggle(false);
      }
    };

    video.addEventListener('playing', () => {
      banner.classList.add('is-playing');
      updateToggle(true);
    });
    video.addEventListener('pause', () => {
      banner.classList.remove('is-playing');
      updateToggle(false);
    });
    video.addEventListener('error', stop);

    if (toggle instanceof HTMLButtonElement) {
      toggle.addEventListener('click', () => {
        if (!video.paused) {
          manuallyPaused = true;
          stop();
          return;
        }
        manuallyPaused = false;
        start(true);
      });
    }

    const observer = new IntersectionObserver((entries) => {
      visible = entries.some((entry) => entry.isIntersecting);
      if (visible && !manuallyPaused) start();
      else if (!visible) stop();
    }, { rootMargin: '180px 0px', threshold: 0.08 });
    observer.observe(banner);

    const switchSource = () => {
      const wasPlaying = !video.paused;
      activeKey = '';
      video.replaceChildren();
      if (wasPlaying && !manuallyPaused) start();
    };
    mobileQuery.addEventListener?.('change', switchSource);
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
    if (!manuallyPaused) start();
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

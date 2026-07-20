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
})();

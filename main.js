(() => {
  const $ = (s) => document.querySelector(s);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- hero cylinder ---------- */
  const hero = $('#hero');
  const mover = $('#mover');
  const chamber = $('#chamber');
  const drop = $('#drop');
  const slider = $('#stroke');
  const out = $('#stroke-out');
  const dimline = $('#dimline');
  const ext1 = $('#ext1');
  const tick1 = $('#tick1');
  const dimtext = $('#dimtext');

  const X0 = 150;      // piston left edge when retracted
  const TRAVEL = 430;  // svg units of travel
  const MAX_MM = 400;  // schematic stroke label

  let target = 0;      // 0..1 wanted
  let current = 0;     // 0..1 shown
  let manual = false;  // user is dragging the slider

  function render(s) {
    const x = X0 + s * TRAVEL;
    mover.setAttribute('transform', `translate(${x} 0)`);
    chamber.setAttribute('width', Math.max(0, x - 136));
    const mid = 136 + (x - 136) / 2;
    drop.setAttribute('transform', `translate(${mid} 200)`);
    drop.style.opacity = x - 136 > 70 ? 1 : 0;

    ext1.setAttribute('x1', x); ext1.setAttribute('x2', x);
    tick1.setAttribute('d', `M${x} 338v16`);
    dimline.setAttribute('x2', x);
    const mm = Math.round(s * MAX_MM);
    dimtext.setAttribute('x', Math.min(x + 10, 640));
    dimtext.textContent = `STROKE ${mm} mm`;
    out.textContent = `${mm} mm`;
    slider.value = mm;
  }

  function scrollProgress() {
    const r = hero.getBoundingClientRect();
    const total = hero.offsetHeight - innerHeight;
    return total > 0 ? Math.min(1, Math.max(0, -r.top / (total * 0.85))) : 0;
  }

  function tick() {
    if (Math.abs(target - current) > 0.0005) {
      current += (target - current) * 0.14;
      render(current);
      requestAnimationFrame(tick);
    } else { current = target; render(current); running = false; }
  }
  let running = false;
  const kick = () => { if (!running) { running = true; requestAnimationFrame(tick); } };

  if (reduce) {
    render(0.6); slider.value = 240;
  } else {
    addEventListener('scroll', () => {
      if (manual) return;
      target = scrollProgress(); kick();
    }, { passive: true });
    render(0);
  }

  slider.addEventListener('input', () => {
    manual = true;
    target = Number(slider.value) / MAX_MM;
    if (reduce) { current = target; render(current); } else kick();
  });
  // hand control back to scrolling once the user scrolls again
  addEventListener('wheel', () => { manual = false; }, { passive: true });
  addEventListener('touchmove', () => { manual = false; }, { passive: true });

  /* ---------- bore diameter demo ---------- */
  const bore = $('#bore');
  const hole = $('#bore-hole');
  const boreOut = $('#bore-out');
  const setBore = () => {
    hole.style.width = `${bore.value}%`;
    boreOut.textContent = `Ø ${bore.value} mm`;
  };
  bore.addEventListener('input', setBore); setBore();

  /* ---------- process line ---------- */
  const steps = $('#steps');
  const items = [...steps.children];
  function updateSteps() {
    const r = steps.getBoundingClientRect();
    const p = Math.min(1, Math.max(0, (innerHeight * 0.8 - r.top) / (r.height + innerHeight * 0.2)));
    const wide = matchMedia('(min-width:901px)').matches;
    steps.style.setProperty('--p', wide ? p : 0);
    items.forEach((li, i) => li.classList.toggle('on', p >= i / items.length + 0.05 || !wide));
  }
  if (reduce) { steps.style.setProperty('--p', 1); items.forEach(li => li.classList.add('on')); }
  else { addEventListener('scroll', updateSteps, { passive: true }); addEventListener('resize', updateSteps); updateSteps(); }

  /* ---------- years since 1972 ---------- */
  const years = $('#years');
  const nowYears = new Date().getFullYear() - Number(years.dataset.since);
  if (reduce || !('IntersectionObserver' in window)) years.textContent = nowYears;
  else {
    new IntersectionObserver((e, o) => {
      if (!e[0].isIntersecting) return;
      o.disconnect();
      const t0 = performance.now();
      const step = (t) => {
        const k = Math.min(1, (t - t0) / 1200);
        years.textContent = Math.round(nowYears * (1 - Math.pow(1 - k, 3)));
        if (k < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    }, { threshold: 0.6 }).observe(years);
  }
})();

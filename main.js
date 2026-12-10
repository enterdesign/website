(() => {
  /* header height drives the pinned stage and anchor offset */
  const nav = document.querySelector('.nav');
  const setNavH = () => document.documentElement.style.setProperty('--nav-h', nav.offsetHeight + 'px');
  setNavH(); addEventListener('resize', setNavH);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(setNavH);

  /* in-page links jump straight to the section, no scrolling through the whole animation */
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[href^="#"]');
    if (!a) return;
    const id = a.getAttribute('href').slice(1);
    const t = id ? document.getElementById(id) : document.body;
    if (!t) return;
    e.preventDefault();
    const y = id === 'top' || !id ? 0 : t.getBoundingClientRect().top + scrollY - nav.offsetHeight;
    scrollTo({ top: y, behavior: 'instant' });
    history.replaceState(null, '', id ? '#' + id : location.pathname);
  });

  /* stage shortcuts in the story rail */
  const BOUNDS = [0, 0.12, 0.38, 0.60, 0.82];
  document.querySelectorAll('#rail button').forEach((b) => b.addEventListener('click', () => {
    const story = document.querySelector('#story'), stage = document.querySelector('.stage');
    const total = story.offsetHeight - stage.offsetHeight;
    const i = Number(b.dataset.step);
    scrollTo({ top: story.offsetTop + total * (BOUNDS[i] + (i ? 0.01 : 0)), behavior: 'instant' });
  }));

  const years = document.querySelector('#years');
  if (!years) return;
  const n = new Date().getFullYear() - Number(years.dataset.since);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce || !('IntersectionObserver' in window)) { years.textContent = n; return; }
  new IntersectionObserver((e, o) => {
    if (!e[0].isIntersecting) return;
    o.disconnect();
    const t0 = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - t0) / 1200);
      years.textContent = Math.round(n * (1 - Math.pow(1 - k, 3)));
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }, { threshold: 0.6 }).observe(years);
})();

/**
 * Global UI interactions: Dark mode toggle, mobile nav drawer, flash dismissal.
 */
(function () {
  const themeBtn = document.getElementById('themeToggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      const root = document.documentElement;
      const isDark = root.getAttribute('data-theme') === 'dark';
      const next = isDark ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      localStorage.setItem('pht-theme', next);
      // Notify chart.js controller if present on the page
      window.dispatchEvent(new CustomEvent('pht:theme-change', { detail: { theme: next } }));
    });
  }

  const navToggle = document.getElementById('navToggle');
  const navLinks = document.getElementById('navLinks');
  if (navToggle && navLinks) {
    navToggle.addEventListener('click', function () {
      const open = navLinks.classList.toggle('is-open');
      navToggle.setAttribute('aria-expanded', String(open));
    });
  }

  document.querySelectorAll('.flash-close').forEach(function (btn) {
    btn.addEventListener('click', function () {
      const flash = btn.closest('.flash');
      if (flash) flash.remove();
    });
  });
})();

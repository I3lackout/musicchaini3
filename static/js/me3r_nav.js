document.addEventListener('DOMContentLoaded', () => {
  const nav = document.querySelector('nav.me3r-secondary-nav');
  if (!nav) {
    return;
  }
  const navLinks = Array.from(nav.querySelectorAll('.me3r-secondary-nav__btn'));
  if (!navLinks.length) {
    return;
  }

  const highlight = (panelId) => {
    let matched = false;
    navLinks.forEach((link) => {
      const isActive = link.dataset.panel === panelId;
      link.classList.toggle('is-active', isActive);
      link.setAttribute('aria-pressed', isActive ? 'true' : 'false');
      if (isActive) {
        matched = true;
      }
    });
    if (!matched) {
      const fallback = navLinks[0];
      fallback.classList.add('is-active');
      fallback.setAttribute('aria-pressed', 'true');
    }
  };

  const activePanel = nav.dataset.activePanel?.trim();
  highlight(activePanel || navLinks[0].dataset.panel);

  navLinks.forEach((link) => {
    link.addEventListener('click', () => {
      highlight(link.dataset.panel);
    });
  });
});

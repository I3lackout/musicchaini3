(function () {
  const MOBILE_UA =
    /Mobile|Android|iPhone|iPod|webOS|BlackBerry|Opera Mini|IEMobile|Windows Phone|iPad|CriOS|FxiOS|SamsungBrowser|Kindle|Silk/i;

  const shouldUseMobileWeb = () => {
    const ua = navigator.userAgent || '';
    const narrow = window.matchMedia('(max-width: 768px)').matches;
    const touch = (navigator.maxTouchPoints || 0) > 0;
    return MOBILE_UA.test(ua) || (narrow && touch);
  };

  const enableMobileWeb = () => {
    if (!shouldUseMobileWeb()) return false;
    document.documentElement.classList.add('mc-mobile-web');
    document.body?.classList.add('mc-mobile-web');
    if (document.body?.dataset?.username) {
      document.body.classList.add('mc-mobile-auth');
    }
    return true;
  };

  const initMobileNav = () => {
    if (!document.body.classList.contains('mc-mobile-web') && !enableMobileWeb()) return;

    const drawer = document.getElementById('mobile-nav-drawer');
    const panel = document.getElementById('mobile-nav-panel');
    const backdrop = document.getElementById('mobile-drawer-backdrop');
    const topToggle = document.getElementById('mobile-nav-toggle');
    const drawerToggle = document.getElementById('mobile-drawer-toggle');
    const closeBtn = document.getElementById('mobile-drawer-close');
    const tabs = document.querySelectorAll('.mobile-tab[data-nav]');
    const openClass = 'is-open';
    const activeClass = 'is-active';

    const path = window.location.pathname.replace(/\/+$/, '') || '/';

    const navMatchers = {
      dashboard: (p) => p === '/dashboard' || p.startsWith('/dashboard/'),
      stream: (p) => p === '/stream' || p.startsWith('/stream/'),
      musicchain: (p) => p === '/musicchain' || p.startsWith('/musicchain/'),
      library: (p) => p === '/library' || p.startsWith('/library/'),
      profile: (p) =>
        /^\/user\//.test(p) ||
        p.startsWith('/profile') ||
        p.startsWith('/settings') ||
        p === '/upload-profile-picture-page' ||
        p === '/upload-background-picture-page' ||
        p === '/login' ||
        p === '/signup' ||
        p.startsWith('/start/'),
    };

    tabs.forEach((tab) => {
      const key = tab.dataset.nav;
      if (key === 'more') return;
      const match = navMatchers[key];
      if (match && match(path)) {
        tab.classList.add(activeClass);
        tab.setAttribute('aria-current', 'page');
      }
    });

    const setDrawerOpen = (open) => {
      if (!drawer) return;

      drawer.classList.toggle(openClass, open);
      drawer.setAttribute('aria-hidden', open ? 'false' : 'true');
      document.body.classList.toggle('is-drawer-open', open);

      [topToggle, drawerToggle].forEach((btn) => {
        if (!btn) return;
        btn.classList.toggle(openClass, open);
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      });

      if (drawerToggle) {
        drawerToggle.classList.toggle(activeClass, open);
      }

      if (open && closeBtn) {
        closeBtn.focus();
      } else if (!open && topToggle) {
        topToggle.focus();
      }
    };

    const closeDrawer = () => setDrawerOpen(false);
    const toggleDrawer = () => setDrawerOpen(!drawer.classList.contains(openClass));

    topToggle?.addEventListener('click', toggleDrawer);
    drawerToggle?.addEventListener('click', toggleDrawer);
    closeBtn?.addEventListener('click', closeDrawer);
    backdrop?.addEventListener('click', closeDrawer);

    panel?.querySelectorAll('a[href]').forEach((link) => {
      link.addEventListener('click', closeDrawer);
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && drawer?.classList.contains(openClass)) {
        closeDrawer();
      }
    });

    window.addEventListener('resize', () => {
      if (window.innerWidth > 768 && drawer?.classList.contains(openClass)) {
        closeDrawer();
      }
      if (!shouldUseMobileWeb()) {
        document.documentElement.classList.remove('mc-mobile-web');
        document.body.classList.remove('mc-mobile-web');
        closeDrawer();
      } else {
        enableMobileWeb();
      }
    });
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initMobileNav);
  } else {
    initMobileNav();
  }
})();

/**
 * Mobile web dashboard — stay on /dashboard with hash section routing;
 * /dashboard/live opens in-page without kicking users to /app install.
 */
(function () {
  'use strict';

  function isMobileWeb() {
    return (
      document.documentElement.classList.contains('mc-mobile-web') ||
      document.body.classList.contains('mc-mobile-web')
    );
  }

  function dashboardPath() {
    return (window.location.pathname || '').replace(/\/+$/, '') || '/';
  }

  function onDashboardView() {
    const p = dashboardPath();
    return p === '/dashboard' || p.startsWith('/dashboard/');
  }

  function initDashboardMobileWeb() {
    if (!isMobileWeb() || !onDashboardView()) {
      return;
    }

    try {
      sessionStorage.setItem('mc_mobile_web_dashboard', '1');
    } catch (_e) {
      /* ignore */
    }

    document.body.classList.add('mc-dashboard-mobile-view');

    // Keep bottom tab on Dashboard while browsing /dashboard/*
    const dashTab = document.querySelector('.mobile-tab[data-nav="dashboard"]');
    if (dashTab) {
      document.querySelectorAll('.mobile-tab[data-nav]').forEach((tab) => {
        if (tab.dataset.nav === 'more') return;
        tab.classList.remove('is-active');
        tab.removeAttribute('aria-current');
      });
      dashTab.classList.add('is-active');
      dashTab.setAttribute('aria-current', 'page');
    }

    // /dashboard — promote hash / internal tab navigation (overview, network, …)
    if (dashboardPath() === '/dashboard') {
      const liveTab = document.querySelector('.nav-tab.live-metricz-tab[href="/dashboard/live"]');
      if (liveTab) {
        liveTab.addEventListener('click', function (event) {
          event.preventDefault();
          window.location.assign('/dashboard/live');
        });
      }

      // Same-origin dashboard links inside content → in-web navigation
      document.querySelectorAll('.dashboard-container a[href], .dashboard-nav a[href]').forEach((link) => {
        link.addEventListener('click', function (event) {
          const href = (link.getAttribute('href') || '').trim();
          if (!href || href.startsWith('#') || href.startsWith('mailto:') || href.startsWith('tel:')) {
            return;
          }
          let url;
          try {
            url = new URL(href, window.location.origin);
          } catch (_err) {
            return;
          }
          if (url.origin !== window.location.origin) {
            return;
          }
          const sub = url.pathname.replace(/\/+$/, '') || '/';
          if (sub === '/dashboard' || sub.startsWith('/dashboard/')) {
            if (sub === '/dashboard' && url.hash) {
              event.preventDefault();
              const sectionId = url.hash.replace(/^#/, '');
              if (typeof window.dashboardShowSection === 'function' && sectionId) {
                window.dashboardShowSection(sectionId);
              } else {
                window.location.assign(url.pathname + url.search + url.hash);
              }
            }
            // /dashboard/live and other subpaths: normal navigation (exempt from /app redirect)
          }
        });
      });
    }

    // /dashboard/live — back tab returns to main dashboard (preserve last section)
    if (dashboardPath() === '/dashboard/live') {
      const backLink = document.querySelector('.nav-tabs a[href*="dashboard"]');
      if (backLink) {
        backLink.addEventListener('click', function (event) {
          event.preventDefault();
          let target = '/dashboard';
          try {
            const saved = localStorage.getItem('dashboardActiveSection');
            if (saved) {
              target = '/dashboard#' + saved;
            }
          } catch (_e) {
            /* ignore */
          }
          window.location.assign(target);
        });
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initDashboardMobileWeb);
  } else {
    initDashboardMobileWeb();
  }
})();

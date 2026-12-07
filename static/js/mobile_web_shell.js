/**
 * Mobile web app — bottom tabs navigate only to main shell pages (with pwa=1).
 */
(function () {
  'use strict';

  var shell = window.McMobileShell;
  if (!shell) return;

  function isMobileWeb() {
    return (
      document.documentElement.classList.contains('mc-mobile-web') ||
      document.body.classList.contains('mc-mobile-web')
    );
  }

  function initShellNav() {
    if (!isMobileWeb()) return;

    var path = shell.normalizePath(window.location.pathname);
    if (shell.isMainTabRoute(path)) {
      shell.markShellSession();
    }

    var activeClass = 'is-active';
    var tabs = document.querySelectorAll('.mobile-tabbar .mobile-tab[data-nav]');

    function syncActiveTab() {
      var current = shell.tabKeyForPath(window.location.pathname);
      tabs.forEach(function (tab) {
        var key = tab.dataset.nav;
        if (key === 'more') return;
        if (key === current) {
          tab.classList.add(activeClass);
          tab.setAttribute('aria-current', 'page');
        } else {
          tab.classList.remove(activeClass);
          tab.removeAttribute('aria-current');
        }
      });
    }

    syncActiveTab();

    tabs.forEach(function (tab) {
      var key = tab.dataset.nav;
      if (key === 'more') return;

      tab.addEventListener('click', function (event) {
        var href = (tab.getAttribute('href') || '').trim();
        if (!href || href.charAt(0) === '#') return;

        event.preventDefault();
        shell.markShellSession();

        var target = shell.withShellQuery(href);
        var tabDef = shell.MAIN_TABS[key];
        if (tabDef && tabDef.root && key !== 'profile') {
          target = shell.withShellQuery(tabDef.root);
        }

        if (shell.tabKeyForPath(window.location.pathname) === key) {
          syncActiveTab();
          window.scrollTo({ top: 0, behavior: 'smooth' });
          return;
        }

        window.location.assign(target);
      });
    });

    var drawer = document.getElementById('mobile-nav-panel');
    if (drawer) {
      drawer.querySelectorAll('a[href]').forEach(function (link) {
        link.addEventListener('click', function (event) {
          var href = (link.getAttribute('href') || '').trim();
          if (!href || href.charAt(0) === '#') return;

          var url;
          try {
            url = new URL(href, window.location.origin);
          } catch (_e) {
            return;
          }
          if (url.origin !== window.location.origin) return;

          event.preventDefault();
          shell.markShellSession();
          window.location.assign(shell.withShellQuery(href));
        });
      });
    }

    var brand = document.querySelector('.mobile-topbar-brand');
    if (brand) {
      brand.addEventListener('click', function (event) {
        var href = brand.getAttribute('href');
        if (!href) return;
        event.preventDefault();
        shell.markShellSession();
        window.location.assign(shell.withShellQuery('/stream'));
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initShellNav);
  } else {
    initShellNav();
  }
})();

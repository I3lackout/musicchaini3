(function () {
  'use strict';

  function isIOS() {
    return /iPhone|iPad|iPod/i.test(navigator.userAgent || '');
  }

  function isStandalone() {
    return (
      window.matchMedia('(display-mode: standalone)').matches ||
      window.navigator.standalone === true
    );
  }

  function registerServiceWorker() {
    if (!('serviceWorker' in navigator)) return;
    navigator.serviceWorker
      .register('/app/sw.js', { scope: '/' })
      .catch(function () {
        /* iOS / private mode — ignore */
      });
  }

  function markStandaloneBody() {
    if (isStandalone()) {
      document.documentElement.classList.add('mc-pwa-standalone');
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    markStandaloneBody();
    registerServiceWorker();
  });

  window.McPwa = {
    isIOS: isIOS,
    isStandalone: isStandalone,
    registerServiceWorker: registerServiceWorker,
  };
})();

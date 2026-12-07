(function () {
  'use strict';

  if (/MusicChaini3Mobile|MusicChaini3AppWebView/i.test(navigator.userAgent || '')) return;
  if (
    window.matchMedia('(display-mode: standalone)').matches ||
    window.navigator.standalone === true
  ) {
    return;
  }
  if (/[?&]pwa=1(?:&|$)/.test(window.location.search)) return;
  // Native app WebViews and embedded shell pages (?mobile_app=1 / ?app_embed=1).
  if (/[?&](?:mobile_app|app_embed)=1(?:&|$)/.test(window.location.search || '')) {
    try {
      sessionStorage.setItem('mc_mobile_web_shell', '1');
    } catch (e) {
      /* ignore */
    }
    return;
  }
  if (/[?&]desktop=1(?:&|$)/.test(window.location.search)) {
    try {
      sessionStorage.setItem('mc_desktop_site', '1');
    } catch (e) {
      /* ignore */
    }
    return;
  }
  try {
    if (sessionStorage.getItem('mc_desktop_site') === '1') return;
  } catch (e) {
    /* ignore */
  }

  // Only real mobile user agents — not desktop browsers with a narrow window.
  var mobileUA = /Mobile|Android|iPhone|iPod|iPad|webOS|BlackBerry|Opera Mini|IEMobile|Windows Phone|CriOS|FxiOS|SamsungBrowser|Kindle|Silk/i.test(
    navigator.userAgent || '',
  );
  if (!mobileUA) return;

  var path = window.location.pathname || '/';
  if (path === '/app' || path.indexOf('/app/') === 0) return;
  if (path === '/search' || path.indexOf('/search/') === 0) return;
  if (path === '/track-blockchain' || path.indexOf('/track-blockchain/') === 0 || path === '/trackblockchain' || path.indexOf('/trackblockchain/') === 0) return;
  if (path.indexOf('/static/') === 0) return;
  if (path.indexOf('/api/') === 0) return;
  if (path.indexOf('/wallet/api/') === 0) return;
  if (path.indexOf('/cash/api/') === 0) return;
  if (path.indexOf('/membership/api/') === 0) return;

  // Auth flows must stay reachable on mobile browsers (signup sends verification email).
  if (
    path === '/signup' ||
    path === '/login' ||
    path === '/logout' ||
    path === '/forgot-password' ||
    path === '/reactivate' ||
    path === '/resend_verification' ||
    path.indexOf('/reset-password/') === 0 ||
    path.indexOf('/verify/') === 0 ||
    path.indexOf('/auth/') === 0
  ) {
    return;
  }

  // Mobile web shell — main tab pages stay in-browser (not /app install gate).
  function shellRoutes() {
    return window.McMobileShell;
  }
  function isShellPath(p) {
    var mc = shellRoutes();
    return mc && mc.isMainTabRoute(p);
  }
  if (isShellPath(path)) {
    try {
      sessionStorage.setItem('mc_mobile_web_shell', '1');
    } catch (e) {
      /* ignore */
    }
    return;
  }
  try {
    if (sessionStorage.getItem('mc_mobile_web_shell') === '1') {
      return;
    }
  } catch (e) {
    /* ignore */
  }

  // Legacy dashboard-only exemption (if routes script missing).
  if (path === '/dashboard' || path.indexOf('/dashboard/') === 0) {
    return;
  }

  var next = path + (window.location.search || '');
  window.location.replace('/app?next=' + encodeURIComponent(next));
})();

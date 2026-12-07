(function () {
  'use strict';

  function ua() {
    return navigator.userAgent || '';
  }

  function isIOS() {
    return /iPhone|iPad|iPod/i.test(ua());
  }

  function isAndroid() {
    return /Android/i.test(ua());
  }

  function isSmartTvBrowser() {
    return /SMART-TV|Tizen|Web0S|NetCast|HbbTV/i.test(ua());
  }

  function isStandalone() {
    if (window.McPwa && window.McPwa.isStandalone) {
      return window.McPwa.isStandalone();
    }
    return (
      window.matchMedia('(display-mode: standalone)').matches ||
      window.navigator.standalone === true
    );
  }

  function body() {
    return document.body;
  }

  function attr(name, fallback) {
    return (body() && body().getAttribute(name)) || fallback || '';
  }

  function deepLink() {
    return attr('data-deep-link', 'musicchaini3mobile://open');
  }

  function iosStore() {
    return attr('data-ios-store', '');
  }

  function androidStore() {
    return attr('data-android-store', '');
  }

  function androidPackage() {
    return attr('data-android-package', 'com.musicchaini3.mobile');
  }

  function apkReady() {
    return body() && body().getAttribute('data-apk-ready') === '1';
  }

  function apkUrl() {
    return attr('data-apk-url', '/app/download/android');
  }

  function iosEasInstallUrl() {
    return attr('data-ios-eas-install', '');
  }

  function easInstallUrl() {
    return attr('data-eas-install', '');
  }

  function pwaHomeUrl() {
    return attr('data-pwa-home', '/app/home');
  }

  function siteUrl() {
    return attr('data-site-url', '/dashboard?pwa=1&mobile_app=1');
  }

  function landingUrl() {
    var base = attr('data-landing-url', '/app');
    return base + (window.location.search || '');
  }

  function setStatus(message) {
    var status = document.getElementById('mc-app-status');
    if (status) {
      status.textContent = message;
      status.hidden = !message;
    }
  }

  function showHint() {
    var hint = document.getElementById('mc-app-hint');
    if (hint) hint.hidden = false;
  }

  function showPermissions() {
    var panel = document.getElementById('mc-app-permissions');
    if (panel) panel.hidden = false;
  }

  function scrollToEl(el) {
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function showPwaIosGuide() {
    var guide = document.getElementById('mc-app-pwa-ios-guide');
    if (guide) guide.hidden = false;
    scrollToEl(guide);
    setStatus('Follow the steps below to Add to Home Screen — free, no App Store needed.');
  }

  function openMusicChainWeb() {
    window.location.href = isStandalone() ? pwaHomeUrl() : siteUrl();
  }

  function tryDeepLinkHidden(url) {
    var iframe = document.createElement('iframe');
    iframe.setAttribute('aria-hidden', 'true');
    iframe.style.cssText = 'display:none;width:0;height:0;border:0';
    iframe.src = url;
    document.body.appendChild(iframe);
    window.setTimeout(function () {
      if (iframe.parentNode) iframe.parentNode.removeChild(iframe);
    }, 2500);
  }

  function tryOpenApp() {
    showHint();

    if (isStandalone()) {
      openMusicChainWeb();
      return;
    }

    if (isAndroid()) {
      var fallback = encodeURIComponent(landingUrl());
      var intent =
        'intent://open#Intent;scheme=musicchaini3mobile;package=' +
        encodeURIComponent(androidPackage()) +
        ';S.browser_fallback_url=' +
        fallback +
        ';end';
      window.location.href = intent;
      window.setTimeout(function () {
        tryDeepLinkHidden(deepLink());
      }, 800);
      setStatus('If the native app is not installed, use Expo or APK below.');
      return;
    }

    if (isIOS()) {
      var iosEas = iosEasInstallUrl();
      if (iosEas) {
        tryDeepLinkHidden(deepLink());
        window.setTimeout(function () {
          window.location.href = iosEas;
        }, 600);
        return;
      }
      openMusicChainWeb();
      setStatus('Opening MusicChain in Safari… Add to Home Screen from /app for an app icon.');
      return;
    }

    openMusicChainWeb();
  }

  function startInstall() {
    showPermissions();

    if (isStandalone()) {
      openMusicChainWeb();
      return;
    }

    if (isIOS()) {
      if (iosEasInstallUrl()) {
        window.location.href = iosEasInstallUrl();
        setStatus('Opening native Expo build…');
        return;
      }
      showPwaIosGuide();
      return;
    }

    if (isAndroid()) {
      var play = androidStore();
      if (play) {
        window.location.href = play;
        setStatus('Opening Google Play (Beta · Early Access)…');
        return;
      }
      if (apkReady()) {
        window.location.href = apkUrl();
        setStatus('Starting APK download…');
        return;
      }
      var eas = easInstallUrl();
      if (eas) {
        window.location.href = eas;
        setStatus('Opening Expo install page for Android…');
        return;
      }
      scrollToEl(document.getElementById('mc-app-install-help'));
      return;
    }

    if (apkReady()) {
      window.location.href = apkUrl();
      return;
    }
    scrollToEl(document.getElementById('mc-app-install-help'));
  }

  function requestNotifications() {
    var status = document.getElementById('mc-app-perm-status');
    if (!('Notification' in window)) {
      if (status) status.textContent = 'Notifications are not supported in this browser.';
      return;
    }
    Notification.requestPermission().then(function (perm) {
      if (status) {
        status.textContent =
          perm === 'granted'
            ? 'Notifications enabled.'
            : perm === 'denied'
              ? 'Notifications blocked — enable in system settings.'
              : 'Notification permission dismissed.';
      }
    });
  }

  function configurePlatformUi() {
    var installBtn = document.getElementById('mc-app-install');
    var pwaIosBtn = document.getElementById('mc-app-pwa-ios');
    var pwaOpen = document.getElementById('mc-app-pwa-open');
    var androidHelp = document.getElementById('mc-app-install-help');
    var iosGuide = document.getElementById('mc-app-pwa-ios-guide');

    if (isStandalone()) {
      if (installBtn) installBtn.hidden = true;
      if (pwaIosBtn) pwaIosBtn.hidden = true;
      if (pwaOpen) pwaOpen.hidden = false;
      if (iosGuide) iosGuide.hidden = true;
      setStatus('MusicChain is installed. Tap Open MusicChain to continue.');
      return;
    }

    if (isIOS()) {
      if (pwaIosBtn) pwaIosBtn.hidden = false;
      if (iosGuide) iosGuide.hidden = false;
      if (installBtn) installBtn.textContent = 'Install MusicChain (Home Screen)';
      if (androidHelp) androidHelp.hidden = true;
      setStatus('iPhone: tap Add to Home Screen — free install, no $99 Apple fee.');
      return;
    }

    if (isAndroid()) {
      if (iosGuide) iosGuide.hidden = true;
      var play = androidStore();
      if (play && installBtn) {
        installBtn.textContent = 'Other install options (APK / Expo)';
      } else if (apkReady() && installBtn) {
        installBtn.textContent = 'Install App (Download APK)';
      }
    }
  }

  function primeMobileLanding() {
    if (/MusicChaini3Mobile/i.test(ua())) return;
    var mobile =
      /Mobile|Android|iPhone|iPod|iPad/i.test(ua()) ||
      (window.matchMedia('(max-width: 768px)').matches && navigator.maxTouchPoints > 0);
    if (!mobile) return;

    showPermissions();
    configurePlatformUi();
  }

  function setCategory(category, updateHistory) {
    var next = category === 'tv' ? 'tv' : 'mobile';
    var mobilePanel = document.getElementById('mc-panel-mobile');
    var tvPanel = document.getElementById('mc-panel-tv');
    var mobileTab = document.getElementById('mc-tab-mobile');
    var tvTab = document.getElementById('mc-tab-tv');
    var status = document.getElementById('mc-app-status');

    if (mobilePanel) mobilePanel.hidden = next === 'tv';
    if (tvPanel) tvPanel.hidden = next !== 'tv';
    if (status) {
      if (next === 'tv' && isSmartTvBrowser()) {
        status.textContent =
          'Use "Launch MusicChain TV" above to open the TV app directly in this browser (Samsung TV browsers block .wgt downloads).';
        status.hidden = false;
      } else {
        status.hidden = next === 'tv' || !status.textContent;
      }
    }
    if (mobileTab) {
      mobileTab.classList.toggle('is-active', next !== 'tv');
      mobileTab.setAttribute('aria-selected', next !== 'tv' ? 'true' : 'false');
    }
    if (tvTab) {
      tvTab.classList.toggle('is-active', next === 'tv');
      tvTab.setAttribute('aria-selected', next === 'tv' ? 'true' : 'false');
    }
    if (body()) {
      body().setAttribute('data-active-category', next);
    }
    if (updateHistory && window.history && window.history.replaceState) {
      var targetUrl = next === 'tv' ? '/app?category=tv' : '/app';
      window.history.replaceState(null, '', targetUrl);
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    var openBtn = document.getElementById('mc-app-open');
    var installBtn = document.getElementById('mc-app-install');
    var pwaIosBtn = document.getElementById('mc-app-pwa-ios');
    var notifyBtn = document.getElementById('mc-app-enable-notify');
    var categoryTabs = document.querySelectorAll('[data-app-category]');

    if (openBtn) openBtn.addEventListener('click', tryOpenApp);
    if (installBtn) installBtn.addEventListener('click', startInstall);
    if (pwaIosBtn) pwaIosBtn.addEventListener('click', showPwaIosGuide);
    if (notifyBtn) notifyBtn.addEventListener('click', requestNotifications);

    for (var i = 0; i < categoryTabs.length; i += 1) {
      categoryTabs[i].addEventListener('click', function (ev) {
        ev.preventDefault();
        setCategory(this.getAttribute('data-app-category'), true);
      });
    }

    var activeCat = attr('data-active-category', 'mobile');
    if (/[?&](?:category|tab)=tv(?:&|$)/i.test(window.location.search || '')) {
      activeCat = 'tv';
    } else if (/[?&](?:category|tab)=mobile(?:&|$)/i.test(window.location.search || '')) {
      activeCat = 'mobile';
    } else if (isSmartTvBrowser()) {
      activeCat = 'tv';
    }

    var tvDl = document.getElementById('mc-app-tv-download');
    if (tvDl) {
      tvDl.addEventListener('click', function (ev) {
        if (!isSmartTvBrowser()) return;
        ev.preventDefault();
        setStatus(
          'Samsung TV browsers do not support downloading .wgt files directly ("function not supported"). Open musicchaini3.com/app?category=tv on your computer to download & install via Tizen Studio (Developer Mode).'
        );
        scrollToEl(document.getElementById('mc-app-tv-guide'));
      });
    }

    setCategory(activeCat, false);
    primeMobileLanding();
  });
})();

/* MusicChain PWA service worker — shell cache + offline fallback for /app */
'use strict';

var CACHE_VERSION = 'mc-pwa-v3';
var SHELL_URLS = [
  '/app',
  '/app/home',
  '/static/css/mobile_app_landing.css',
  '/static/js/mobile_app_landing.js',
  '/static/js/mc-pwa.js',
  '/static/img/DApp-musicchaini3-20261104.png',
  '/static/img/favicon.ico',
];

self.addEventListener('install', function (event) {
  event.waitUntil(
    caches.open(CACHE_VERSION).then(function (cache) {
      return cache.addAll(SHELL_URLS).catch(function () {
        /* partial cache ok */
      });
    }),
  );
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(
        keys
          .filter(function (k) {
            return k !== CACHE_VERSION;
          })
          .map(function (k) {
            return caches.delete(k);
          }),
      );
    }),
  );
  self.clients.claim();
});

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET') return;

  var url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.indexOf('/static/') === 0) {
    var isCode =
      url.pathname.indexOf('/static/js/') === 0 ||
      url.pathname.indexOf('/static/css/') === 0;

    if (isCode) {
      event.respondWith(
        fetch(req)
          .then(function (res) {
            if (res && res.status === 200) {
              var copy = res.clone();
              caches.open(CACHE_VERSION).then(function (c) {
                c.put(req, copy);
              });
            }
            return res;
          })
          .catch(function () {
            return caches.match(req);
          }),
      );
      return;
    }

    event.respondWith(
      caches.match(req).then(function (cached) {
        return (
          cached ||
          fetch(req).then(function (res) {
            if (res && res.status === 200) {
              var copy = res.clone();
              caches.open(CACHE_VERSION).then(function (c) {
                c.put(req, copy);
              });
            }
            return res;
          })
        );
      }),
    );
    return;
  }

  if (url.pathname === '/app' || url.pathname === '/app/' || url.pathname === '/app/home') {
    event.respondWith(
      fetch(req)
        .then(function (res) {
          if (res && res.status === 200) {
            var copy = res.clone();
            caches.open(CACHE_VERSION).then(function (c) {
              c.put(req, copy);
            });
          }
          return res;
        })
        .catch(function () {
          return caches.match(req).then(function (cached) {
            return cached || caches.match('/app');
          });
        }),
    );
  }
});

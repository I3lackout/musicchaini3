/**
 * Mobile web app shell — main tab routes (Dashboard, Profile, Membership, Cash, Analytics).
 * Stream / Chain / Library live in the More drawer.
 */
(function () {
  'use strict';

  var MAIN_TABS = {
    dashboard: {
      label: 'Dashboard',
      match: function (p) {
        return (
          p === '/dashboard' ||
          p.indexOf('/dashboard/') === 0 ||
          p === '/live-metricz' ||
          p === '/live_metricz'
        );
      },
      root: '/dashboard',
    },
    seednode: {
      label: 'Seed a Node',
      match: function (p) {
        return (
          p === '/seed-a-node' ||
          p.indexOf('/seed-a-node/') === 0 ||
          p === '/seed-node' ||
          p === '/seed_a_node'
        );
      },
      root: '/seed-a-node',
    },
    profile: {
      label: 'Profile',
      match: function (p) {
        if (p === '/login' || p === '/signup' || p.indexOf('/start/') === 0) {
          return false;
        }
        if (/\/start\/?$/.test(p)) {
          return false;
        }
        return (
          /^\/user\//.test(p) ||
          p.indexOf('/profile') === 0 ||
          p.indexOf('/settings') === 0 ||
          p === '/upload-profile-picture-page' ||
          p === '/upload-background-picture-page' ||
          p.indexOf('/pinteraction') === 0 ||
          p.indexOf('/user_tinteraction') === 0 ||
          p.indexOf('/TInteractions') === 0 ||
          p.indexOf('/PInteractions') === 0 ||
          p.indexOf('/SInteractions') === 0
        );
      },
      root: null,
    },
    membership: {
      label: 'Membership',
      match: function (p) {
        return p === '/membership' || p.indexOf('/membership/') === 0;
      },
      root: '/membership',
    },
    cash: {
      label: 'Cash',
      match: function (p) {
        return p === '/cash' || p.indexOf('/cash/') === 0;
      },
      root: '/cash',
    },
    analytics: {
      label: 'Analytics',
      match: function (p) {
        return (
          /\/start\/?$/.test(p) ||
          p.indexOf('/analytics') === 0 ||
          p.indexOf('/insights') === 0
        );
      },
      root: null,
    },
    about: {
      label: 'About',
      match: function (p) {
        return p === '/aboutus' || p.indexOf('/aboutus/') === 0;
      },
      root: '/aboutus/',
    },
    welcome: {
      label: 'Welcome',
      match: function (p) {
        return (
          p === '/welcome_panel_clean_new' ||
          p.indexOf('/welcome_panel_clean_new/') === 0 ||
          p === '/frontpage' ||
          p.indexOf('/frontpage/') === 0 ||
          p === '/disclaimer' ||
          p.indexOf('/disclaimer/') === 0
        );
      },
      root: '/welcome_panel_clean_new',
    },
    stream: {
      label: 'Stream',
      match: function (p) {
        return p === '/stream' || p.indexOf('/stream/') === 0;
      },
      root: '/stream',
    },
    musicchain: {
      label: 'Chain',
      match: function (p) {
        return p === '/musicchain' || p.indexOf('/musicchain/') === 0;
      },
      root: '/musicchain',
    },
    library: {
      label: 'Library',
      match: function (p) {
        return (
          p === '/library' ||
          p.indexOf('/library/') === 0 ||
          p === '/track' ||
          p.indexOf('/track/') === 0 ||
          p === '/tracks' ||
          p.indexOf('/tracks/') === 0 ||
          p === '/playlists' ||
          p.indexOf('/playlists/') === 0 ||
          p === '/playlists_library' ||
          p.indexOf('/playlists_library/') === 0 ||
          p === '/favourite_recordings' ||
          p.indexOf('/favourite_recordings/') === 0 ||
          p.indexOf('/like_track') === 0 ||
          p.indexOf('/boost_track') === 0 ||
          p.indexOf('/follow_track') === 0 ||
          p.indexOf('/download_file') === 0
        );
      },
      root: '/library',
    },
    search: {
      label: 'Search',
      match: function (p) {
        return p === '/search' || p.indexOf('/search/') === 0;
      },
      root: '/search',
    },
    trackblockchain: {
      label: 'TrackChain',
      match: function (p) {
        return (
          p === '/track-blockchain' ||
          p.indexOf('/track-blockchain/') === 0 ||
          p === '/trackblockchain' ||
          p.indexOf('/trackblockchain/') === 0
        );
      },
      root: '/track-blockchain',
    },
  };

  /** Routes that keep shell chrome but are not bottom-tab destinations. */
  var SECONDARY_SHELL_KEYS = ['dashboard', 'seednode', 'membership', 'analytics', 'library', 'about', 'welcome', 'search', 'trackblockchain'];

  function normalizePath(path) {
    var p = path || '/';
    if (p.indexOf('http') === 0) {
      try {
        p = new URL(p).pathname;
      } catch (_e) {
        return '/';
      }
    }
    return p.replace(/\/+$/, '') || '/';
  }

  function tabKeyForPath(path) {
    var p = normalizePath(path);
    var keys = Object.keys(MAIN_TABS);
    for (var i = 0; i < keys.length; i++) {
      var key = keys[i];
      if (SECONDARY_SHELL_KEYS.indexOf(key) !== -1) {
        continue;
      }
      if (MAIN_TABS[key].match(p)) {
        return key;
      }
    }
    return null;
  }

  function isMainTabRoute(path) {
    var p = normalizePath(path);
    var keys = Object.keys(MAIN_TABS);
    for (var i = 0; i < keys.length; i++) {
      if (MAIN_TABS[keys[i]].match(p)) {
        return true;
      }
    }
    return false;
  }

  function withShellQuery(href) {
    var url;
    try {
      url = new URL(href, window.location.origin);
    } catch (_e) {
      return href;
    }
    if (url.origin !== window.location.origin) {
      return href;
    }
    if (!url.searchParams.has('pwa')) {
      url.searchParams.set('pwa', '1');
    }
    if (!url.searchParams.has('mobile_app')) {
      url.searchParams.set('mobile_app', '1');
    }
    return url.pathname + url.search + url.hash;
  }

  function markShellSession() {
    try {
      sessionStorage.setItem('mc_mobile_web_shell', '1');
    } catch (_e) {
      /* ignore */
    }
  }

  window.McMobileShell = {
    MAIN_TABS: MAIN_TABS,
    SECONDARY_SHELL_KEYS: SECONDARY_SHELL_KEYS,
    normalizePath: normalizePath,
    tabKeyForPath: tabKeyForPath,
    isMainTabRoute: isMainTabRoute,
    withShellQuery: withShellQuery,
    markShellSession: markShellSession,
  };
})();

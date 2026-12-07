/**
 * Mobile web app — curated in-drawer search (frontpage, disclaimer, …).
 */
(function () {
  'use strict';

  var shell = window.McMobileShell;

  function readIndex() {
    var node = document.getElementById('mc-mobile-web-search-index');
    if (!node) return [];
    try {
      return JSON.parse(node.textContent || '[]');
    } catch (_e) {
      return [];
    }
  }

  function withShell(path) {
    if (shell && shell.withShellQuery) {
      return shell.withShellQuery(path);
    }
    var sep = path.indexOf('?') >= 0 ? '&' : '?';
    return path + sep + 'pwa=1&mobile_app=1';
  }

  function scoreEntry(entry, query) {
    var q = (query || '').trim().toLowerCase();
    if (!q) return 0;
    var label = (entry.label || '').toLowerCase();
    var keys = (entry.keywords || '').toLowerCase();
    var hay = label + ' ' + keys;
    if (label.indexOf(q) >= 0 || keys.indexOf(q) >= 0 || hay.indexOf(q) >= 0) {
      return 10;
    }
    var tokens = q.split(/\s+/).filter(Boolean);
    var hits = 0;
    tokens.forEach(function (token) {
      if (hay.indexOf(token) >= 0) hits += 1;
    });
    return hits;
  }

  function initMobileWebSearch() {
    var root = document.getElementById('mc-mobile-web-search');
    var input = document.getElementById('mc-mobile-web-search-input');
    var results = document.getElementById('mc-mobile-web-search-results');
    var goBtn = document.getElementById('mc-mobile-web-search-go');
    if (!root || !input || !results) return;

    var index = readIndex();

    function render(matches) {
      results.innerHTML = '';
      if (!matches.length) {
        results.hidden = true;
        input.setAttribute('aria-expanded', 'false');
        return;
      }
      matches.slice(0, 8).forEach(function (entry, i) {
        var li = document.createElement('li');
        li.className = 'mc-mobile-web-search-hit';
        li.setAttribute('role', 'option');
        li.tabIndex = 0;
        li.dataset.path = entry.path;
        li.innerHTML =
          '<span class="mc-mobile-web-search-hit-label">' +
          entry.label +
          '</span>';
        li.addEventListener('click', function () {
          navigate(entry.path);
        });
        results.appendChild(li);
      });
      results.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }

    function navigate(path) {
      if (!path) return;
      if (shell && shell.markShellSession) {
        shell.markShellSession();
      }
      window.location.assign(withShell(path));
    }

    function runSearch() {
      var q = input.value.trim();
      if (!q) {
        render([]);
        return;
      }
      var ranked = index
        .map(function (entry) {
          return { entry: entry, score: scoreEntry(entry, q) };
        })
        .filter(function (row) {
          return row.score > 0;
        })
        .sort(function (a, b) {
          return b.score - a.score;
        })
        .map(function (row) {
          return row.entry;
        });
      render(ranked);
    }

    input.addEventListener('input', runSearch);
    input.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') {
        event.preventDefault();
        var first = results.querySelector('.mc-mobile-web-search-hit');
        if (first && first.dataset.path) {
          navigate(first.dataset.path);
        } else {
          runSearch();
          var retry = results.querySelector('.mc-mobile-web-search-hit');
          if (retry && retry.dataset.path) navigate(retry.dataset.path);
        }
      }
    });

    if (goBtn) {
      goBtn.addEventListener('click', function () {
        var first = results.querySelector('.mc-mobile-web-search-hit');
        if (first && first.dataset.path) {
          navigate(first.dataset.path);
        } else {
          runSearch();
          var retry = results.querySelector('.mc-mobile-web-search-hit');
          if (retry && retry.dataset.path) navigate(retry.dataset.path);
        }
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initMobileWebSearch);
  } else {
    initMobileWebSearch();
  }
})();

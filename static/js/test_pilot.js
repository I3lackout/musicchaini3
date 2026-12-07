(function () {
  'use strict';

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') || '' : '';
  }

  function notify(msg, isError) {
    if (typeof window.KAI_TOAST === 'function') {
      window.KAI_TOAST(msg, isError ? 'error' : 'success');
      return;
    }
    alert(msg);
  }

  function setStatus(el, msg, isError) {
    if (!el) return;
    el.textContent = msg;
    el.hidden = !msg;
    el.classList.toggle('error', !!isError);
  }

  function postJson(url, body) {
    return fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': csrfToken(),
        Accept: 'application/json',
      },
      body: JSON.stringify(body || {}),
    }).then(function (r) {
      return r.json().then(function (data) {
        return { ok: r.ok, data: data };
      });
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    var contribForm = document.getElementById('tp-contribution-form');
    var contribStatus = document.getElementById('tp-contribute-status');
    if (contribForm) {
      contribForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(contribForm);
        postJson('/api/test-pilot/contributions', Object.fromEntries(fd.entries()))
          .then(function (res) {
            if (res.ok && res.data.success) {
              setStatus(contribStatus, '🎉 Contribution received — thanks for improving MusicChain!', false);
              notify('🧪 Test Pilot: contribution submitted');
              contribForm.reset();
            } else {
              var err = (res.data && res.data.error) || 'Could not submit';
              setStatus(contribStatus, err, true);
            }
          })
          .catch(function () {
            setStatus(contribStatus, 'Network error — try again.', true);
          });
      });
    }

    var surveyForm = document.getElementById('tp-survey-form');
    if (surveyForm) {
      surveyForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(surveyForm);
        postJson('/api/test-pilot/survey', Object.fromEntries(fd.entries())).then(function (res) {
          if (res.ok) {
            notify('🧪 Survey saved — thank you!');
          } else {
            notify((res.data && res.data.error) || 'Survey failed', true);
          }
        });
      });
    }

    var ideaForm = document.getElementById('tp-idea-form');
    if (ideaForm) {
      ideaForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var fd = new FormData(ideaForm);
        postJson('/api/test-pilot/feature-ideas', Object.fromEntries(fd.entries())).then(function (res) {
          if (res.ok) {
            notify('💡 Feature idea posted');
            window.location.reload();
          } else {
            notify((res.data && res.data.error) || 'Could not post idea', true);
          }
        });
      });
    }

    document.querySelectorAll('.tp-join-mission').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var wrap = btn.closest('.tp-mission');
        var id = wrap && wrap.getAttribute('data-campaign-id');
        if (!id) return;
        postJson('/api/test-pilot/campaigns/' + id + '/join', {}).then(function (res) {
          if (res.ok) {
            notify('🧪 Joined Test Mission #' + (res.data.campaign && res.data.campaign.mission_number));
            window.location.reload();
          }
        });
      });
    });

    document.querySelectorAll('.tp-vote-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var li = btn.closest('.tp-idea');
        var id = li && li.getAttribute('data-idea-id');
        if (!id) return;
        postJson('/api/test-pilot/feature-ideas/' + id + '/vote', {}).then(function (res) {
          if (res.ok && res.data.idea) {
            btn.textContent = '👍 ' + res.data.idea.vote_count;
          }
        });
      });
    });
  });
})();

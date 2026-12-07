/**
 * Desktop System Alerts & Eligible Claim Popout
 * Polls for system alerts and displays interactive desktop popups for eligible claims.
 */

(function () {
  'use strict';

  // Do not show desktop popout if user is already on the Cash page
  function isCashPage() {
    var p = window.location.pathname || '';
    return p === '/cash' || p.startsWith('/cash/');
  }

  // Session-based tracking of shown alert IDs
  function getShownAlertIds() {
    try {
      var raw = sessionStorage.getItem('mc_shown_claim_alerts');
      return raw ? JSON.parse(raw) : [];
    } catch (e) {
      return [];
    }
  }

  function markAlertAsShown(id) {
    try {
      var ids = getShownAlertIds();
      if (ids.indexOf(id) === -1) {
        ids.push(id);
        sessionStorage.setItem('mc_shown_claim_alerts', JSON.stringify(ids));
      }
    } catch (e) {}
  }

  // Injects styles for desktop popout cards
  function injectPopoutStyles() {
    if (document.getElementById('mc-claim-popout-styles')) return;
    var style = document.createElement('style');
    style.id = 'mc-claim-popout-styles';
    style.textContent = `
      .mc-claim-popout-container {
        position: fixed;
        top: 25px;
        right: 25px;
        z-index: 999999;
        display: flex;
        flex-direction: column;
        gap: 12px;
        pointer-events: none;
        max-width: 380px;
        width: calc(100vw - 40px);
      }
      .mc-claim-popout-card {
        pointer-events: auto;
        background: linear-gradient(135deg, rgba(16, 24, 38, 0.96), rgba(8, 14, 26, 0.98));
        border: 1.5px solid rgba(0, 255, 204, 0.7);
        border-radius: 12px;
        box-shadow: 0 10px 30px rgba(0, 0, 0, 0.65), 0 0 20px rgba(0, 255, 204, 0.35);
        padding: 16px 18px 14px 18px;
        color: #f0f6fc;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        cursor: pointer;
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
        animation: mcSlideInRight 0.4s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        position: relative;
        overflow: hidden;
      }
      .mc-claim-popout-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 14px 36px rgba(0, 0, 0, 0.75), 0 0 26px rgba(0, 255, 204, 0.55);
        border-color: #39ff14;
      }
      .mc-claim-popout-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        height: 3px;
        width: 100%;
        background: linear-gradient(90deg, #00ffcc, #39ff14, #ffcc00);
      }
      .mc-claim-popout-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 8px;
      }
      .mc-claim-popout-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 0.85em;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #00ffcc;
      }
      .mc-claim-popout-close {
        background: transparent;
        border: none;
        color: #8b949e;
        font-size: 20px;
        line-height: 1;
        cursor: pointer;
        padding: 0 4px;
        margin: -4px -4px 0 0;
        transition: color 0.15s ease;
      }
      .mc-claim-popout-close:hover {
        color: #ff5555;
      }
      .mc-claim-popout-title {
        font-size: 1.05em;
        font-weight: 700;
        color: #ffffff;
        margin: 0 0 6px 0;
        line-height: 1.3;
      }
      .mc-claim-popout-body {
        font-size: 0.9em;
        color: #c9d1d9;
        margin: 0 0 12px 0;
        line-height: 1.4;
      }
      .mc-claim-popout-body strong {
        color: #ffcc00;
      }
      .mc-claim-popout-actions {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }
      .mc-claim-popout-cash-btn {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: linear-gradient(135deg, #00cc88, #0099ff);
        color: #0b111a !important;
        font-weight: 800;
        font-size: 0.88em;
        padding: 8px 14px;
        border-radius: 8px;
        text-decoration: none !important;
        border: none;
        box-shadow: 0 4px 12px rgba(0, 204, 136, 0.4);
        transition: all 0.2s ease;
      }
      .mc-claim-popout-cash-btn:hover {
        background: linear-gradient(135deg, #00ffaa, #33bbff);
        box-shadow: 0 6px 16px rgba(0, 255, 170, 0.6);
        transform: scale(1.02);
        color: #000000 !important;
      }
      .mc-claim-popout-time {
        font-size: 0.78em;
        color: #6e7681;
      }
      @keyframes mcSlideInRight {
        from {
          opacity: 0;
          transform: translateX(110%);
        }
        to {
          opacity: 1;
          transform: translateX(0);
        }
      }
      @keyframes mcSlideOutRight {
        from {
          opacity: 1;
          transform: translateX(0);
        }
        to {
          opacity: 0;
          transform: translateX(110%);
        }
      }
    `;
    document.head.appendChild(style);
  }

  // Get or create popout container
  function getContainer() {
    injectPopoutStyles();
    var c = document.getElementById('mc-claim-popout-container');
    if (!c) {
      c = document.createElement('div');
      c.id = 'mc-claim-popout-container';
      c.className = 'mc-claim-popout-container';
      c.setAttribute('aria-live', 'polite');
      document.body.appendChild(c);
    }
    return c;
  }

  // Display browser desktop notification if permission granted
  function showNativeDesktopNotification(notif) {
    if (typeof window.Notification === 'undefined') return;
    if (Notification.permission !== 'granted') return;

    try {
      var title = notif.title || '💸 Claim ready on MusicChain i3';
      var bodyText = notif.message2
        ? notif.message + ' — ' + notif.message2
        : notif.message || 'Collect your Claim — click to open Cash.';
      
      var nativeNotif = new Notification(title, {
        body: bodyText,
        icon: '/static/img/notification.png',
        tag: 'mc-claim-' + notif.id,
      });

      nativeNotif.onclick = function (e) {
        e.preventDefault();
        window.focus();
        window.location.href = '/cash';
      };
    } catch (e) {
      console.debug('[AlertsPoll] Native notification error:', e);
    }
  }

  // Display in-page desktop popout card
  function showClaimPopout(notif) {
    var container = getContainer();

    var card = document.createElement('div');
    card.className = 'mc-claim-popout-card';
    card.setAttribute('role', 'alert');
    card.dataset.id = notif.id;

    var title = notif.title || '💸 Claim ready on MusicChain i3';
    var message1 = notif.message || '💸 Claim ready on MusicChain i3';
    var message2 = notif.message2 || 'Get back online and collect your claim — open Cash.';

    card.innerHTML = `
      <div class="mc-claim-popout-header">
        <span class="mc-claim-popout-badge"><span>⚡</span> System Alert · Eligible Claim</span>
        <button type="button" class="mc-claim-popout-close" aria-label="Close notification" title="Dismiss">×</button>
      </div>
      <div class="mc-claim-popout-title">${escapeHtml(message1)}</div>
      <div class="mc-claim-popout-body">${escapeHtml(message2)}</div>
      <div class="mc-claim-popout-actions">
        <a href="/cash" class="mc-claim-popout-cash-btn" title="Go to Cash & Collect Claim">
          <span>💰</span> Go to Cash ➔
        </a>
        <span class="mc-claim-popout-time">Click to open Cash</span>
      </div>
    `;

    // Click anywhere on card (except close button) navigates to /cash
    card.addEventListener('click', function (e) {
      if (e.target.closest('.mc-claim-popout-close')) {
        return;
      }
      e.preventDefault();
      // Mark as read in background
      markNotificationAsRead(notif.id);
      window.location.href = '/cash';
    });

    // Close button dismisses card
    var closeBtn = card.querySelector('.mc-claim-popout-close');
    if (closeBtn) {
      closeBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        dismissCard(card);
      });
    }

    container.appendChild(card);

    // Auto-dismiss after 16 seconds (pause on hover)
    var dismissTimer = null;
    function startTimer() {
      dismissTimer = setTimeout(function () {
        dismissCard(card);
      }, 16000);
    }
    card.addEventListener('mouseenter', function () {
      if (dismissTimer) clearTimeout(dismissTimer);
    });
    card.addEventListener('mouseleave', function () {
      startTimer();
    });
    startTimer();

    // Also trigger native desktop notification
    showNativeDesktopNotification(notif);
  }

  function dismissCard(card) {
    if (!card || !card.parentNode) return;
    card.style.animation = 'mcSlideOutRight 0.3s cubic-bezier(0.7, 0, 0.84, 0) forwards';
    setTimeout(function () {
      if (card.parentNode) {
        card.parentNode.removeChild(card);
      }
    }, 300);
  }

  function escapeHtml(text) {
    if (!text) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  function markNotificationAsRead(notifId) {
    if (!notifId) return;
    try {
      fetch('/notification/' + notifId + '/read', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      }).catch(function () {});
    } catch (e) {}
  }

  // Check if notification is an eligible claim alert
  function isClaimNotification(notif) {
    if (!notif) return false;
    var t = (notif.notif_type || '').toLowerCase();
    var msg = (notif.message || '').toLowerCase();
    var msg2 = (notif.message2 || '').toLowerCase();
    var title = (notif.title || '').toLowerCase();

    return (
      t === 'claim_eligible' ||
      t === 'cash_claim' ||
      t.indexOf('claim') !== -1 ||
      msg.indexOf('claim') !== -1 ||
      msg2.indexOf('claim') !== -1 ||
      title.indexOf('claim') !== -1 ||
      notif.action_url === '/cash'
    );
  }

  // Poll system notifications
  function checkSystemAlerts() {
    if (isCashPage()) {
      return;
    }

    fetch('/api/notifications?channel=system&per_page=10', {
      headers: { Accept: 'application/json' },
      credentials: 'same-origin',
    })
      .then(function (res) {
        if (!res.ok) return null;
        return res.json();
      })
      .then(function (data) {
        if (!data || !data.notifications || !data.notifications.length) return;

        var shownIds = getShownAlertIds();

        for (var i = 0; i < data.notifications.length; i++) {
          var notif = data.notifications[i];
          if (!notif.read && isClaimNotification(notif)) {
            if (shownIds.indexOf(notif.id) === -1) {
              markAlertAsShown(notif.id);
              showClaimPopout(notif);
              break; // Show one at a time to prevent stacking spam
            }
          }
        }
      })
      .catch(function (err) {
        console.debug('[AlertsPoll] Check failed:', err);
      });
  }

  // Initialize polling
  document.addEventListener('DOMContentLoaded', function () {
    // Initial check after 2 seconds
    setTimeout(checkSystemAlerts, 2000);

    // Periodic check every 60 seconds
    setInterval(checkSystemAlerts, 60000);
  });
})();

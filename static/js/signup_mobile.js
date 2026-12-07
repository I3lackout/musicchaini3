(function () {
  'use strict';

  if (!document.body.classList.contains('mc-mobile-web') &&
      !document.documentElement.classList.contains('mc-mobile-web')) {
    return;
  }

  document.body.classList.add('mc-signup-page');

  var form = document.getElementById('mc-signup-form');
  if (!form) return;

  var inputs = form.querySelectorAll('input.mc-signup-input, input.username2, #signup-username, #signup-email, #signup-password');

  function scrollFieldIntoView(el) {
    if (!el || typeof el.scrollIntoView !== 'function') return;
    try {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    } catch (e) {
      el.scrollIntoView(true);
    }
  }

  inputs.forEach(function (input) {
    input.addEventListener('focus', function () {
      setTimeout(function () {
        scrollFieldIntoView(input);
      }, 280);
    });
  });

  if (/MusicChaini3Mobile/i.test(navigator.userAgent || '')) {
    form.setAttribute('autocomplete', 'on');
  }
})();

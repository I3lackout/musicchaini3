(function () {
  'use strict';

  function t(key, fallback) {
    if (window.McSiteI18n && typeof window.McSiteI18n.t === 'function') {
      return window.McSiteI18n.t(key, fallback);
    }
    return fallback;
  }

  function profileSuccessMessage() {
    return t(
      'settings.profile_updated',
      'Profile picture updated — your avatar is live across MusicChain.'
    );
  }

  function backgroundSuccessMessage() {
    return t(
      'settings.background_updated',
      'Background picture updated — your profile banner has been refreshed.'
    );
  }

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') || '' : '';
  }

  function notify(msg, category) {
    if (typeof window.KAI_TOAST === 'function') {
      window.KAI_TOAST(msg, category || 'success');
      return;
    }
    alert(msg);
  }

  function showInlineSuccess(message) {
    var host = document.getElementById('profile-upload-status');
    if (!host) return;
    host.innerHTML =
      '<p class="p-c-green cash-claim-success" role="status">' + message + '</p>';
    host.hidden = false;
  }

  function handleUploadResponse(data, fallbackSuccess) {
    (data.messages || []).forEach(function (msg) {
      notify(msg, data.success ? 'success' : 'error');
    });

    if (data.success) {
      var text = (data.messages && data.messages[0]) || data.message || fallbackSuccess;
      showInlineSuccess(text);
      if (data.profile_picture_path) {
        var img = document.getElementById('mc-settings-avatar-img');
        if (img) {
          img.src =
            '/static/uploads/' +
            data.profile_picture_path +
            '?t=' +
            Date.now();
        }
      }
      var stayOnSettings = /\/settings\/?$/.test(window.location.pathname);
      if (stayOnSettings) {
        return;
      }
      window.setTimeout(function () {
        window.location.href = data.redirect_url || window.location.pathname;
      }, 1200);
      return;
    }

    notify(data.message || 'Upload failed', 'error');
  }

  function postUpload(form, fileField, endpoint, fallbackSuccess) {
    var fileInput = form.querySelector('input[type="file"][name="' + fileField + '"]');
    if (!fileInput || !fileInput.files || !fileInput.files[0]) return;

    var btn = form.querySelector('button[type="submit"]');
    var token = csrfToken();
    var formData = new FormData();
    formData.append(fileField, fileInput.files[0]);
    if (token) {
      formData.append('csrf_token', token);
    }

    if (btn) {
      btn.disabled = true;
      btn.dataset.originalText = btn.textContent;
      btn.textContent = 'Uploading...';
    }

    fetch(endpoint, {
      method: 'POST',
      body: formData,
      credentials: 'same-origin',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        Accept: 'application/json',
        'X-CSRFToken': token || '',
      },
    })
      .then(function (r) {
        var contentType = r.headers.get('content-type') || '';
        if (!contentType.includes('application/json')) {
          window.location.href = r.url || window.location.pathname;
          return null;
        }
        return r.json();
      })
      .then(function (data) {
        if (!data) return;
        handleUploadResponse(data, fallbackSuccess);
        if (!data.success && btn) {
          btn.disabled = false;
          btn.textContent = btn.dataset.originalText || 'Upload';
        }
      })
      .catch(function () {
        notify('Upload failed — please try again.', 'error');
        if (btn) {
          btn.disabled = false;
          btn.textContent = btn.dataset.originalText || 'Upload';
        }
      });
  }

  function wireUploadForm(formId, fileField, endpoint, fallbackSuccess) {
    var form = document.getElementById(formId);
    if (!form || form.dataset.ajaxBound === '1') return;
    form.dataset.ajaxBound = '1';

    form.addEventListener('submit', function (e) {
      if (form.dataset.ajax !== 'true') return;
      e.preventDefault();
      postUpload(form, fileField, endpoint, fallbackSuccess);
    });
  }

  function uploadProfilePicture(file) {
    if (!file) return;
    var formData = new FormData();
    formData.append('profile_picture', file);
    var token = csrfToken();
    if (token) formData.append('csrf_token', token);

    fetch('/upload-profile-picture', {
      method: 'POST',
      body: formData,
      credentials: 'same-origin',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        Accept: 'application/json',
        'X-CSRFToken': token || '',
      },
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        handleUploadResponse(data, profileSuccessMessage());
      })
      .catch(function () {
        notify('Upload failed — please try again.', 'error');
      });
  }

  function uploadBackgroundPicture(file) {
    if (!file) return;
    var formData = new FormData();
    formData.append('background_picture', file);
    var token = csrfToken();
    if (token) formData.append('csrf_token', token);

    fetch('/upload-background-picture', {
      method: 'POST',
      body: formData,
      credentials: 'same-origin',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        Accept: 'application/json',
        'X-CSRFToken': token || '',
      },
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        handleUploadResponse(data, backgroundSuccessMessage());
      })
      .catch(function () {
        notify('Upload failed — please try again.', 'error');
      });
  }

  document.addEventListener('DOMContentLoaded', function () {
    wireUploadForm(
      'profile-picture-upload-form',
      'profile_picture',
      '/upload_profile_picture',
      profileSuccessMessage(),
    );
    wireUploadForm(
      'background-picture-upload-form',
      'background_picture',
      '/upload_background_picture',
      backgroundSuccessMessage(),
    );

    var avatarInput = document.getElementById('mc-settings-profile-file');
    var avatarImg = document.getElementById('mc-settings-avatar-img');
    if (avatarInput && avatarImg) {
      avatarInput.addEventListener('change', function () {
        var file = avatarInput.files && avatarInput.files[0];
        if (!file || !file.type.match(/^image\//)) return;
        avatarImg.src = URL.createObjectURL(file);
      });
    }
  });

  window.uploadProfilePicture = uploadProfilePicture;
  window.uploadBackgroundPicture = uploadBackgroundPicture;
})();

// KI District Theater — I3 Motion Reel Modal & On-Demand Audio Scan

let currentClipTrackId = null;
let currentClipDuration = 15;

function openClipModal(trackId, trackTitle) {
  currentClipTrackId = trackId;
  currentClipDuration = 15;

  const modal = document.getElementById('mc-clip-modal');
  const btn15 = document.getElementById('btn-duration-15');
  const btn30 = document.getElementById('btn-duration-30');
  const statusBox = document.getElementById('clip-status-box');
  const resultBox = document.getElementById('clip-result-box');
  const startBtn = document.getElementById('btn-start-clipping');
  const titleEl = document.getElementById('clip-modal-title');
  const container = document.getElementById('clip-video-container');

  if (btn15) btn15.classList.add('active');
  if (btn30) btn30.classList.remove('active');

  if (statusBox) {
    statusBox.hidden = true;
    statusBox.classList.remove('is-visible');
  }
  if (resultBox) {
    resultBox.hidden = true;
    resultBox.classList.remove('is-visible');
  }
  if (startBtn) {
    startBtn.disabled = false;
    startBtn.hidden = false;
  }
  if (container) {
    container.innerHTML = '';
  }
  if (titleEl) {
    titleEl.textContent = `🎬 I3 Motion Reel — ${trackTitle || 'Track'}`;
  }
  if (modal) {
    modal.hidden = false;
    modal.classList.add('is-open');
  }
}

function closeClipModal() {
  const modal = document.getElementById('mc-clip-modal');
  const statusBox = document.getElementById('clip-status-box');
  const resultBox = document.getElementById('clip-result-box');
  const container = document.getElementById('clip-video-container');

  if (modal) {
    modal.classList.remove('is-open');
    modal.hidden = true;
  }
  if (statusBox) {
    statusBox.classList.remove('is-visible');
    statusBox.hidden = true;
  }
  if (resultBox) {
    resultBox.classList.remove('is-visible');
    resultBox.hidden = true;
  }
  if (container) {
    container.innerHTML = '';
  }
}

function selectClipDuration(dur) {
  currentClipDuration = Number(dur) === 30 ? 30 : 15;
  const btn15 = document.getElementById('btn-duration-15');
  const btn30 = document.getElementById('btn-duration-30');
  if (currentClipDuration === 15) {
    if (btn15) btn15.classList.add('active');
    if (btn30) btn30.classList.remove('active');
  } else {
    if (btn15) btn15.classList.remove('active');
    if (btn30) btn30.classList.add('active');
  }
}

function executeTrackClipping() {
  if (!currentClipTrackId) return;

  const btn = document.getElementById('btn-start-clipping');
  const statusBox = document.getElementById('clip-status-box');
  const statusText = document.getElementById('clip-status-text');
  const resultBox = document.getElementById('clip-result-box');
  const videoContainer = document.getElementById('clip-video-container');

  if (btn) {
    btn.disabled = true;
    btn.hidden = true;
  }
  if (statusBox) {
    statusBox.hidden = false;
    statusBox.classList.add('is-visible');
  }
  if (resultBox) {
    resultBox.hidden = true;
    resultBox.classList.remove('is-visible');
  }
  if (statusText) {
    statusText.textContent = `Finding energy peak & rendering ${currentClipDuration}s 9:16 Reel...`;
  }

  const csrfToken = document.querySelector('input[name="csrf_token"]')?.value || '';

  fetch(`/ki-musicchain-district/api/generate-clip/${currentClipTrackId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken
    },
    body: JSON.stringify({
      duration: currentClipDuration,
      generate_video: true
    })
  })
    .then(res => res.json())
    .then(data => {
      if (statusBox) {
        statusBox.hidden = true;
        statusBox.classList.remove('is-visible');
      }
      const clip = (data && (data.clip || data)) || {};
      if (data && data.success) {
        if (resultBox) {
          resultBox.hidden = false;
          resultBox.classList.add('is-visible');
        }
        const videoUrl = clip.video_clip_url || clip.video_url;
        const audioUrl = clip.audio_clip_url || clip.audio_url;
        const dlVideo = document.getElementById('clip-download-video');
        const dlAudio = document.getElementById('clip-download-audio');

        if (videoUrl && videoContainer) {
          videoContainer.innerHTML = `<video controls autoplay loop playsinline src="${videoUrl}"></video>`;
          if (dlVideo) {
            dlVideo.href = videoUrl;
            dlVideo.hidden = false;
          }
        } else if (videoContainer) {
          videoContainer.innerHTML = `<div class="clip-modal-lead">Audio clip generated (no cover found for video rendering)</div>`;
          if (dlVideo) {
            dlVideo.hidden = true;
          }
        }
        if (dlAudio) {
          if (audioUrl) {
            dlAudio.href = audioUrl;
            dlAudio.hidden = false;
          } else {
            dlAudio.hidden = true;
          }
        }
      } else {
        if (btn) {
          btn.disabled = false;
          btn.hidden = false;
        }
        alert('Clipping error: ' + (data?.error || 'Failed to generate reel'));
      }
    })
    .catch(err => {
      if (statusBox) {
        statusBox.hidden = true;
        statusBox.classList.remove('is-visible');
      }
      if (btn) {
        btn.disabled = false;
        btn.hidden = false;
      }
      console.error('Clipping request error:', err);
      alert('Clipping request failed: ' + err);
    });
}

function analyzeTrackOnDemand(trackId) {
  const btn = document.querySelector(`.btn-analyze[data-track-id="${trackId}"]`);
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Scanning...';
  }
  const csrfToken = document.querySelector('input[name="csrf_token"]')?.value || '';

  fetch(`/ki-musicchain-district/api/analyze-track/${trackId}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': csrfToken
    }
  })
    .then(res => res.json())
    .then(data => {
      if (data && data.success) {
        const badge = document.getElementById(`bpm-badge-${trackId}`);
        if (badge) {
          badge.textContent = `${data.bpm} BPM`;
          badge.classList.remove('bpm-missing');
        }
        if (btn) btn.remove();
      } else {
        if (btn) {
          btn.disabled = false;
          btn.textContent = 'Retry';
        }
        alert('Analysis error: ' + (data?.error || 'Unknown error'));
      }
    })
    .catch(err => {
      if (btn) {
        btn.disabled = false;
        btn.textContent = 'Retry';
      }
      console.error('Scan error:', err);
    });
}

window.openClipModal = openClipModal;
window.closeClipModal = closeClipModal;
window.selectClipDuration = selectClipDuration;
window.executeTrackClipping = executeTrackClipping;
window.analyzeTrackOnDemand = analyzeTrackOnDemand;

document.addEventListener('DOMContentLoaded', () => {
  closeClipModal();

  document.querySelectorAll('.btn-clip').forEach(btn => {
    btn.addEventListener('click', () => {
      const trackId = Number(btn.getAttribute('data-track-id'));
      const trackTitle = btn.getAttribute('data-track-title') || 'Track';
      if (trackId) openClipModal(trackId, trackTitle);
    });
  });

  document.querySelectorAll('.btn-analyze').forEach(btn => {
    btn.addEventListener('click', () => {
      const trackId = Number(btn.getAttribute('data-track-id'));
      if (trackId) analyzeTrackOnDemand(trackId);
    });
  });

  const closeBtn = document.querySelector('.clip-modal-close');
  if (closeBtn) {
    closeBtn.addEventListener('click', closeClipModal);
  }

  const modal = document.getElementById('mc-clip-modal');
  if (modal) {
    modal.addEventListener('click', e => {
      if (e.target === modal) {
        closeClipModal();
      }
    });
  }

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      closeClipModal();
    }
  });

  const btn15 = document.getElementById('btn-duration-15');
  if (btn15) btn15.addEventListener('click', () => selectClipDuration(15));

  const btn30 = document.getElementById('btn-duration-30');
  if (btn30) btn30.addEventListener('click', () => selectClipDuration(30));

  const startBtn = document.getElementById('btn-start-clipping');
  if (startBtn) startBtn.addEventListener('click', executeTrackClipping);
});

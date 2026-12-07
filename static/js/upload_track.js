document.addEventListener('DOMContentLoaded', function () {
    const uploadForm = document.getElementById('uploadTrackForm');
    const audioInput = document.getElementById('audio');
    const videoInput = document.getElementById('video');
    const backgroundImageInput = document.getElementById('background_image');
    const promoCheckbox = document.getElementById('i3PromoCheckbox')
        || document.querySelector('#uploadTrackForm input[type="checkbox"][name="i3_promo"]');
    const modeRadios = Array.from(
        document.querySelectorAll('#playbackModeOptions input[type="radio"][name="playback_mode"]')
    );

    function selectedPlaybackMode() {
        const checked = modeRadios.find((r) => r.checked);
        return checked ? checked.value : 'audio';
    }

    function syncPlaybackInputs() {
        const mode = selectedPlaybackMode();
        if (audioInput) {
            const disableAudio = mode === 'video';
            audioInput.disabled = disableAudio;
            if (disableAudio && audioInput.value) {
                audioInput.value = '';
            }
        }
        if (videoInput) {
            const disableVideo = mode === 'audio';
            videoInput.disabled = disableVideo;
            if (disableVideo && videoInput.value) {
                videoInput.value = '';
            }
        }
        if (backgroundImageInput) {
            backgroundImageInput.disabled = false;
        }
    }

    modeRadios.forEach((radio) => {
        radio.addEventListener('change', syncPlaybackInputs);
    });
    syncPlaybackInputs();

    if (audioInput) {
        audioInput.addEventListener('change', function () {
            const file = this.files && this.files[0];
            if (file && file.size > 100 * 1024 * 1024) {
                alert('File size is too large. Please select a smaller file.');
                this.value = '';
            }
        });
    }

    function validateUploadForm() {
        const mode = selectedPlaybackMode();
        const hasAudio = Boolean(audioInput && !audioInput.disabled && audioInput.files && audioInput.files.length > 0);
        const hasVideo = Boolean(videoInput && !videoInput.disabled && videoInput.files && videoInput.files.length > 0);
        const promoEnabled = !promoCheckbox || promoCheckbox.checked;

        if (mode === 'audio' && !hasAudio) {
            alert('Audio mode requires an audio file.');
            return false;
        }
        if (mode === 'video' && !hasVideo) {
            alert('Video mode requires a video file.');
            return false;
        }
        if (mode === 'both') {
            if (!hasAudio && !hasVideo) {
                alert('Both mode requires an audio and/or video file.');
                return false;
            }
            if (hasAudio && !hasVideo && !promoEnabled) {
                alert('Both mode requires a video file or the I3 promo pack enabled to render the full-length video.');
                return false;
            }
        }
        return true;
    }

    ['uploadTrackForm', 'mediaImportForm'].forEach(function (formId) {
        const form = document.getElementById(formId);
        if (!form) return;
        form.addEventListener('submit', function (event) {
            if (form.dataset.submitting === 'true') {
                event.preventDefault();
                return;
            }
            if (form === uploadForm && !validateUploadForm()) {
                event.preventDefault();
                return;
            }
            form.dataset.submitting = 'true';
            const btn = form.querySelector('button[type="submit"], input[type="submit"]');
            if (btn) {
                btn.disabled = true;
                if (btn.tagName === 'BUTTON') {
                    btn.textContent = formId === 'mediaImportForm' ? 'Importing...' : 'Uploading...';
                }
            }
        });
    });
});

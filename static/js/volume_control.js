document.addEventListener('DOMContentLoaded', () => {
  const sliders = document.querySelectorAll('.volume-slider');
  const normalizer = window.MCAudioNormalizer;

  sliders.forEach(slider => {
    const trackId = slider.dataset.trackId;
    if (slider.max && parseFloat(slider.max) < 1) {
      slider.max = '1';
    }

    // Try to find audio element first, then video element
    let media = document.querySelector(`#audio-${trackId}`);
    if (!media) {
      media = document.querySelector(`#data-${trackId}`); // video element
    }

    const initialVol = normalizer
      ? normalizer.getMasterVolume()
      : (() => {
          const parsed = parseFloat(slider.value);
          return Number.isFinite(parsed) ? Math.max(0, Math.min(1, parsed)) : 0.75;
        })();

    slider.value = initialVol.toFixed(2);
    if (media) {
      if (normalizer) {
        normalizer.registerMediaElement(media);
        normalizer.applyVolume(media, initialVol);
      } else {
        media.volume = initialVol;
      }
    }

    // Listen for slider changes
    slider.addEventListener('input', e => {
      const vol = parseFloat(e.target.value);
      if (!Number.isFinite(vol)) return;
      if (normalizer) {
        normalizer.setMasterVolume(vol, { source: 'volume-control', excludeEl: slider });
      } else if (media) {
        media.volume = Math.max(0, Math.min(1, vol));
      }
    });
  });
});

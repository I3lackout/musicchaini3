// Debug script to check waveform initialization
console.log('🌊 Debug waveform script loaded');

document.addEventListener('DOMContentLoaded', () => {
    console.log('🌊 DOM loaded, checking waveform containers...');
    
    // Check all waveform containers
    const waveformContainers = document.querySelectorAll('.waveform-container');
    console.log('🌊 Found waveform containers:', waveformContainers.length);
    
    waveformContainers.forEach((container, index) => {
        if (index < 3) { // Only check first 3
            const trackId = container.dataset.trackId;
            const audioUrl = container.dataset.audioUrl;
            
            console.log(`🌊 Waveform ${index + 1}:`, {
                trackId: trackId,
                audioUrl: audioUrl,
                container: container,
                hasAudioUrl: !!audioUrl
            });
            
            // Check if WaveSurfer was initialized for this track
            setTimeout(() => {
                const player = window.wavesurfers?.[trackId];
                console.log(`🌊 Player for track ${trackId}:`, player);
                
                if (player) {
                    console.log(`🌊 WaveSurfer state for track ${trackId}:`, {
                        isReady: player.backend?.isReady,
                        duration: player.getDuration?.(),
                        currentTime: player.getCurrentTime?.()
                    });
                } else {
                    console.error(`🌊 No WaveSurfer player found for track ${trackId}`);
                }
            }, 3000); // Check after 3 seconds
        }
    });
    
    // Check if WaveSurfer is available
    if (typeof WaveSurfer !== 'undefined') {
        console.log('🌊 WaveSurfer is available');
    } else {
        console.error('🌊 WaveSurfer NOT available!');
    }
});

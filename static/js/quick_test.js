// Quick test script to verify the music player state
console.log('🧪 Quick test script loaded');

document.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        console.log('=== MUSIC PLAYER STATE CHECK ===');
        
        // Check if playTrack function exists
        console.log('🎵 playTrack function:', typeof window.playTrack);
        
        // Check WaveSurfer
        console.log('🌊 WaveSurfer available:', typeof WaveSurfer !== 'undefined');
        
        // Check player objects
        console.log('🎵 wavesurfers object:', window.wavesurfers);
        console.log('🎵 videoPlayers object:', window.videoPlayers);
        
        // Check waveform containers
        const containers = document.querySelectorAll('.waveform-container');
        console.log('🌊 Waveform containers found:', containers.length);
        
        containers.forEach((container, index) => {
            if (index < 3) {
                const trackId = container.dataset.trackId;
                const audioUrl = container.dataset.audioUrl;
                console.log(`🌊 Container ${index + 1}:`, {
                    trackId,
                    audioUrl,
                    hasAudioUrl: !!audioUrl,
                    playerExists: !!(window.wavesurfers?.[trackId])
                });
            }
        });
        
        console.log('=== END STATE CHECK ===');
    }, 1000);
});
